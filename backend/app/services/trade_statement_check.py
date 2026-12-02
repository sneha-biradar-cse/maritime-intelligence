"""Check the platform's monthly cargo and container figures against NMPA's own Excel statements (Trade Intelligence > Data & checks).

Plain words: the platform reads NMPA's monthly statements from the public PDFs. When NMPA shares the same statement as an Excel
file, every line can be compared, to prove the numbers on screen are the official ones (or show exactly where they differ).

Statements looked for: data/nmpa_shared/originals/Commodity wise*Container Statement - <Month> <Year>.xlsx (shared by NMPA).
Compared: cargo lines (ships and tonnes this month, tonnes in the same month last year, ships in the previous year to date) and
container lines (TEU and tonnes this month and year to date).
"""
from __future__ import annotations

import re
from pathlib import Path
from typing import Any

import pandas as pd

ROOT = Path(__file__).resolve().parents[3]
ORIG = ROOT / "data" / "nmpa_shared" / "originals"
CARGO = ROOT / "data" / "port_cargo_monthly.csv"
CONT = ROOT / "data" / "nmpa_container_commodities.csv"
MONTHS = {m: i for i, m in enumerate(["january", "february", "march", "april", "may", "june", "july", "august", "september",
                                      "october", "november", "december"], 1)}
COLUMN_MEANING = {
    "vessels_prev_year": "ships in the previous financial year to date (not the same month last year)",
    "pct_variation_yoy": "change in the financial year to date (not this month against the same month last year); "
                         "Trade Intelligence recalculates month-on-month and year-on-year changes from tonnes instead",
}


def _key(s: Any) -> str:
    return re.sub(r"[^A-Z]", "", str(s).upper().replace("TOTAL", "").replace("PRODUCTS", "PRODUCT"))


def statements() -> list[tuple[str, Path]]:
    """(YYYY-MM, path) for every NMPA Excel statement held."""
    out = []
    for p in sorted(ORIG.glob("Commodity wise*Statement*.xlsx")):
        m = re.search(r"-\s*([A-Za-z]+)\s+(\d{4})", p.stem)
        if m and m.group(1).lower() in MONTHS:
            out.append((f"{m.group(2)}-{MONTHS[m.group(1).lower()]:02d}", p))
    return out


def _excel_cargo(path: Path) -> pd.DataFrame:
    x = pd.read_excel(path, sheet_name="COMMODITY WISE", header=None)
    sec, rows = None, []
    for _, r in x.iloc[9:].iterrows():
        name = str(r[1]).strip() if pd.notna(r[1]) else ""
        if str(r[0]).strip() in ("A", "B", "C") and name:
            sec = name.upper()
            continue
        if name and pd.notna(r[3]) and re.match(r"^\d+$", str(r[0]).strip()):     # numbered (top-level) cargo lines
            rows.append({"section": sec, "name": name, "ships": r[2], "tonnes": r[3], "tonnes_same_month_last_year": r[4],
                         "ships_prev_year_to_date": r[7], "pct_year_to_date": r[9]})
    return pd.DataFrame(rows)


def _excel_containers(path: Path) -> pd.DataFrame:
    x = pd.read_excel(path, sheet_name="CONTAINER", header=None)
    sec, rows = None, []
    for _, r in x.iloc[5:].iterrows():
        n = str(r[1]).strip() if pd.notna(r[1]) else ""
        if str(r[0]).strip().rstrip(".") in ("A", "B") and n:
            sec = "import" if "UN" in n.upper() else "export"
            continue
        if n and pd.notna(r[2]) and re.match(r"^\d+$", str(r[0]).strip()):
            rows.append({"direction": sec, "commodity": n, "teu": r[2], "tonnes": r[3], "teu_ytd": r[6], "tonnes_ytd": r[7]})
    return pd.DataFrame(rows)


def _same(a, b, tol: float) -> pd.Series:
    return (pd.to_numeric(a, errors="coerce") - pd.to_numeric(b, errors="coerce")).abs().le(tol)


def check(month: str, path: Path) -> dict[str, Any]:
    y, m = int(month[:4]), int(month[5:])
    month_name = [k for k, v in MONTHS.items() if v == m][0].title()
    # cargo lines
    e = _excel_cargo(path)
    p = pd.read_csv(CARGO)
    p = p[(p.month.astype(str).str.lower() == month_name.lower()) & (p.year == y)].copy()
    e["k"], p["k"] = e.name.map(_key), p.commodity.map(_key)
    j = p.merge(e, on=["section", "k"], how="outer", indicator=True)
    both = j[j._merge == "both"]
    fields = {"Ships this month": ("vessels_current", "ships", 0.5),
              "Tonnes this month": ("traffic_tonnes_current", "tonnes", 1.0),
              "Tonnes, same month last year": ("traffic_tonnes_prev_year", "tonnes_same_month_last_year", 1.0),
              "Ships, previous year to date": ("vessels_prev_year", "ships_prev_year_to_date", 0.5)}
    cargo_fields = {lbl: int(_same(both[a], both[b], tol).sum()) for lbl, (a, b, tol) in fields.items()}
    bad = both[~_same(both.traffic_tonnes_current, both.tonnes, 1.0) | ~_same(both.vessels_current, both.ships, 0.5)]
    cargo = {"lines": int(len(both)), "only_platform": j[j._merge == "left_only"].commodity.dropna().tolist(),
             "only_statement": j[j._merge == "right_only"].name.dropna().tolist(), "fields_identical": cargo_fields,
             "differences": [{"line": r.commodity, "section": r.section, "platform_tonnes": r.traffic_tonnes_current, "statement_tonnes": r.tonnes,
                              "platform_ships": r.vessels_current, "statement_ships": r.ships} for r in bad.itertuples()],
             "tonnes_platform": float(both.traffic_tonnes_current.sum()), "tonnes_statement": float(pd.to_numeric(both.tonnes).sum())}
    # container lines
    ec = _excel_containers(path)
    pc = pd.read_csv(CONT)
    pc = pc[pc.month == month].copy()
    ec["k"], pc["k"] = ec.commodity.map(_key), pc.commodity.map(_key)
    jc = pc.merge(ec, on=["direction", "k"], how="outer", indicator=True, suffixes=("_p", "_e"))
    bc = jc[jc._merge == "both"]
    cfields = {"TEU this month": ("teu_month", "teu"), "Tonnes this month": ("t_month", "tonnes"),
               "TEU, year to date": ("teu_ytd_p", "teu_ytd_e"), "Tonnes, year to date": ("t_ytd", "tonnes_ytd")}
    cont_fields = {lbl: int(_same(bc[a], bc[b], 1.0).sum()) for lbl, (a, b) in cfields.items()}
    only_stmt = jc[jc._merge == "right_only"].commodity_e.dropna().tolist()
    containers = {"lines": int(len(bc)), "only_platform": jc[jc._merge == "left_only"].commodity_p.dropna().tolist(),
                  "only_statement": sorted(set(only_stmt)), "fields_identical": cont_fields,
                  "only_statement_note": ("Empty containers are not cargo, so the platform leaves them out."
                                          if only_stmt and all("EMPTY" in s.upper() for s in only_stmt) else "")}
    all_ok = (all(v == cargo["lines"] for k, v in cargo_fields.items()) and not cargo["only_platform"] and not cargo["only_statement"]
              and all(v == containers["lines"] for v in cont_fields.values()) and not containers["only_platform"])
    return {"month": month, "statement": path.name, "cargo": cargo, "containers": containers, "all_identical": bool(all_ok),
            "verdict": (f"{month_name} {y}: all {cargo['lines']} cargo lines and all {containers['lines']} container lines in the platform "
                        "are identical to NMPA's own statement." if all_ok else
                        f"{month_name} {y}: some lines differ from NMPA's own statement; see the list below.")}


def summary() -> dict[str, Any]:
    st = statements()
    if not st:
        return {"available": False, "note": "No NMPA Excel statement held (data/nmpa_shared/originals/)."}
    return {"available": True, "checks": [check(m, p) for m, p in st], "column_meaning": COLUMN_MEANING,
            "source": "NMPA monthly commodity-wise and container statements (Excel, shared by NMPA) against the platform's data "
                      "read from NMPA's published PDF statements"}
