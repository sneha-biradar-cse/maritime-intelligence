"""Sagar Aankalan cockpit: NMPA's position in the Ministry's Logistics Port Performance Index (LPPI).

What it does, in plain words:
  1. Last official year (2024-25): recomputes an LPPI-style score for every major port, per cargo type, from the
     Ministry's own published statistics, using the Ministry's published method (TOPSIS; half the score for the
     level reached, half for the improvement on the previous year).
  2. This year so far: compares NMPA's own monthly indicators with the same months last year, and says which ones
     are improving (earning points) and which are getting worse (losing points).
  3. What it takes: the turnaround the rest of the year needs to beat last year, and what-if improvements.

Sources of truth: where NMPA stood in 2024-25 comes from the official LPPI tables themselves (data/lppi_official_2024_25.csv).
The replica (official weights, data/lppi_weights.json) is used only to find the indicators that hold NMPA back and for what-if
questions; it compares the major ports only, lacks container dwell time and idle time in %, and is checked group by group
against the official scores (validation()).
"""
from __future__ import annotations
import json
from functools import lru_cache
from pathlib import Path
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[3]
DATA = ROOT / "data"
IND = DATA / "ministry_bps_2024_25" / "major_ports_indicators_by_commodity_2023_2025.csv"
VOL = DATA / "major_ports_annual_port_commodity.csv"
PERF = DATA / "nmpa_performance_monthly.csv"
WEIGHTS = DATA / "lppi_weights.json"
OFFICIAL = DATA / "lppi_official_2024_25.csv"
SMP = "Syama Prasad Mookerjee"   # Kolkata Dock System + Haldia Dock Complex, one port in the official ranking

SEGMENTS = {
    "Liquid bulk": {"commodities": ["POL crude", "POL products", "LPG", "Other liquid bulk"], "threshold": 5000.0, "unit": "000 t"},
    "Dry bulk": {"commodities": ["Iron ore", "Coking coal", "Thermal coal", "Fertilisers & FRM", "Other dry bulk"], "threshold": 5000.0, "unit": "000 t"},
    "Container": {"commodities": ["Containers"], "threshold": 500.0, "unit": "000 TEU"},
}
# indicator -> (+1 more is better, -1 less is better)
INDICATORS = {"cargo": +1, "output_per_berth_day_t": +1, "turnaround_h": -1, "prebirthing_wait_h": -1, "idle_at_berth_h": -1}
LABELS = {"cargo": "Cargo handled", "output_per_berth_day_t": "Output per ship berth-day", "turnaround_h": "Turnaround time",
          "prebirthing_wait_h": "Waiting before berthing", "idle_at_berth_h": "Idle time at berth"}
PORT_MAP = {"SMP Kolkata": "Kolkata Dock System", "SMP Haldia": "Haldia Dock Complex"}
SOURCE_LPPI = "https://shipmin.gov.in/sites/default/files/Final%20LPPI%202024-25%20new_0.pdf"


def weights() -> dict:
    if WEIGHTS.exists():
        return json.loads(WEIGHTS.read_text())
    return {"status": "assumed", "note": "Equal weights assumed until the official Tables 1-3 of the LPPI report are read.",
            "level_vs_improvement": [0.5, 0.5], "indicators": {k: 1.0 for k in INDICATORS}}


@lru_cache(maxsize=1)
def _indicators() -> pd.DataFrame:
    return pd.read_csv(IND)


@lru_cache(maxsize=1)
def _volumes() -> pd.DataFrame:
    v = pd.read_csv(VOL)
    v["port"] = v.port.replace(PORT_MAP)
    return v[v.port != "All Ports"]


def _commodity_tonnes(vol_row: pd.Series) -> dict:
    """Tonnes ('000) per commodity, to weight commodity indicators into a cargo-type figure.
    POL crude and products are reported together, so they are weighted equally; 'other' cargo gets a small weight."""
    pol, others = float(vol_row.pol_crude_and_products), float(vol_row.others)
    return {"POL crude": pol / 2, "POL products": pol / 2, "LPG": float(vol_row.lpg_lng), "Other liquid bulk": 0.25 * others,
            "Iron ore": float(vol_row.iron_ore), "Coking coal": float(vol_row.coking_coal),
            "Thermal coal": float(vol_row.thermal_coal) + float(vol_row.other_coal),
            "Fertilisers & FRM": float(vol_row.fertilizer_frm_dry), "Other dry bulk": 0.25 * others, "Containers": float(vol_row.container_tonnes)}


@lru_cache(maxsize=4)
def segment_table(year: str) -> pd.DataFrame:
    """One row per port and cargo type: cargo handled and the four time/productivity indicators."""
    ind, vol = _indicators(), _volumes()
    rows = []
    for port in sorted(ind.port.unique()):
        vr = vol[(vol.port == port) & (vol.financial_year == year)]
        if vr.empty:
            continue
        vr = vr.iloc[0]
        tonnes = _commodity_tonnes(vr)
        for seg, cfg in SEGMENTS.items():
            if seg == "Container":
                cargo = float(vr.teu_thousand)
            else:   # 'other' cargo is not split between liquid and dry in the statistics, so it is left out of the volume
                cargo = sum(tonnes[c] for c in cfg["commodities"] if c not in ("Other liquid bulk", "Other dry bulk"))
            if cargo <= 0:
                continue
            rec = {"port": port, "segment": seg, "year": year, "cargo": cargo,
                   "category": "large" if cargo >= cfg["threshold"] else "small"}
            # a commodity counts only where the port actually handled ships of it: in these tables a turnaround of 0
            # means 'no ships', not 'instant', so zeros would distort the comparison
            trt = ind[(ind.port == port) & (ind.year == year) & (ind.metric == "turnaround_h") & ind.commodity.isin(cfg["commodities"])]
            handled = set(trt[trt.value > 0].commodity)
            if not handled:
                continue
            for metric in ("output_per_berth_day_t", "turnaround_h", "prebirthing_wait_h", "idle_at_berth_h"):
                sub = ind[(ind.port == port) & (ind.year == year) & (ind.metric == metric) & ind.commodity.isin(handled)].dropna(subset=["value"])
                if metric in ("output_per_berth_day_t", "idle_at_berth_h"):
                    sub = sub[sub.value > 0]   # an idle time of exactly 0 for a cargo the port handles means 'not reported'
                w = np.array([tonnes.get(c, 0.0) for c in sub.commodity]) if len(sub) else np.array([])
                if len(sub) and w.sum() > 0:
                    rec[metric] = float(np.average(sub.value, weights=w))
                elif len(sub):
                    rec[metric] = float(sub.value.mean())
                else:
                    rec[metric] = np.nan
            rows.append(rec)
    t = pd.DataFrame(rows)
    smp = t[t.port.isin(["Kolkata Dock System", "Haldia Dock Complex"])]
    merged = []
    for seg, g in smp.groupby("segment"):
        rec = {"port": SMP, "segment": seg, "year": year, "cargo": float(g.cargo.sum())}
        rec["category"] = "large" if rec["cargo"] >= SEGMENTS[seg]["threshold"] else "small"
        for metric in ("output_per_berth_day_t", "turnaround_h", "prebirthing_wait_h", "idle_at_berth_h"):
            v = g.dropna(subset=[metric])
            rec[metric] = float(np.average(v[metric], weights=v.cargo)) if len(v) and v.cargo.sum() > 0 else np.nan
        merged.append(rec)
    t = pd.concat([t[~t.port.isin(["Kolkata Dock System", "Haldia Dock Complex"])], pd.DataFrame(merged)], ignore_index=True)
    # use the same groups as the official ranking where it lists the port
    off = official()
    for (seg, cat), g in off[off.port_type == "Major"].groupby(["segment", "category"]):
        t.loc[(t.segment == seg) & t.port.isin(g.port), "category"] = cat
    return t


@lru_cache(maxsize=1)
def official() -> pd.DataFrame:
    return pd.read_csv(OFFICIAL)


def topsis(matrix: pd.DataFrame, impacts: dict, w: dict) -> pd.Series:
    """TOPSIS score 0-100 (closeness to the ideal port). Missing values take the column median."""
    cols = [c for c in impacts if c in matrix]
    X = matrix[cols].astype(float)
    X = X.fillna(X.median())
    norm = np.sqrt((X ** 2).sum()).replace(0, 1.0)
    V = X / norm * pd.Series({c: w.get(c, 1.0) for c in cols}) / sum(w.get(c, 1.0) for c in cols)
    best = pd.Series({c: V[c].max() if impacts[c] > 0 else V[c].min() for c in cols})
    worst = pd.Series({c: V[c].min() if impacts[c] > 0 else V[c].max() for c in cols})
    d_best = np.sqrt(((V - best) ** 2).sum(axis=1))
    d_worst = np.sqrt(((V - worst) ** 2).sum(axis=1))
    return (100 * d_worst / (d_best + d_worst).replace(0, np.nan)).fillna(50.0)


def ranking(year: str = "2024-25", prev: str = "2023-24", overrides: dict | None = None, w: dict | None = None) -> pd.DataFrame:
    """LPPI-style score per port within each cargo type and size category (major ports only).
    overrides: {(segment, indicator): multiplier} applied to NMPA's current-year value, for what-if questions."""
    w = w or weights()
    lv, im = w["level_vs_improvement"]
    cur, old = segment_table(year).copy(), segment_table(prev)
    if overrides:
        for (seg, ind), mult in overrides.items():
            m = (cur.port == "New Mangalore") & (cur.segment == seg)
            cur.loc[m, ind] = cur.loc[m, ind] * mult
    out = []
    for (seg, cat), g in cur.groupby(["segment", "category"]):
        g = g.set_index("port")
        wseg = w.get("indicators_by_segment", {}).get(seg, w["indicators"])
        level = topsis(g, INDICATORS, wseg)
        o = old[old.segment == seg].set_index("port").reindex(g.index)
        imp = pd.DataFrame(index=g.index)
        for k, sign in INDICATORS.items():
            imp[k] = sign * (g[k] - o[k]) / o[k].abs().replace(0, np.nan)
        improvement = topsis(imp, {k: +1 for k in INDICATORS}, wseg) if im > 0 else level * 0
        score = lv * level + im * improvement
        res = pd.DataFrame({"segment": seg, "category": cat, "level_score": level.round(2), "improvement_score": improvement.round(2),
                            "score": score.round(2)})
        res["rank"] = res.score.rank(ascending=False, method="min").astype(int)
        res["ports_in_group"] = len(res)
        out.append(pd.concat([res, g[list(INDICATORS)].round(2)], axis=1).reset_index())
    return pd.concat(out, ignore_index=True).sort_values(["segment", "category", "rank"])


def validation(level_vs_improvement: tuple | None = None) -> list[dict]:
    """Compare the replica with the official 2024-25 LPPI, major ports only, group by group:
    same order? (Spearman rank correlation), same NMPA place among major ports?"""
    r = ranking() if level_vs_improvement is None else _ranking_with(level_vs_improvement)
    off = official()
    checks = []
    for (seg, cat), g in off[off.port_type == "Major"].groupby(["segment", "category"]):
        rep = r[(r.segment == seg) & (r.category == cat) & r.port.isin(g.port)].copy()
        both = g.merge(rep[["port", "score"]], on="port", suffixes=("_official", "_replica"))
        if len(both) < 2:
            continue
        both["rank_official"] = both.score_official.rank(ascending=False)
        both["rank_replica"] = both.score_replica.rank(ascending=False)
        rho = float(both.rank_official.corr(both.rank_replica, method="spearman"))
        nm = both[both.port == "New Mangalore"]
        label = f"{seg}, " + ({"Container": "under 0.5 million TEU" if cat == "small" else "0.5 million TEU or more"}.get(seg) or ("5 MT or more" if cat == "large" else "under 5 MT"))
        checks.append({"group": label, "segment": seg, "category": cat, "ports_compared": int(len(both)),
                       "order_agreement": round(rho, 2),
                       "official_order": list(both.sort_values("rank_official").port), "replica_order": list(both.sort_values("rank_replica").port),
                       "nmpa_official_rank_among_majors": int(nm.rank_official.iloc[0]) if len(nm) else None,
                       "nmpa_replica_rank_among_majors": int(nm.rank_replica.iloc[0]) if len(nm) else None,
                       "matches": bool(rho >= 0.7 and (len(nm) == 0 or int(nm.rank_official.iloc[0]) == int(nm.rank_replica.iloc[0])))})
    return checks


def _ranking_with(level_vs_improvement: tuple) -> pd.DataFrame:
    w = dict(weights()); w["level_vs_improvement"] = list(level_vs_improvement)
    return ranking(w=w)


def official_view() -> dict:
    """The official 2024-25 result: every port's score and rank, and NMPA's place, per group."""
    off = official()
    out = {}
    for (seg, cat), g in off.groupby(["segment", "category"]):
        if "New Mangalore" not in set(g.port):
            continue
        g = g.sort_values("rank")
        majors = g[g.port_type == "Major"].reset_index(drop=True)
        nm = g[g.port == "New Mangalore"].iloc[0]
        out[seg] = {"category": cat, "rank": int(nm["rank"]), "ports_in_group": int(len(g)), "score": float(nm.score),
                    "rank_among_majors": int(majors.index[majors.port == "New Mangalore"][0]) + 1, "majors_in_group": int(len(majors)),
                    "leader": g.iloc[0].port, "leader_score": float(g.iloc[0].score), "ports": g[["port", "score", "rank", "port_type"]].to_dict(orient="records"),
                    "source": g.iloc[0].source}
    return out


def nmpa_position() -> list[dict]:
    r = ranking()
    n = r[r.port == "New Mangalore"]
    out = []
    for _, row in n.iterrows():
        g = r[(r.segment == row.segment) & (r.category == row.category)]
        leader = g.sort_values("rank").iloc[0]
        gaps = []
        for k, sign in INDICATORS.items():
            col = g[k].dropna()
            if pd.isna(row[k]) or col.empty:
                continue
            best, mid = (col.max() if sign > 0 else col.min()), col.median()
            # position 0 = best in the group, 100 = worst: comparable across indicators with different units
            span = (col.max() - col.min()) or 1.0
            position = (best - row[k]) * sign / span * 100
            gaps.append({"indicator": LABELS[k], "key": k, "nmpa": round(float(row[k]), 2), "group_middle": round(float(mid), 2),
                         "best": round(float(best), 2), "best_port": g.loc[(g[k] - best).abs().idxmin(), "port"],
                         "gap_to_best": round(float((best - row[k]) * sign), 2), "better_than_middle": bool(sign * (row[k] - mid) > 0),
                         "vs_middle": ("better" if sign * (row[k] - mid) > 1e-9 else ("worse" if sign * (row[k] - mid) < -1e-9 else "same")),
                         "worse_by_pct_of_middle": round(float(max(0.0, -sign * (row[k] - mid)) / abs(mid) * 100), 1) if mid else 0.0,
                         "position_0_best_100_worst": round(float(position), 1)})
        out.append({"segment": row.segment, "category": row.category, "rank": int(row["rank"]), "ports_in_group": int(row.ports_in_group),
                    "score": float(row.score), "leader": leader.port, "leader_score": float(leader.score),
                    "level_score": float(row.level_score), "improvement_score": float(row.improvement_score),
                    "gaps": sorted(gaps, key=lambda x: -x["position_0_best_100_worst"])})
    return out


def what_if(segment: str, turnaround_change_pct: float = 0.0, waiting_change_pct: float = 0.0, output_change_pct: float = 0.0) -> dict:
    """NMPA's score and rank in 2024-25 if its turnaround, waiting or output had been different by the given %."""
    base = ranking()
    ov = {(segment, "turnaround_h"): 1 + turnaround_change_pct / 100, (segment, "prebirthing_wait_h"): 1 + waiting_change_pct / 100,
          (segment, "output_per_berth_day_t"): 1 + output_change_pct / 100}
    new = ranking(overrides=ov)
    b = base[(base.port == "New Mangalore") & (base.segment == segment)].iloc[0]
    n = new[(new.port == "New Mangalore") & (new.segment == segment)].iloc[0]
    return {"segment": segment, "before": {"score": float(b.score), "rank": int(b["rank"])},
            "after": {"score": float(n.score), "rank": int(n["rank"])}, "ports_in_group": int(n.ports_in_group)}


@lru_cache(maxsize=1)
def _perf() -> pd.DataFrame:
    return pd.read_csv(PERF)


def this_year() -> dict:
    """NMPA's own year-to-date indicators vs the same months last year (latest monthly report)."""
    p = _perf()
    latest = p.report_month.max()
    y = p[(p.report_month == latest) & (p.period == "ytd")]
    seg_map = {"overall": "All cargo", "liquid_bulk": "Liquid bulk", "dry_bulk": "Dry bulk", "container": "Container"}
    metric_map = {"turn_round_time_hrs": ("Turnaround time", "h", -1), "pre_berthing_detention_days": ("Waiting before berthing (port account)", "days", -1),
                  "output_per_berth_day_t": ("Output per ship berth-day", "t", +1), "idle_time_pct": ("Idle time at berth", "%", -1),
                  "traffic_t": ("Cargo handled", "t", +1)}
    rows = []
    for cat, seg in seg_map.items():
        for m, (label, unit, sign) in metric_map.items():
            cur = y[(y.category == cat) & (y.metric == m) & (y.year == "current")].value
            prv = y[(y.category == cat) & (y.metric == m) & (y.year == "previous")].value
            if cur.empty or prv.empty or prv.iloc[0] == 0:
                continue
            c, pv = float(cur.iloc[0]), float(prv.iloc[0])
            chg = (c - pv) / abs(pv) * 100
            rows.append({"segment": seg, "indicator": label, "unit": unit, "this_year": c, "last_year": pv, "change_pct": round(chg, 1),
                         "status": "improving" if sign * chg > 0.5 else ("worse" if sign * chg < -0.5 else "about the same")})
    first = pd.Period(latest, "M")
    fy_start = pd.Period(f"{first.year if first.month >= 4 else first.year - 1}-04", "M")
    return {"report_month": latest, "period": f"{fy_start.strftime('%b %Y')} to {first.strftime('%b %Y')}", "rows": rows,
            "source": "NMPA monthly operational performance statements (year to date)"}


def turnaround_needed() -> dict:
    """Average turnaround NMPA needs for the rest of the year to finish no worse than last year's full-year figure.
    Ship-weighted; assumes the rest of the year has as many ships as the same months last year."""
    p = _perf()
    latest = p.report_month.max()
    y = p[(p.report_month == latest) & (p.period == "ytd") & (p.category == "overall")]
    get = lambda m, yr: float(y[(y.metric == m) & (y.year == yr)].value.iloc[0])
    ships_now, trt_now = get("vessels", "current"), get("turn_round_time_hrs", "current")
    ships_prev_ytd = get("vessels", "previous")
    fy = p[(p.report_month == p[p.report_month.str.endswith("-03")].report_month.max()) & (p.period == "ytd") & (p.category == "overall")]
    full_trt = float(fy[(fy.metric == "turn_round_time_hrs") & (fy.year == "current")].value.iloc[0])
    full_ships = float(fy[(fy.metric == "vessels") & (fy.year == "current")].value.iloc[0])
    rest_ships = max(full_ships - ships_prev_ytd, 1.0)
    needed = (full_trt * (ships_now + rest_ships) - trt_now * ships_now) / rest_ships
    return {"last_full_year_turnaround_h": round(full_trt, 2), "this_year_so_far_h": round(trt_now, 2), "ships_so_far": int(ships_now),
            "expected_ships_rest_of_year": int(rest_ships), "needed_rest_of_year_h": round(needed, 2), "report_month": latest,
            "method": "ship-weighted average; remaining ships assumed equal to the same months last year"}
