"""Alerts and delay explanations for New Mangalore Port (the Anomaly Detection module, on real data).

Plain words: every alert says what happened, compared with what (ships of the same cargo), the reason NMPA's own
daily report gives, who is involved (customer, agent), what to check, and where the figure comes from.
No black box: each rule is written in RULES below and shown on screen.

Data: NMPA daily vessel position reports (data/daily_vessel_position_parsed/), berth stays (data/vessel_stays.json),
Trade Intelligence cargo alerts, and NMPA's 2024-25 turnaround by cargo from the Ministry's Basic Port Statistics.
Waiting events are built with the same rules as Trade Intelligence (trade_waiting), so both modules agree.
"""
from __future__ import annotations

import json
import re
from functools import lru_cache
from pathlib import Path
from typing import Any

import pandas as pd

from backend.app.services import trade_split as ts
from backend.app.services import trade_waiting as tw
from backend.app.services import trade_customers as tc
from backend.app.services import vi_reference as vr

ROOT = Path(__file__).resolve().parents[3]
DATA = ROOT / "data"
STAYS = DATA / "vessel_stays.json"
BPS_IND = DATA / "ministry_bps_2024_25" / "major_ports_indicators_by_commodity_2023_2025.csv"
SRC_DAILY = "NMPA daily vessel position reports"
TUG_ONLY_RE = re.compile(r"^TUG\b(?!.*BARGE)", re.I)   # a tug on its own is not a cargo call (a tug towing a barge is)

# calls that are not cargo delays: kept out of the waiting statistics (court arrest is still shown, as information)
NON_CARGO_RE = re.compile(r"NON[\s-]*CARGO|COURT\s+ARREST|DE[\s-]*SLOPPING|NON[\s-]*WINDOW|SEA\s+TR[AI]+L|COMPLETED|CHANGE\s+OF\s+OWNERSHIP", re.I)
COURT_RE = re.compile(r"COURT\s+ARREST", re.I)
SHIP_SIDE_RE = re.compile(r"VESSEL\s+(NOT\s+READY|MTC)|LAY\s*CAN|CREW|BUNKER|REPAIR", re.I)

RULES = {
    "long_wait": "A ship waits longer than 90% of ships with the same cargo (and at least 2 days). High: more than twice the usual wait "
                 "and longer than 95% of similar ships.",
    "customer_waiting": "A customer's ships wait 'receiver / shipper not ready' for 10 or more ship-days in the last 90 days, over 3 or more "
                        "ships. High: 20 or more ship-days.",
    "berth_queue": "Three or more ships are waiting for the same berth in the latest report ('want of berth').",
    "long_stay": "A ship stays at berth longer than 90% of confirmed stays with the same cargo at the same berth (or the same cargo, "
                 "if the berth has too few stays), and at least 1.5 times the usual stay. High: more than twice the usual stay. "
                 "'Still at berth' if the ship has not sailed yet.",
    "departure_slip": "A ship sails 3 or more days after the departure date (ETD) given the day before (81% sail on the day given). "
                      "High: 5 to 10 days. Over 10 days is treated as a record to check (usually a later call matched by mistake). "
                      "Repeated: 3 or more slips of 2 days or more at the same berth in 60 days.",
    "check_record": "A figure that looks wrong and should be checked before use: a wait over 30 days, a confirmed stay over 20 days, "
                    "a departure 'slip' over 10 days, or report days missing in the last 90 days (Sundays excepted).",
}
LABELS = {"long_wait": "Long wait", "customer_waiting": "Customer not ready", "berth_queue": "Berth queue",
          "long_stay": "Long stay at berth", "departure_slip": "Departure slipping",
          "check_record": "Record to check", "court_arrest": "Ship under court arrest"}
WINDOW_DAYS = 90


def _daily_rows() -> list[dict]:
    rows = []
    for path in sorted(tw.DAILY_DIR.glob("*.json")):
        day = json.loads(path.read_text(encoding="utf-8"))
        rows.append(day)
    return rows


@lru_cache(maxsize=1)
def _reports() -> tuple[list[dict], pd.Timestamp]:
    days = _daily_rows()
    latest = max(pd.Timestamp(d["report_date"]) for d in days)
    return days, latest


@lru_cache(maxsize=1)
def waiting_events() -> pd.DataFrame:
    """One row per ship + cargo + arrival date (the Trade Intelligence rule), with when it was last seen."""
    days, latest = _reports()
    aliases = tc.load_aliases()
    rows = []
    for day in days:
        for sec in ("anchorage", "tankers_scheduled"):
            for r in day.get(sec, []):
                rows.append({**r, "report_date": day["report_date"]})
    a = pd.DataFrame(rows)
    for col in ("waiting_duration", "reason_or_note", "receiver_shipper", "cargo", "doa", "vessel_name", "agent", "qty"):
        if col not in a:
            a[col] = ""
    a["report_date"] = pd.to_datetime(a["report_date"])
    a["wait"] = a["waiting_duration"].astype(str).str.extract(r"(\d+(?:\.\d+)?)")[0].astype(float)
    a["vessel"] = a["vessel_name"].map(ts._vessel_norm)
    a["cargo"] = a["cargo"].fillna("").astype(str).map(ts._clean_code)
    a["family"] = [f for f, _ in a["cargo"].map(ts.classify_cargo)]
    a["reason"] = a["reason_or_note"].fillna("").astype(str)
    a["doa"] = a["doa"].fillna("").astype(str)
    a["berth_wanted"] = a["reason"].map(vr.want_of_berth_target)
    a = a[a["vessel"] != ""]
    ev = (a.sort_values("report_date").groupby(["vessel", "cargo", "doa"], dropna=False)
          .agg(first_seen=("report_date", "min"), last_seen=("report_date", "max"), wait=("wait", "max"),
               reason=("reason", tw._mode), family=("family", "first"), receiver=("receiver_shipper", tw._mode),
               agent=("agent", tw._mode), qty=("qty", tw._mode), berth_wanted=("berth_wanted", "last"),
               unreadable=("wait", lambda s: int(s.isna().sum()))).reset_index())
    ev["customer"] = ev["receiver"].map(lambda x: tc.canonical_customer(x, aliases) if str(x).strip() else "Not stated")
    ev["bucket"] = ev["reason"].map(tw._bucket)
    ev.loc[ev["reason"].map(lambda t: bool(SHIP_SIDE_RE.search(t))) & (ev["bucket"] == tw.BUCKET_OTHER), "bucket"] = "Ship not ready"
    ev["non_cargo"] = ev["reason"].str.contains(NON_CARGO_RE) | ev["vessel"].str.contains(TUG_ONLY_RE)
    ev["court_arrest"] = ev["reason"].str.contains(COURT_RE)
    ev["ongoing"] = ev["last_seen"] == latest
    return ev


def _family_norms(ev: pd.DataFrame) -> dict:
    ok = ev[~ev.non_cargo & ev.wait.notna()]
    overall = {"median": float(ok.wait.median()), "p90": float(ok.wait.quantile(0.9)), "p95": float(ok.wait.quantile(0.95)), "n": int(len(ok))}
    norms = {}
    for fam, g in ok.groupby("family"):
        norms[fam] = ({"median": float(g.wait.median()), "p90": float(g.wait.quantile(0.9)), "p95": float(g.wait.quantile(0.95)), "n": int(len(g))}
                      if len(g) >= 15 else {**overall, "fallback": True})
    return norms


def _alert(kind, severity, date, title, detail, *, reason="", customer="", agent="", cargo="", berth="", check="", source=SRC_DAILY,
           ongoing=False, value=None):
    return {"type": kind, "label": LABELS[kind], "severity": severity, "date": pd.Timestamp(date).strftime("%Y-%m-%d"),
            "ongoing": bool(ongoing), "title": title, "detail": detail, "reason": reason, "customer": customer, "agent": agent,
            "cargo": cargo, "berth": berth, "what_to_check": check, "source": source, "value": value}


def _waiting_alerts(ev: pd.DataFrame, latest: pd.Timestamp) -> list[dict]:
    out, norms = [], _family_norms(ev)
    since = latest - pd.Timedelta(days=WINDOW_DAYS)
    recent = ev[(ev.last_seen >= since)]
    for r in recent.itertuples():
        if r.court_arrest:
            out.append(_alert("court_arrest", "info", r.last_seen, f"{r.vessel} is held at anchorage under court arrest",
                              "Not a port delay; kept out of the waiting figures.", reason=r.reason, agent=r.agent, cargo=r.cargo,
                              ongoing=r.ongoing, check="Note for the berth plan only."))
            continue
        if r.non_cargo or pd.isna(r.wait):
            continue
        n = norms.get(r.family) or {}
        if not n or r.wait < max(n["p90"], 2.0):
            continue
        high = r.wait > 2 * n["median"] and r.wait > n["p95"]
        side = {"No berth free": "the port (no berth free)", "Receiver / shipper / vessel not ready": "the customer side (cargo or documents not ready)",
                "Ship not ready": "the ship's side"}.get(r.bucket, "not stated")
        out.append(_alert(
            "long_wait", "high" if high else "medium", r.last_seen,
            f"{r.vessel} ({r.family.lower()}) {'has waited' if r.ongoing else 'waited'} {r.wait:.1f} days at anchorage",
            f"Ships with {r.family.lower()} usually wait {n['median']:.1f} days; 9 in 10 wait under {n['p90']:.1f} days "
            f"({n['n']} waits since Sep 2025). Cause as reported: {side}.",
            reason=r.reason, customer=r.customer, agent=r.agent, cargo=r.cargo, berth=r.berth_wanted or "", ongoing=r.ongoing,
            value=round(float(r.wait), 2),
            check=("Ask the customer when the cargo or documents will be ready." if r.bucket.startswith("Receiver") else
                   "Check the berth plan: which ship frees the berth, and when." if r.bucket == "No berth free" else
                   "Ask the agent for the reason; the report gives none.")))
    # customers whose ships repeatedly wait because they are not ready
    cust = recent[(~recent.non_cargo) & (recent.bucket == "Receiver / shipper / vessel not ready") & (recent.customer != "Not stated")]
    for name, g in cust.groupby("customer"):
        days, ships = float(g.wait.sum()), int(len(g))
        if days >= 10 and ships >= 3:
            out.append(_alert("customer_waiting", "high" if days >= 20 else "medium", g.last_seen.max(),
                              f"{name}: {ships} ships waited {days:.0f} ship-days because cargo or documents were not ready",
                              f"Last {WINDOW_DAYS} days. Mostly {g.family.mode().iloc[0].lower()}. This waiting is counted against the port's "
                              "turnaround and its Ministry ranking even though the cause is on the customer's side.",
                              customer=name, cargo=", ".join(sorted(set(g.cargo)))[:60], value=round(days, 1),
                              check="Discuss readiness with the customer; consider the 'rebate only when ready' scheme design in the Incentive Engine."))
    # berth queues on the latest report
    now = ev[ev.ongoing & ~ev.non_cargo & ev.berth_wanted.notna() & (ev.berth_wanted != "")]
    for berth, g in now.groupby("berth_wanted"):
        if len(g) >= 3:
            out.append(_alert("berth_queue", "high" if len(g) >= 4 else "medium", latest,
                              f"{len(g)} ships are waiting for Berth {berth}",
                              f"Ships: {', '.join(g.vessel)}. Longest wait so far {g.wait.max():.1f} days.",
                              reason="Want of berth", berth=str(berth), ongoing=True, value=int(len(g)),
                              check="Check when the ships at this berth will sail, and whether another berth can take one of the waiting ships."))
    return out


@lru_cache(maxsize=1)
def stays() -> pd.DataFrame:
    s = json.loads(STAYS.read_text(encoding="utf-8"))
    s = s if isinstance(s, list) else list(s.values())[0]
    d = pd.DataFrame(s)
    d["berth"] = d["berth_no"].map(vr.normalize_berth)
    d["cargo_class"] = [vr.classify_cargo(c, b)["cargo_class"] for c, b in zip(d.cargo, d.berth_no)]
    d["family"] = [ts.classify_cargo(ts._clean_code(str(c or "")))[0] for c in d.cargo]
    d = d[~d.cargo_class.isin(["non_cargo", "cruise", "unknown"]) & d.berth.notna() & ~d.vessel_norm.fillna("").str.contains(TUG_ONLY_RE)].copy()
    d["confirmed"] = (d.status == "sailed") & d.confidence.isin(["exact", "date_only"])
    d["last_seen_date"] = pd.to_datetime(d.last_seen_date)
    d["hours"] = d.duration_hours.astype(float)
    return d


def _stay_norms(d: pd.DataFrame) -> tuple[dict, dict]:
    c = d[d.confirmed]
    by_fb = {k: {"median": float(g.hours.median()), "p90": float(g.hours.quantile(0.9)), "n": int(len(g))}
             for k, g in c.groupby(["family", "berth"]) if len(g) >= 8}
    by_f = {k: {"median": float(g.hours.median()), "p90": float(g.hours.quantile(0.9)), "n": int(len(g))}
            for k, g in c.groupby("family") if len(g) >= 8}
    return by_fb, by_f


@lru_cache(maxsize=1)
def _ministry_trt() -> dict:
    """NMPA's 2024-25 average turnaround by cargo (Ministry), as a reference line."""
    try:
        i = pd.read_csv(BPS_IND)
    except FileNotFoundError:
        return {}
    i = i[(i.port == "New Mangalore") & (i.year == "2024-25") & (i.metric == "turnaround_h")].dropna(subset=["value"])
    m = dict(zip(i.commodity, i.value))
    return {"Crude oil": m.get("POL crude"), "Petroleum products (fuels)": m.get("POL products"), "LPG": m.get("LPG"),
            "Coal": m.get("Thermal coal"), "Iron ore": m.get("Iron ore"), "Fertilizer and chemicals": m.get("Fertilisers & FRM"),
            "Containers": m.get("Containers")}


def _stay_alerts(latest: pd.Timestamp) -> list[dict]:
    d = stays()
    by_fb, by_f = _stay_norms(d)
    trt = _ministry_trt()
    out = []
    since = latest - pd.Timedelta(days=WINDOW_DAYS)
    for r in d[d.last_seen_date >= since].itertuples():
        n = by_fb.get((r.family, r.berth)) or by_f.get(r.family)
        if not n:
            continue
        ongoing = (not r.confirmed) and r.last_seen_date == latest and r.status == "unconfirmed"
        if not (r.confirmed or ongoing):
            continue
        if r.confirmed and r.hours > 20 * 24:
            out.append(_alert("check_record", "check", r.last_seen_date, f"Check the record: {r.vessel_norm} at Berth {r.berth} for {r.hours / 24:.0f} days",
                              "A confirmed stay over 20 days is unusual; it may be a lay-by, a repair, or two calls joined by mistake.",
                              cargo=str(r.cargo), berth=str(r.berth), check="Confirm against NMPA's berth records.", source=SRC_DAILY + " (berth stays)"))
            continue
        if r.hours <= max(n["p90"], 1.5 * n["median"]):
            continue
        where = f"at Berth {r.berth}" if (r.family, r.berth) in by_fb else "at any berth"
        ref = trt.get(r.family)
        out.append(_alert(
            "long_stay", "high" if r.hours > 2 * n["median"] else "medium", r.last_seen_date,
            f"{r.vessel_norm} ({r.family.lower()}) {'has been' if ongoing else 'was'} at Berth {r.berth} for {r.hours / 24:.1f} days"
            + (" and has not sailed yet" if ongoing else ""),
            f"Confirmed stays with {r.family.lower()} {where} usually last {n['median'] / 24:.1f} days; 9 in 10 under {n['p90'] / 24:.1f} days "
            f"({n['n']} stays)." + (f" Ministry average turnaround for this cargo at NMPA in 2024-25: {ref:.0f} hours." if ref else ""),
            cargo=str(r.cargo), berth=str(r.berth), ongoing=ongoing, value=round(r.hours / 24, 2),
            check="Ask the terminal and the agent what slowed cargo work (equipment, cargo supply, weather, documents).",
            source=SRC_DAILY + " (berth stays)"))
    return out


def _etd(s: str, rep: pd.Timestamp):
    m = re.match(r"^'?\s*(\d{1,2})\s*[/\\]\s*(\d{1,2})", s or "")
    if not m:
        return None
    day, mon = int(m.group(1)), int(m.group(2))
    for y in (rep.year, rep.year + 1, rep.year - 1):
        try:
            c = pd.Timestamp(year=y, month=mon, day=day)
        except ValueError:
            continue
        if -5 <= (c - rep).days <= 40:
            return c
    return None


@lru_cache(maxsize=1)
def departure_slips() -> pd.DataFrame:
    days, _ = _reports()
    sails: dict[str, set] = {}
    for d in days:
        for m in d.get("movements", []):
            if m.get("event_type") == "sails" and m.get("date"):
                sails.setdefault(ts._vessel_norm(m.get("vessel_name", "")), set()).add(pd.Timestamp(m["date"]))
    rows = []
    for d in days:
        rep = pd.Timestamp(d["report_date"])
        for r in d.get("berthed", []):
            e, v = _etd(r.get("etd"), rep), ts._vessel_norm(r.get("vessel_name", ""))
            if e is None or not v or (e - rep).days not in (0, 1):
                continue
            s = [x for x in sails.get(v, ()) if rep <= x <= rep + pd.Timedelta(days=30)]
            if s:
                rows.append({"vessel": v, "berth": vr.normalize_berth(r.get("berth_no")), "cargo": ts._clean_code(str(r.get("cargo") or "")),
                             "agent": r.get("agent", ""), "etd": e, "sailed": min(s), "slip_days": (min(s) - e).days})
    x = pd.DataFrame(rows)
    if len(x):
        x = x[~x.vessel.str.contains(TUG_ONLY_RE)]
    return x.drop_duplicates(subset=["vessel", "etd"]) if len(x) else x


def _slip_alerts(latest: pd.Timestamp) -> list[dict]:
    x = departure_slips()
    out = []
    if x.empty:
        return out
    since = latest - pd.Timedelta(days=WINDOW_DAYS)
    for r in x[(x.sailed >= since) & (x.slip_days > 10)].itertuples():
        out.append(_alert("check_record", "check", r.sailed, f"Check the record: {r.vessel} shown sailing {r.slip_days} days after its stated departure",
                          "A slip over 10 days is usually a later call matched to an old departure date, not a real delay.",
                          cargo=r.cargo, agent=r.agent, berth=str(r.berth or ""), check="Confirm the sailing date before using it."))
    for r in x[(x.sailed >= since) & (x.slip_days >= 3) & (x.slip_days <= 10)].itertuples():
        out.append(_alert("departure_slip", "high" if r.slip_days >= 5 else "medium", r.sailed,
                          f"{r.vessel} sailed {r.slip_days} days after its stated departure",
                          f"Departure given the day before: {r.etd:%d %b}; sailed {r.sailed:%d %b}. "
                          f"{(x.slip_days <= 0).mean() * 100:.0f}% of ships sail on or before the date given the day before.",
                          cargo=r.cargo, agent=r.agent, berth=str(r.berth or ""), value=int(r.slip_days),
                          check="Ask the agent what held the ship; a late departure delays the next ship for this berth."))
    rec = x[(x.sailed >= latest - pd.Timedelta(days=60)) & (x.slip_days <= 10)]
    for berth, g in rec[rec.slip_days >= 2].groupby("berth"):
        if len(g) >= 3:
            out.append(_alert("departure_slip", "medium", g.sailed.max(), f"Berth {berth}: {len(g)} departures slipped 2 days or more in 60 days",
                              f"Average slip {g.slip_days.mean():.1f} days. Ships: {', '.join(g.vessel.head(5))}.",
                              berth=str(berth), value=int(len(g)),
                              check="A pattern at one berth: check equipment, cargo supply and the berth plan for this berth."))
    return out


def _record_checks(ev: pd.DataFrame, latest: pd.Timestamp) -> list[dict]:
    out = []
    since = latest - pd.Timedelta(days=WINDOW_DAYS)
    for r in ev[(ev.wait > 30) & ~ev.court_arrest & (ev.last_seen >= since - pd.Timedelta(days=WINDOW_DAYS))].itertuples():
        out.append(_alert("check_record", "check", r.last_seen, f"Check the record: {r.vessel} shown waiting {r.wait:.0f} days",
                          f"Reason given: {r.reason or 'none'}. A wait over 30 days is far outside the usual range; it may be a lay-up, "
                          "a non-cargo call or a typing error in the report.", reason=r.reason, agent=r.agent, cargo=r.cargo,
                          check="Confirm with NMPA before using this ship in any average."))
    days, _ = _reports()
    have = {pd.Timestamp(d["report_date"]) for d in days}
    missing = [d for d in pd.date_range(since, latest) if d not in have and d.dayofweek != 6]
    if missing:
        out.append(_alert("check_record", "check", latest, f"{len(missing)} daily reports missing in the last {WINDOW_DAYS} days (Sundays excepted)",
                          "Missing days: " + ", ".join(d.strftime("%d %b") for d in missing[:12]) + ("..." if len(missing) > 12 else "")
                          + ". Waits and stays spanning these days are less certain.",
                          check="Download the missing reports from NMPA's archive (scripts/download_daily_reports.py).", value=len(missing)))
    return out


SEV_ORDER = {"high": 0, "medium": 1, "info": 2, "check": 3}


@lru_cache(maxsize=1)
def all_alerts() -> dict[str, Any]:
    ev = waiting_events()
    _, latest = _reports()
    # cargo trends (falling or rising cargo) are Trade Intelligence's subject: shown in its Action list, not here
    alerts = (_waiting_alerts(ev, latest) + _stay_alerts(latest) + _slip_alerts(latest) + _record_checks(ev, latest))
    alerts.sort(key=lambda a: (not a["ongoing"], SEV_ORDER.get(a["severity"], 9), a["date"]), reverse=False)
    alerts.sort(key=lambda a: (SEV_ORDER.get(a["severity"], 9), not a["ongoing"], [-int(x) for x in a["date"].split("-")]))
    for i, a in enumerate(alerts, 1):
        a["id"] = i
    counts = pd.Series([a["severity"] for a in alerts]).value_counts().to_dict() if alerts else {}
    by_type = pd.Series([a["label"] for a in alerts]).value_counts().to_dict() if alerts else {}
    return {"as_of": latest.strftime("%Y-%m-%d"), "window_days": WINDOW_DAYS, "alerts": alerts, "counts": counts, "by_type": by_type,
            "rules": RULES, "labels": LABELS}


def waiting_breakdown() -> dict[str, Any]:
    """Why ships wait, month by month, and which customers' unreadiness costs most ship-days (cargo calls only)."""
    ev = waiting_events()
    ok = ev[~ev.non_cargo & ev.wait.notna()].copy()
    ok["month"] = ok.first_seen.dt.strftime("%Y-%m")
    by_month = ok.pivot_table(index="month", columns="bucket", values="wait", aggfunc="sum", fill_value=0).round(1)
    cust = (ok[ok.bucket == "Receiver / shipper / vessel not ready"].groupby("customer")
            .agg(ships=("wait", "size"), ship_days=("wait", "sum"), avg_wait=("wait", "mean")).sort_values("ship_days", ascending=False))
    fam = ok.groupby("family").agg(events=("wait", "size"), median_wait=("wait", "median"), p90_wait=("wait", lambda s: s.quantile(0.9)),
                                   ship_days=("wait", "sum")).sort_values("ship_days", ascending=False)
    total = float(ok.wait.sum())
    return {"by_month": by_month.reset_index().to_dict(orient="records"), "buckets": list(by_month.columns),
            "customers": cust.head(12).round(1).reset_index().to_dict(orient="records"),
            "families": fam.round(2).reset_index().to_dict(orient="records"),
            "share_customer_side_pct": round(float(ok[ok.bucket == "Receiver / shipper / vessel not ready"].wait.sum()) / total * 100, 1) if total else None,
            "share_port_side_pct": round(float(ok[ok.bucket == "No berth free"].wait.sum()) / total * 100, 1) if total else None,
            "ship_days": round(total, 1), "events": int(len(ok)), "excluded_non_cargo": int(ev.non_cargo.sum()),
            "period": {"from": ok.first_seen.min().strftime("%Y-%m-%d"), "to": ok.last_seen.max().strftime("%Y-%m-%d")},
            "source": SRC_DAILY}
