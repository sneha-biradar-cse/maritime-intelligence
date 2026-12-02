"""Extract the Ministry's 'Basic Port Statistics of India' country tables: overseas cargo of principal commodities
UNLOADED by country (Table 2.1.6 in 2024-25) and LOADED by country (Table 2.1.7), with New Mangalore's tonnes and all
major ports' tonnes, for any year's edition.

Works across editions: the tables are found by their title (table numbers and page numbers change between years) and
New Mangalore's column by its header (NMPA since 2021, NMPT before). The tables are wide and sparse, so every number is
assigned to the column header nearest horizontally and to the country name nearest vertically.

Usage:
  python scripts/extract_bps_countries.py                                  # the 2024-25 edition in nmpa_public_data/
  python scripts/extract_bps_countries.py --pdf path/to/BPS.pdf --year 2023-24
Output: data/ministry_bps_2024_25/major_ports_overseas_cargo_by_country_<year>.csv ('000 tonnes)
"""
from __future__ import annotations

import argparse
import collections
import re
from pathlib import Path

import pandas as pd
import pdfplumber

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_PDF = ROOT / "nmpa_public_data" / "BPS_2024-25_compressed.pdf"
OUT_DIR = ROOT / "data" / "ministry_bps_2024_25"
NUM = re.compile(r"^-?\d[\d,]*\.?\d*$")
NMPA_HEADERS = {"NMPA", "NMPT", "NMP", "N.M.P.T"}
TITLE = re.compile(r"Principal\s+Commodities\s+(un)?loaded\s+by\s+Country", re.I)
GROUP_NAMES = {"OTRHER COAL": "Other coal", "OTHER COAL": "Other coal", "POL-CRUDE": "POL crude", "POL-PRODUCT": "POL products",
               "FRM-DRY": "FRM dry", "FRM-LIQUID": "FRM liquid", "LPG": "LPG", "FERTILIZER": "Fertiliser", "FOOD GRAIN": "Food grain",
               "IRON & STEEL": "Iron & steel", "EDIBLE OIL": "Edible oil", "COAL (COKING)": "Coking coal",
               "COAL (THERMAL)": "Thermal coal", "IRON ORE / PELLETS": "Iron ore / pellets", "OTHER ORES": "Other ores",
               "OTHER COMMODITIES (incl. containers)": "Other cargo (incl. containers)"}
SKIP_HEADER = {"COUNTRY", "OF", "ORIGIN/COMMODITIES", "ORIGIN/", "COMMODITIES", "PORTS"}


def find_table_pages(pdf) -> dict[str, list[int]]:
    """Page numbers (1-based) of the 'unloaded by country' and 'loaded by country' tables, found by their title."""
    pages: dict[str, list[int]] = {"import (unloaded)": [], "export (loaded)": []}
    for i, page in enumerate(pdf.pages, 1):
        text = page.extract_text() or ""
        m = TITLE.search(text)
        # a table page has the title and a port header row; the contents page only has the title
        if m and any(h in text for h in NMPA_HEADERS):
            pages["import (unloaded)" if m.group(1) else "export (loaded)"].append(i)
    return pages


def _header(words):
    """Column headers: the words on the same line as New Mangalore's header, plus 'ALL' (all ports)."""
    nm = [w for w in words if w["text"].upper().rstrip(".") in NMPA_HEADERS]
    if not nm:
        return None, None
    nm = nm[0]
    line = [w for w in words if abs(w["top"] - nm["top"]) < 4 and not NUM.match(w["text"]) and w["text"].upper() not in SKIP_HEADER]
    hdr = {("NMPA" if w is nm else w["text"]): (w["x0"] + w["x1"]) / 2 for w in line}
    allw = [w for w in words if w["text"].upper() == "ALL" and abs(w["top"] - nm["top"]) < 12]
    if allw:
        hdr.pop("ALL", None)
        hdr["ALL"] = (allw[0]["x0"] + allw[0]["x1"]) / 2 + 12
    return hdr, max(w["bottom"] for w in line)


def _page_rows(page, group):
    words = page.extract_words(x_tolerance=1.5, y_tolerance=2)
    hdr, hy = _header(words)
    if not hdr or "ALL" not in hdr:
        return [], group
    first_col = min(hdr.values()) - 25
    body = [w for w in words if w["top"] > hy + 2]
    labels = collections.defaultdict(list)
    for w in body:
        if w["x1"] < first_col and not NUM.match(w["text"]):
            labels[round(w["top"])].append(w)
    merged = []
    for y, ws in sorted(labels.items()):
        t = " ".join(x["text"] for x in sorted(ws, key=lambda q: q["x0"]))
        if merged and abs(merged[-1][0] - y) <= 2:
            merged[-1] = (merged[-1][0], merged[-1][1] + " " + t)
        else:
            merged.append((y, t))
    cells = collections.defaultdict(dict)
    for w in body:
        if NUM.match(w["text"]) and w["x0"] >= first_col - 5 and merged:
            y = (w["top"] + w["bottom"]) / 2
            li = min(range(len(merged)), key=lambda i: abs(merged[i][0] + 4 - y))
            col = min(hdr, key=lambda c: abs(hdr[c] - (w["x0"] + w["x1"]) / 2))
            cells[li][col] = float(w["text"].replace(",", ""))
    rows = []
    for i, (y, t) in enumerate(merged):
        if i not in cells:
            low = t.lower()
            if "commodit" in low and "include" not in low:
                group = "OTHER COMMODITIES (incl. containers)"
            elif t.isupper() or re.match(r"^[A-Z][A-Z &/()\-]+$", t):
                group = t
            continue
        rows.append({"group": group, "country": t, "nmpa": cells[i].get("NMPA"), "all_ports": cells[i].get("ALL")})
    return rows, group


def output_name(year: str) -> str:
    return f"major_ports_overseas_cargo_by_country_{year.replace('-', '_')}.csv"


def extract(pdf_path: Path = DEFAULT_PDF, year: str = "2024-25", out_dir: Path = OUT_DIR) -> pd.DataFrame:
    out = []
    with pdfplumber.open(pdf_path) as pdf:
        pages = find_table_pages(pdf)
        for direction, plist in pages.items():
            group = None
            for p in plist:
                rows, group = _page_rows(pdf.pages[p - 1], group)
                for r in rows:
                    out.append({"direction": direction, "cargo_group": GROUP_NAMES.get(r["group"], str(r["group"]).title()),
                                "country": re.sub(r"\s+", " ", r["country"]).strip(), "nmpa_000_tonnes": r["nmpa"] or 0.0,
                                "all_major_ports_000_tonnes": r["all_ports"] or 0.0, "source": f"Basic Port Statistics {year}, page {p}"})
    d = pd.DataFrame(out)
    if d.empty:
        raise ValueError(f"No country tables found in {pdf_path}")
    d["country"] = d.country.str.replace("Other Contries", "Other countries").str.replace("Other Countries", "Other countries")
    d["is_total"] = d.country.str.lower().str.startswith("total")
    out_dir.mkdir(parents=True, exist_ok=True)
    d.to_csv(out_dir / output_name(year), index=False)
    d.attrs.update(pages=pages, file=out_dir / output_name(year))
    return d


def check(d: pd.DataFrame) -> list[tuple]:
    """Cargo groups whose NMPA country figures do not add up to the printed total (within 3 thousand tonnes)."""
    c, t = d[~d.is_total], d[d.is_total]
    bad = []
    for (dirn, g), gg in c.groupby(["direction", "cargo_group"]):
        tot = t[(t.direction == dirn) & (t.cargo_group == g)]
        if len(tot) and abs(gg.nmpa_000_tonnes.sum() - tot.nmpa_000_tonnes.iloc[-1]) > 3:
            bad.append((dirn, g, round(gg.nmpa_000_tonnes.sum(), 1), tot.nmpa_000_tonnes.iloc[-1]))
    return bad


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--pdf", type=Path, default=DEFAULT_PDF)
    ap.add_argument("--year", default="2024-25")
    a = ap.parse_args()
    d = extract(a.pdf, a.year)
    c = d[~d.is_total]
    print(f"{a.year}: {len(d)} rows -> {Path(d.attrs['file']).relative_to(ROOT)} (pages {d.attrs['pages']})")
    for direction, g in c.groupby("direction"):
        print(f"  {direction}: NMPA {g.nmpa_000_tonnes.sum():,.0f} kt, all major ports {g.all_major_ports_000_tonnes.sum():,.0f} kt")
    print("  groups not matching their printed total:", check(d) or "none")
