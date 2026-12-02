"""The Chairperson's monthly report (Executive Dashboard), on real data.

Plain words: one page for NMPA's management with the headline of each subject and the decisions it calls for. It does not
copy any module: it takes each headline from the same function the module itself uses, so the numbers always agree, and
every item says which tab holds the detail.

Sections: target, ranking and turnaround, alerts needing attention, cargo signals, customers and country risks,
incentives, and decisions this month. Each section is built separately, so one missing source never blocks the report.
"""
from __future__ import annotations

import datetime as dt
from io import BytesIO
from typing import Any, Callable


def _safe(fn: Callable[[], Any]) -> tuple[Any, str | None]:
    try:
        return fn(), None
    except Exception as e:  # a missing source must not stop the whole report
        return None, f"{type(e).__name__}: {e}"


def _mt(t: float | None) -> str:
    return "n/a" if t is None else f"{t / 1e6:,.2f} MMT"


def _target() -> dict[str, Any]:
    from backend.app.services import trade_target as tt
    t = tt.get_target_tracker()
    if not t.get("available"):
        return {"available": False}
    ml = t.get("months_left") or 0
    months_left = len(ml) if isinstance(ml, (list, tuple)) else int(ml)
    need, last = t.get("needed_per_month_tonnes"), t.get("last_year_same_months_per_month_tonnes")
    on_track = (need is not None and last is not None and need <= last)
    return {"available": True, "financial_year": t["financial_year"], "target_t": t["target_tonnes"], "done_t": t["done_tonnes"],
            "done_pct": t["done_share_of_target_pct"], "latest_month": t["latest_month"], "months_left": months_left,
            "needed_per_month_t": need, "last_year_per_month_t": last, "growth_so_far_pct": t.get("growth_so_far_pct"),
            "growth_needed_pct": t.get("growth_needed_on_last_year_pct"), "on_track": bool(on_track),
            "projection_t": t.get("projection_if_growth_continues_tonnes"), "source": t.get("target_source", ""),
            "plain": (f"{_mt(t['done_tonnes'])} handled so far in {t['financial_year']} ({t['done_share_of_target_pct']:.1f}% of the "
                      f"{_mt(t['target_tonnes'])} target, to {t['latest_month']}). The remaining {months_left} months need "
                      f"{_mt(need)} a month" + (f", against {_mt(last)} a month in the same months last year." if last else ".")),
            "tab": "Trade Intelligence"}


def _ranking() -> dict[str, Any]:
    from backend.app.services import lppi_cockpit as L
    off, tn, ty = L.official_view(), L.turnaround_needed(), L.this_year()
    worse = [r for r in ty["rows"] if r["status"] == "worse" and r["segment"] != "All cargo"]
    return {"official": {k: {"rank": v["rank"], "of": v["ports_in_group"], "score": v["score"], "rank_among_majors": v["rank_among_majors"],
                             "majors": v["majors_in_group"]} for k, v in off.items()},
            "turnaround_so_far_h": tn["this_year_so_far_h"], "turnaround_needed_h": tn["needed_rest_of_year_h"],
            "turnaround_last_year_h": tn["last_full_year_turnaround_h"], "worse_indicators": len(worse), "period": ty["period"],
            "plain": (f"Official 2024-25 ranking: containers {off['Container']['rank']} of {off['Container']['ports_in_group']}, liquid bulk "
                      f"{off['Liquid bulk']['rank']} of {off['Liquid bulk']['ports_in_group']}, dry bulk {off['Dry bulk']['rank']} of "
                      f"{off['Dry bulk']['ports_in_group']}. Ship turnaround so far this year {tn['this_year_so_far_h']:.1f} h against "
                      f"{tn['last_full_year_turnaround_h']:.1f} h last year; to finish no worse, the rest of the year needs "
                      f"{tn['needed_rest_of_year_h']:.1f} h."),
            "tab": "Sagar Aankalan"}


def _alerts() -> dict[str, Any]:
    from backend.app.services import delay_alerts as D
    a = D.all_alerts()
    serious = [x for x in a["alerts"] if x["severity"] == "high"]
    serious.sort(key=lambda x: (not x["ongoing"], -int(x["date"].replace("-", ""))))
    return {"as_of": a["as_of"], "counts": a["counts"], "top": [{k: x[k] for k in ("type", "label", "title", "date", "ongoing", "what_to_check")}
                                                                for x in serious[:5]],
            "plain": f"{a['counts'].get('high', 0)} serious and {a['counts'].get('medium', 0)} medium alerts in the last {a['window_days']} days "
                     f"(reports to {a['as_of']}).", "tab": "Anomaly Detection"}


def _waiting() -> dict[str, Any]:
    from backend.app.services import delay_alerts as D
    w = D.waiting_breakdown()
    top = w["customers"][:3]
    return {"customer_side_pct": w["share_customer_side_pct"], "port_side_pct": w["share_port_side_pct"], "top_customers": top,
            "plain": (f"{w['share_customer_side_pct']:.0f}% of ship waiting was on the customer's side (cargo or documents not ready), "
                      f"{w['share_port_side_pct']:.0f}% for want of a berth. Most: "
                      + ", ".join(f"{c['customer']} ({c['ship_days']:.0f} ship-days)" for c in top) + "."),
            "tab": "Anomaly Detection"}


def _cargo() -> dict[str, Any]:
    from backend.app.services import trade_intelligence as ti
    a = ti.get_trade_alerts()
    items = [{"commodity": x.get("commodity"), "signal": x.get("signal"), "message": x.get("message", "")} for x in a.get("alerts", [])][:5]
    return {"as_of": a.get("as_of"), "items": items,
            "plain": (f"{len(a.get('alerts', []))} cargo signals (sharp falls, surges or irregular cargo) in the latest statements."
                      if a.get("alerts") else "No sharp fall or surge in any cargo in the latest monthly statements."),
            "tab": "Trade Intelligence"}


def _customers() -> dict[str, Any]:
    from backend.app.services import incentive_engine as ie
    k = ie.get_key_customers()
    high = [r for r in k.get("rows", []) if r.get("risk") == "High"][:4]
    return {"at_risk_count": k.get("at_risk_count", 0), "rows": [{c: r.get(c) for c in ("customer", "main_cargo", "share_pct", "signals", "next_step")}
                                                                   for r in high],
            "plain": (f"{k.get('at_risk_count', 0)} key customers at risk: "
                      + "; ".join(f"{r['customer']} ({(r.get('signals') or ['see Incentive Engine'])[0].rstrip('.')})" for r in high[:3]) + "."
                      if high else "No key customer at high risk."),
            "tab": "Incentive Engine"}


def _countries() -> dict[str, Any]:
    from backend.app.services import trade_countries as T
    s = T.summary()
    return {"plain": s["headline"], "year": s["year"], "tab": "Trade Intelligence"}


def _incentives() -> dict[str, Any]:
    from backend.app.services import incentive_decision_aids as da
    from backend.app.services import incentive_claims as icl
    ex, cl = da.expiring_schemes(), icl.get_claims()
    due = (ex.get("review_now", 0) or 0) + (ex.get("plan_review", 0) or 0)
    return {"schemes_due_review": due, "claims_waiting": cl.get("waiting", 0),
            "plain": f"{due} incentive scheme(s) due for review; {cl.get('waiting', 0)} rebate claim(s) waiting for a decision.",
            "tab": "Incentive Engine"}


def _decisions(r: dict[str, Any]) -> list[dict[str, str]]:
    out = []
    t, rk, w, al, cu, inc = (r.get(k) or {} for k in ("target", "ranking", "waiting", "alerts", "customers", "incentives"))
    if t.get("available") and not t.get("on_track"):
        out.append({"decision": f"Agree how to close the gap to the {_mt(t['target_t'])} target: {_mt(t['needed_per_month_t'])} a month is needed "
                                f"for the remaining {t['months_left']} months.", "owner": "Traffic", "tab": "Trade Intelligence"})
    if rk and rk.get("turnaround_needed_h") and rk["turnaround_needed_h"] < rk["turnaround_so_far_h"]:
        out.append({"decision": f"Set a turnaround goal of {rk['turnaround_needed_h']:.0f} h for the rest of the year (so far "
                                f"{rk['turnaround_so_far_h']:.1f} h), to protect the Ministry ranking.", "owner": "Marine / Traffic", "tab": "Sagar Aankalan"})
    named = set()
    if w and (w.get("customer_side_pct") or 0) >= 40 and w.get("top_customers"):
        c0 = w["top_customers"][0]["customer"]
        owner_note = ""
        for c in (cu or {}).get("rows", []):
            if c["customer"] == c0:
                owner_note = " and assign an account owner"
        out.append({"decision": f"Take up readiness with {c0}{owner_note}: customer-side waiting is {w['customer_side_pct']:.0f}% of all "
                                "ship waiting, and it counts against NMPA's turnaround.", "owner": "Traffic", "tab": "Anomaly Detection"})
        named.add(c0)
    ship = [x for x in (al or {}).get("top", []) if x.get("type") in ("long_wait", "long_stay", "departure_slip", "berth_queue")]
    if ship:
        out.append({"decision": f"Review the most serious delay: {ship[0]['title']}.", "owner": "Marine", "tab": "Anomaly Detection"})
    for c in (cu or {}).get("rows", []):
        if c["customer"] not in named:
            step = (c.get("next_step") or "see the call sheet").rstrip(".")
            out.append({"decision": f"Assign an owner for {c['customer']}: {step}.", "owner": "Traffic", "tab": "Incentive Engine"})
            break
    if inc and inc.get("schemes_due_review"):
        out.append({"decision": f"Review {inc['schemes_due_review']} incentive scheme(s) before they lapse.", "owner": "Traffic / Finance",
                    "tab": "Incentive Engine"})
    return out


SECTIONS = {"target": _target, "ranking": _ranking, "alerts": _alerts, "waiting": _waiting, "cargo": _cargo, "customers": _customers,
            "countries": _countries, "incentives": _incentives}


def build() -> dict[str, Any]:
    r: dict[str, Any] = {"prepared_on": dt.date.today().isoformat(), "unavailable": {}}
    for name, fn in SECTIONS.items():
        val, err = _safe(fn)
        r[name] = val
        if err:
            r["unavailable"][name] = err
    r["decisions"] = _decisions(r)
    r["note"] = ("Every figure comes from NMPA's published reports or the Ministry's statistics, through the module named beside it; "
                 "estimates are labelled as such in those modules.")
    return r


def pdf(r: dict[str, Any] | None = None) -> bytes:
    """The report as an A4 PDF for the Chairperson."""
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
    from reportlab.lib.units import mm
    from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
    r = r or build()
    ss = getSampleStyleSheet()
    h1 = ParagraphStyle("h1", parent=ss["Title"], fontSize=16, spaceAfter=2, textColor=colors.HexColor("#1C1917"))
    h2 = ParagraphStyle("h2", parent=ss["Heading2"], fontSize=11.5, spaceBefore=8, spaceAfter=2, textColor=colors.HexColor("#1D4E89"))
    body = ParagraphStyle("b", parent=ss["BodyText"], fontSize=9.4, leading=12.2)
    small = ParagraphStyle("s", parent=body, fontSize=7.8, leading=10, textColor=colors.HexColor("#57534E"))
    esc = lambda s: (s or "").replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    story = [Paragraph("New Mangalore Port Authority: Chairperson's monthly report", h1),
             Paragraph(f"Prepared {r['prepared_on']} from NMPA's published reports and the Ministry's statistics.", small), Spacer(1, 4 * mm)]
    order = [("target", "Cargo target"), ("ranking", "Ministry ranking and ship turnaround"), ("alerts", "Delays needing attention"),
             ("waiting", "Why ships wait"), ("cargo", "Cargo signals"), ("customers", "Key customers"), ("countries", "Where our cargo comes from"),
             ("incentives", "Incentives")]
    for key, title in order:
        sec = r.get(key)
        story.append(Paragraph(title, h2))
        if not sec or (isinstance(sec, dict) and sec.get("available") is False):
            story.append(Paragraph("Not available this month.", small))
            continue
        story.append(Paragraph(esc(sec.get("plain", "")), body))
        if key == "cargo" and sec.get("items"):
            for x in sec["items"][:3]:
                story.append(Paragraph("&bull; " + esc(x.get("message") or f"{x['commodity']}: {x['signal']}"), body))
        if key == "alerts" and sec.get("top"):
            for x in sec["top"][:4]:
                story.append(Paragraph("&bull; " + esc(x["title"]) + (" (still happening)" if x["ongoing"] else ""), body))
        story.append(Paragraph(f"Detail: {sec.get('tab', '')} tab.", small))
    story.append(Paragraph("Decisions this month", h2))
    if r["decisions"]:
        data = [["Decision", "Lead", "Detail in"]] + [[Paragraph(esc(d["decision"]), body), d["owner"], d["tab"]] for d in r["decisions"]]
        t = Table(data, colWidths=[118 * mm, 26 * mm, 32 * mm])
        t.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#E7E5E4")), ("FONTSIZE", (0, 0), (-1, -1), 8.6),
                               ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#D6D3D1")), ("VALIGN", (0, 0), (-1, -1), "TOP")]))
        story.append(t)
    else:
        story.append(Paragraph("No decision is due from this month's figures.", body))
    story += [Spacer(1, 3 * mm), Paragraph(esc(r["note"]), small)]
    buf = BytesIO()
    SimpleDocTemplate(buf, pagesize=A4, leftMargin=16 * mm, rightMargin=16 * mm, topMargin=14 * mm, bottomMargin=14 * mm,
                      title="NMPA Chairperson's monthly report").build(story)
    return buf.getvalue()
