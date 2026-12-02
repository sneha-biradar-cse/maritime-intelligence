"""Official customer view (Trade Intelligence > Customers): NMPA's own 2025-26 figures by named party.

Plain words: how much cargo each party named in NMPA's berth-wise statistics handled in 2025-26, how much of each cargo
depends on one party, and how this compares with the customers the platform reads from the daily vessel reports.

Two sources, two roles: NMPA's statement names the party the cargo is handled for or through (a terminal operator such as
MCTPL at Berth 16, or a plant with its own jetty such as UPCL at Berth 15), while the daily reports name the receiver or
shipper who owns the cargo. Where both name the same party (crude and POL products: MRPL), their shares are compared.

Source: NMPA 'Berth wise statistics (2025-26)', shared by NMPA (not public; data/nmpa_shared/, kept out of GitHub).
"""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Any

import pandas as pd

ROOT = Path(__file__).resolve().parents[3]
LINES = ROOT / "data" / "nmpa_shared" / "berthwise_2025_26_lines.csv"
YEAR = "2025-26"
FY_MONTHS = ("2025-04", "2026-03")
NOT_NAMED = "Not named in the statement"
SOURCE = "NMPA, Berth wise statistics (2025-26): shared by NMPA, not a public document"
# cargo groups in NMPA's statement -> cargo families the platform uses for the daily reports
TO_FAMILY = {"Crude oil": ["Crude oil"], "POL products": ["Petroleum products (fuels)", "Fuel oil"], "LPG": ["LPG"], "Coal and coke": ["Coal"],
             "Iron ore": ["Iron ore"], "Cement": ["Cement"], "Limestone": ["Limestone and minerals"]}
ROLES = {"MCTPL": "operates Berth 16 (mechanised bulk berth, DBFOT concession)",
         "UPCL": "operates the captive coal jetty at Berth 15",
         "KIOCL": "iron ore pellet maker and exporter",
         "MRPL": "the refinery: owner of the crude and of most POL products"}
ROLES_SOURCE = "Ministry of Ports, Update on Indian Ports Sector (31.03.2025), NMPA projects"
# cargos where the two sources name parties in different roles, so their lists are not expected to match
DIFFERENT_ROLES = {
    "Coal and coke": "NMPA's statement names the berth operators (MCTPL at Berth 16, UPCL at Berth 15); the daily reports name the owners of the coal.",
    "LPG": ("NMPA's statement names HPCL, Total Gaz and SCL; the daily reports name the importers, mostly a joint BPCL + HPCL + IOCL pool. "
            "Most likely different roles (handling party vs importer): worth confirming with NMPA."),
}


def available() -> bool:
    return LINES.exists()


@lru_cache(maxsize=1)
def _lines() -> pd.DataFrame:
    return pd.read_csv(LINES)


def _platform_owners(families: list[str]) -> tuple[pd.Series, str, float]:
    """Tonnes by cargo owner named in the daily reports, for complete months of the same financial year."""
    from backend.app.services import trade_customers as tc
    b = tc.build()
    v = b["voyages"]
    months = [m for m in b["complete"] if FY_MONTHS[0] <= m <= FY_MONTHS[1]]
    g = v[v.month.isin(months) & v.family.isin(families) & v.tonnes.notna()]
    label = f"{pd.Timestamp(months[0] + '-01'):%b %Y} to {pd.Timestamp(months[-1] + '-01'):%b %Y}" if months else "no complete month"
    return g.groupby("customer").tonnes.sum().sort_values(ascending=False), label, float(g.tonnes.sum())


def _reading(cg: str, off: dict, both: list[dict]) -> str:
    """Plain-language verdict, judged on the official main party only."""
    if cg in DIFFERENT_ROLES:
        return "Different roles. " + DIFFERENT_ROLES[cg]
    lead = next((x for x in both if x["party"] == off["lead_party"]), None)
    if lead is None:
        return "The daily reports do not name NMPA's main party for this cargo."
    if abs(lead["difference_pts"]) <= 5:
        return (f"Agree: both name {lead['party']} as the main party ({lead['official_share_pct']:.0f}% official, "
                f"{lead['daily_reports_share_pct']:.0f}% in the daily reports).")
    return (f"Differ: {lead['party']} is {lead['official_share_pct']:.0f}% in NMPA's statement (full year) but "
            f"{lead['daily_reports_share_pct']:.0f}% in the daily reports. Worth checking with NMPA how this cargo is attributed.")


def summary() -> dict[str, Any]:
    if not available():
        return {"available": False, "note": "NMPA's berth-wise statistics have not been imported (scripts/import_nmpa_berthwise.py)."}
    d = _lines()
    total = float(d.tonnes.sum())
    named = d[d.party != NOT_NAMED]
    parties = []
    for p, g in named.groupby("party"):
        by = g.groupby("cargo_group").tonnes.sum().sort_values(ascending=False)
        parties.append({"party": p, "tonnes": float(g.tonnes.sum()), "share_of_port_pct": round(float(g.tonnes.sum()) / total * 100, 1),
                        "cargo": [{"cargo_group": k, "tonnes": float(v)} for k, v in by.items()],
                        "berths": sorted(g.berth.unique().tolist()), "role": ROLES.get(p, "")})
    parties.sort(key=lambda x: -x["tonnes"])
    cargos = []
    for cg, g in d.groupby("cargo_group"):
        ctot = float(g.tonnes.sum())
        by = g.groupby("party").tonnes.sum().sort_values(ascending=False)
        named_by = by.drop(NOT_NAMED, errors="ignore")
        lead = (named_by.index[0], float(named_by.iloc[0])) if len(named_by) else (None, 0.0)
        cargos.append({"cargo_group": cg, "tonnes": ctot, "parties": [{"party": k, "tonnes": float(v), "share_pct": round(float(v) / ctot * 100, 1)}
                                                                       for k, v in by.items()],
                       "lead_party": lead[0], "lead_share_pct": round(lead[1] / ctot * 100, 1) if ctot else 0.0,
                       "not_named_pct": round(float(by.get(NOT_NAMED, 0.0)) / ctot * 100, 1) if ctot else 0.0})
    cargos.sort(key=lambda x: -x["tonnes"])
    compare = []
    try:
        for cg, fams in TO_FAMILY.items():
            off = next((c for c in cargos if c["cargo_group"] == cg), None)
            if not off:
                continue
            plat, period, ptot = _platform_owners(fams)
            if ptot <= 0:
                continue
            off_parties = {x["party"]: x["share_pct"] for x in off["parties"] if x["party"] != NOT_NAMED}
            plat_share = {k: round(float(v) / ptot * 100, 1) for k, v in plat.items()}
            both = [{"party": p, "official_share_pct": s, "daily_reports_share_pct": plat_share[p],
                     "difference_pts": round(plat_share[p] - s, 1)} for p, s in off_parties.items() if p in plat_share]
            compare.append({"cargo_group": cg, "official_named": [f"{k} {v:.0f}%" for k, v in off_parties.items()] or ["none named"],
                            "official_not_named_pct": off["not_named_pct"],
                            "daily_reports_top": [f"{k} {v:.0f}%" for k, v in list(plat_share.items())[:4]], "daily_reports_period": period,
                            "same_party": both,
                            "reading": _reading(cg, off, both)})
    except Exception as e:  # the comparison needs the daily reports; the official view stands on its own
        compare = [{"cargo_group": "-", "reading": f"Comparison not available ({type(e).__name__})"}]
    top = [c for c in cargos if c["lead_party"] and c["tonnes"] >= 300_000 and c["lead_share_pct"] >= 50]
    return {"available": True, "year": YEAR, "source": SOURCE, "total_tonnes": total,
            "named_share_pct": round(float(named.tonnes.sum()) / total * 100, 1),
            "parties": parties, "cargos": cargos, "compare": compare, "roles_source": ROLES_SOURCE,
            "headline": (f"In {YEAR}, {len(top)} main cargos were handled mostly (half or more) for one named party: "
                         + "; ".join(f"{c['cargo_group'].replace('POL', 'POL').lower().replace('pol ', 'POL ').replace('lpg', 'LPG')} {c['lead_share_pct']:.0f}% {c['lead_party']}" for c in top) + "."),
            "note": ("NMPA's statement names the party each cargo is handled for or through; the daily vessel reports name the receiver "
                     "or shipper. For coal, LPG and iron ore these are different roles (e.g. MCTPL runs Berth 16 for coal owned by APL, JSW and "
                     "others), so the two lists are not expected to match; for crude and POL products both name MRPL and can be compared.")}
