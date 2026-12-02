"""Ship size per cargo (Trade Intelligence > Cargo & ports): are ships getting bigger or smaller?

Plain words: for each cargo, the average tonnes each ship brought or took, from NMPA's monthly commodity statements
(ships and tonnes per cargo line). Bigger ships mean fewer, longer calls, deeper berths and longer berth time.

Average ship size over a period = all tonnes / all ships in that period (not an average of monthly averages).
Compared: the latest 12 months against the 12 months before. A ship carrying two cargos is counted under each, so sizes
are approximate. Source: data/port_cargo_monthly.csv (NMPA monthly statements; March 2026 checked line by line against
NMPA's own Excel statement: identical).
"""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[3]
CARGO = ROOT / "data" / "port_cargo_monthly.csv"
MONTHS = {m: i for i, m in enumerate(["january", "february", "march", "april", "may", "june", "july", "august", "september",
                                      "october", "november", "december"], 1)}
MIN_TONNES = 300_000     # a cargo is shown if it moved at least this much in the latest 12 months
MIN_SHIPS = 10           # ... and at least this many ships (fewer ships make the average unreliable)
SOURCE = "NMPA monthly commodity-wise traffic statements (ships and tonnes per cargo line)"
MAIN_TONNES = 1_000_000  # only main cargos (1 million tonnes or more a year) go into the headline
# mixed categories: their average moves when what they contain changes, not only when ships change size
MIXED = {"OTHER CARGO", "OTH. LIQ. CARGOES", "OTH.LIQ.CARGOES", "PETROCHEMICALS"}


NAMES = {"TOTAL CRUDE": "crude", "TOTAL COAL": "coal", "TOTAL LPG": "LPG", "CONTAINER (JSW)": "container", "POL PRODUCTS": "POL products",
         "IRON ORE": "iron ore", "EDIBLE OIL": "edible oil", "FERTILIZER": "fertiliser", "TOTAL CEMENT": "cement", "OTHER CARGO": "other cargo",
         "OTH. LIQ. CARGOES": "other liquids", "PETROCHEMICALS": "petrochemicals", "F.R.M. (DRY)": "fertiliser raw material"}


def label(commodity: str, direction: str) -> str:
    """'IRON ORE', 'loaded' -> 'Iron ore exports'."""
    n = NAMES.get(commodity.upper(), commodity.title())
    n = n[0].upper() + n[1:]
    return f"{n} {'imports' if direction == 'unloaded' else 'exports'}"


@lru_cache(maxsize=1)
def _data() -> pd.DataFrame:
    m = pd.read_csv(CARGO)
    m = m[m.section.isin(["LOADED", "UNLOADED"])].copy()
    m["ym"] = m.year.astype(int).astype(str) + "-" + m.month.str.lower().map(MONTHS).astype(int).astype(str).str.zfill(2)
    m = m[(m.vessels_current > 0) & (m.traffic_tonnes_current > 0)]
    return m[["ym", "section", "commodity", "vessels_current", "traffic_tonnes_current"]].rename(
        columns={"vessels_current": "ships", "traffic_tonnes_current": "tonnes"})


def summary() -> dict[str, Any]:
    d = _data()
    latest = d.ym.max()
    end = pd.Period(latest, "M")
    last12 = {str(p) for p in pd.period_range(end - 11, end, freq="M")}
    prev12 = {str(p) for p in pd.period_range(end - 23, end - 12, freq="M")}
    win = lambda p: f"{pd.Period(min(p), 'M').strftime('%b %Y')} to {pd.Period(max(p), 'M').strftime('%b %Y')}"
    rows = []
    for (cg, sec), g in d.groupby(["commodity", "section"]):
        a, b = g[g.ym.isin(last12)], g[g.ym.isin(prev12)]
        if a.tonnes.sum() < MIN_TONNES or a.ships.sum() < MIN_SHIPS or b.ships.sum() < MIN_SHIPS:
            continue
        size_a, size_b = a.tonnes.sum() / a.ships.sum(), b.tonnes.sum() / b.ships.sum()
        monthly = g.sort_values("ym")
        rows.append({"commodity": cg, "direction": "unloaded" if sec == "UNLOADED" else "loaded", "mixed": cg.upper() in MIXED,
                     "label": label(cg, "unloaded" if sec == "UNLOADED" else "loaded"),
                     "tonnes_last12": float(a.tonnes.sum()), "ships_last12": int(a.ships.sum()), "ships_prev12": int(b.ships.sum()),
                     "size_last12_t": round(float(size_a)), "size_prev12_t": round(float(size_b)),
                     "change_pct": round(float((size_a - size_b) / size_b * 100), 1),
                     "months_last12": int(a.ym.nunique()), "months_prev12": int(b.ym.nunique()),
                     "monthly": [{"month": r.ym, "ships": int(r.ships), "tonnes": float(r.tonnes), "size_t": round(float(r.tonnes / r.ships))}
                                 for r in monthly.itertuples()]})
    rows.sort(key=lambda r: -r["tonnes_last12"])
    main = [r for r in rows if not r["mixed"] and r["tonnes_last12"] >= MAIN_TONNES]
    bigger = [r for r in main if r["change_pct"] >= 5]
    smaller = [r for r in main if r["change_pct"] <= -5]
    fmt = lambda r: f"{r['label'][0].lower() + r['label'][1:] if not r['label'].startswith(('LPG', 'POL')) else r['label']} {r['change_pct']:+.0f}%"
    headline = ("Among the main cargos, ships got bigger for " + ", ".join(fmt(r) for r in sorted(bigger, key=lambda r: -r["change_pct"])[:4])
                if bigger else "No main cargo's ships got bigger by 5% or more")
    headline += ("; smaller for " + ", ".join(fmt(r) for r in sorted(smaller, key=lambda r: r["change_pct"])[:3]) if smaller else "") + \
                f" ({win(last12)} against {win(prev12)})."
    have = set(d.ym)
    return {"available": bool(rows), "latest_month": latest, "window_last12": win(last12), "window_prev12": win(prev12),
            "cargos": rows, "headline": headline,
            "missing_months": sorted(str(p) for p in pd.period_range(d.ym.min(), latest, freq="M") if str(p) not in have),
            "notes": ("Average ship size = all tonnes / all ships in the period. A ship carrying two cargos is counted under each, so sizes "
                      "are approximate. Shown for cargos with at least 300,000 tonnes and 10 ships in the latest 12 months; the headline uses main "
                      "cargos only (1 million tonnes or more). Mixed categories (other cargo, other liquids, petrochemicals) are marked: their "
                      "average moves when what they contain changes, not only when ships change size. "
                      "Bigger ships mean fewer, longer calls: they need deeper berths and longer berth time, and lower the port's cost per tonne."),
            "source": SOURCE}
