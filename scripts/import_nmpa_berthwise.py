"""Import NMPA's 'Berth wise statistics' workbook (shared by NMPA; NOT a public file).

The workbook mixes totals and their parts (e.g. TOTAL LPG = LPG (HPCL) + LPG (TOTAL GAZ) + LPG (SCL)). This script keeps
only the detail lines, checks that every total equals its parts and that the detail lines add up to the grand total,
and refuses to write anything if a check fails.

Output (NMPA-shared data: kept out of GitHub by .gitignore; do not publish or use in pitch material without NMPA's OK):
  data/nmpa_shared/berthwise_<year>_lines.csv   one row per commodity line and berth: tonnes, cargo group, named party
  data/nmpa_shared/berthwise_<year>_berths.csv  one row per berth: rated capacity, utilisation, occupancy, output, vessels

Usage:
  python scripts/import_nmpa_berthwise.py "Berth wise statistics (2025-26).xlsx" --year 2025-26
"""
from __future__ import annotations

import argparse
import re
import shutil
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data" / "nmpa_shared"

# totals in the workbook and the detail lines that make them up (each checked against the printed total)
PARENTS = {
    "TOTAL LPG": ["LPG (HPCL)", "LPG (TOTAL GAZ)", "LPG (SCL)"],
    "TOTAL POL": ["P.O.L.", "P.O.L.-MRPL (UL)", "P.O.L.-MRPL (L)", "P.O.L.-IOCL (L)"],
    "CHEMICALS": ["PHOSPHORIC ACID", "LIQ. AMMONIA", "BUTYLEN ACRYLATE", "METHANOL", "STY. MONOMER", "CRUDE GLYCERIN",
                  "Refined Palm Oil Mill Effluent", "FOOD WASTE OIL", "BITUMEN", "SULPHURIC ACID", "FATTY ACID METHYL ESTER",
                  "LIQUID COAL TAR PITCH"],
    "PETROCHEMICALS": ["BENZENE", "PARAXYLENE (UL)"],
    "TOTAL CEMENT": ["CEMENT (AMBUJA)", "CEMENT (ULTRATECH)"],
    "TOTAL COAL (a+b+c)": ["(a) LAM COKE (LOADED)", "(b)TOTAL COAL(MCTPL)", "(c)STEAM COAL (UPCL)"],
    "(b)TOTAL COAL(MCTPL)": ["COAL (MCTPL)", "MET COKE (MCTPL)", "COKING COAL (MCTPL)", "STEAM COAL (MCTPL)", "LAM COKE (MCTPL)",
                             "ANTHRACITE COAL (MCTPL)"],
    "(c)STEAM COAL (UPCL)": ["STEAM COAL (UPCL)", "COAL (UPCL)"],
    "TOTAL IRON ORE": ["IOP (KIOCL)", "IRON ORE FINES (KIOCL)", "IRON ORE FINES (L)", "IRON ORE LUMPS (L)"],
    "OTHER CARGO": ["CONTAINER", "LIMESTONE", "LIMESTONE (JSW)", "MACHINERY/PROJECT CARGO", "STEEL COILS", "RAW CASHEW NUTS", "COAL TAR PITCH"],
    "SHORE HANDLING:": ["BUNKERING", "PIPELINE", "SLOP", "RICE-RLY", "PET COKE - RLY", "CEMENT - RLY", "FERTILIZER - RLY", "WHEAT - RLY",
                        "PALM OIL - RLY", "CONTAINER - RLY"],
}
CHEMICAL_LINES = set(PARENTS["CHEMICALS"]) | set(PARENTS["PETROCHEMICALS"])
PARTIES = ["MRPL", "HPCL", "TOTAL GAZ", "SCL", "IOCL", "KIOCL", "MCTPL", "UPCL", "JSW", "AMBUJA", "ULTRATECH"]
NOT_NAMED = "Not named in the statement"


def cargo_group(line: str) -> str:
    u = line.upper()
    if u.startswith("CRUDE ("):
        return "Crude oil"
    if u.startswith("LPG"):
        return "LPG"
    if u.startswith("P.O.L"):
        return "POL products"
    if line in CHEMICAL_LINES:
        return "Liquid chemicals"
    if u.startswith("EDIBLE"):
        return "Edible oil"
    if u.startswith("FERTILIZER") and "RLY" not in u:
        return "Fertiliser"
    if u.startswith("FRM"):
        return "Fertiliser raw material (dry)"
    if u.startswith("CEMENT (") :
        return "Cement"
    if "COAL" in u and "TAR" not in u or "COKE" in u and "RLY" not in u:
        return "Coal and coke"
    if u.startswith(("IOP", "IRON ORE")):
        return "Iron ore"
    if u == "CONTAINER":
        return "Containers"
    if u.startswith("LIMESTONE"):
        return "Limestone"
    if line in PARENTS["SHORE HANDLING:"]:
        return "Rail and pipeline"
    return "Other cargo"


def party(line: str) -> str:
    u = line.upper()
    for p in PARTIES:
        if re.search(rf"\b{re.escape(p)}\b", u):
            return p
    return NOT_NAMED


def read(path: Path) -> tuple[pd.DataFrame, pd.DataFrame, list[str]]:
    d = pd.read_excel(path, header=None)
    hdr = [str(x).strip() for x in d.iloc[1].tolist()]
    berth_cols = {i: h for i, h in enumerate(hdr) if i > 0 and h not in ("TOTAL", "nan")}
    total_col = hdr.index("TOTAL")
    # berth statistics (rows 2-6)
    stats = {}
    for r in range(2, 7):
        key = str(d.iloc[r, 0]).strip().lower()
        stats[key] = {berth_cols[i]: d.iloc[r, i] for i in berth_cols}
    berths = pd.DataFrame({"berth": list(berth_cols.values())})
    pick = lambda frag: next((v for k, v in stats.items() if frag in k), {})
    for col, frag in (("rated_capacity_mtpa", "rated capacity"), ("utilisation_pct", "utilisation"), ("occupancy_pct", "occupancy"),
                      ("avg_output_t", "avg. output"), ("vessels", "no. of vessels")):
        vals = pick(frag)
        berths[col] = [pd.to_numeric(vals.get(b), errors="coerce") for b in berths.berth]
    # commodity lines
    rows = d.iloc[8:].dropna(how="all")
    lines = {str(r[0]).strip(): r for _, r in rows.iterrows() if str(r[0]).strip() and not str(r[0]).startswith("Note")}
    total = lambda name: float(pd.to_numeric(lines[name][total_col], errors="coerce") or 0)
    problems = []
    for p, kids in PARENTS.items():
        s = sum(total(k) for k in kids)
        if abs(s - total(p)) > 2:
            problems.append(f"{p}: printed {total(p):,.0f}, parts {s:,.0f}")
    leaves = [n for n in lines if n not in PARENTS and n != "GRAND TOTAL"]
    if abs(sum(total(n) for n in leaves) - total("GRAND TOTAL")) > 2:
        problems.append(f"detail lines {sum(total(n) for n in leaves):,.0f} vs grand total {total('GRAND TOTAL'):,.0f}")
    out = []
    for n in leaves:
        for i, b in berth_cols.items():
            t = pd.to_numeric(lines[n][i], errors="coerce")
            if pd.notna(t) and t != 0:
                out.append({"line": n, "cargo_group": cargo_group(n), "party": party(n), "berth": b, "tonnes": float(t)})
    return pd.DataFrame(out), berths, problems


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("xlsx", type=Path)
    ap.add_argument("--year", default="2025-26")
    a = ap.parse_args()
    lines, berths, problems = read(a.xlsx)
    if problems:
        raise SystemExit("Not imported: totals do not match their parts:\n  " + "\n  ".join(problems))
    OUT.mkdir(parents=True, exist_ok=True)
    tag = a.year.replace("-", "_")
    lines.to_csv(OUT / f"berthwise_{tag}_lines.csv", index=False)
    berths.to_csv(OUT / f"berthwise_{tag}_berths.csv", index=False)
    (OUT / "originals").mkdir(exist_ok=True)
    shutil.copy2(a.xlsx, OUT / "originals" / a.xlsx.name)
    print(f"{a.year}: {len(lines)} line-berth rows, {lines.tonnes.sum():,.0f} t (equals the grand total); {len(berths)} berths -> {OUT.relative_to(ROOT)}")
    print("Named parties:", lines.groupby("party").tonnes.sum().sort_values(ascending=False).round(0).to_dict())


if __name__ == "__main__":
    main()
