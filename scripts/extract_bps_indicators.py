"""Extract Ministry 'Basic Port Statistics 2024-25' Tables 2.1.20-2.1.23 (commodity-wise waiting, turnaround,
idle time at berth, output per ship berth-day) for all 12 major ports, 2023-24 and 2024-25.
Output: data/ministry_bps_2024_25/major_ports_indicators_by_commodity_2023_2025.csv"""
import re, subprocess, pandas as pd
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
PDF = ROOT / "nmpa_public_data" / "BPS_2024-25_compressed.pdf"
OUT = ROOT / "data" / "ministry_bps_2024_25" / "major_ports_indicators_by_commodity_2023_2025.csv"
PORTS = ["Kolkata Dock System", "Haldia Dock Complex", "Paradip", "Visakhapatnam", "Kamarajar", "Chennai",
         "V.O. Chidambaranar", "Cochin", "New Mangalore", "Mormugao", "JNPA", "Mumbai", "Deendayal"]
TABLES = {136: ("prebirthing_wait_h", "2.1.20"), 137: ("turnaround_h", "2.1.21"),
          138: ("idle_at_berth_h", "2.1.22"), 139: ("output_per_berth_day_t", "2.1.23")}
NAMES = {"POL (Crude)": "POL crude", "POL(Crude)": "POL crude", "POL(Product)": "POL products", "LPG": "LPG",
         "Iron Ore": "Iron ore", "Coking Coal": "Coking coal", "Thermal Coal": "Thermal coal",
         "Fertilisers & FRM": "Fertilisers & FRM", "Other Dry Bulk": "Other dry bulk", "Other Lqd. Bulk": "Other liquid bulk",
         "Other Liquid Bulk": "Other liquid bulk", "General Cargo": "General cargo", "Containers": "Containers"}
LIMITS = {"prebirthing_wait_h": 2000, "turnaround_h": 2000, "idle_at_berth_h": 500, "output_per_berth_day_t": 500000}
TOK = r"(?:-?\d[\d,]*\.?\d*|-|…|\.\.\.)"

def extract():
    rows = []
    for page, (metric, tno) in TABLES.items():
        text = subprocess.run(["pdftotext", "-layout", "-f", str(page), "-l", str(page), str(PDF), "-"],
                              capture_output=True, text=True).stdout
        label, seen = None, set()
        for line in text.splitlines():
            s = re.sub(r"\s+", " ", line.strip())
            m = re.match(r"^(.*?)\s*(20\d\d-\d\d)\s+((?:" + TOK + r"\s*){13})$", s)
            if not m:
                continue
            lab, year = m.group(1).strip(), m.group(2)
            if lab.startswith("Fertilisers"):
                lab = "Fertilisers & FRM"
            if lab:
                label = lab
            elif label and (label, year) in seen:   # an unlabelled pair after Containers is the all-cargo total
                label = "All cargo"
            seen.add((label, year))
            for port, v in zip(PORTS, m.group(3).split()):
                x = None if v in ("-", "…", "...") else float(v.replace(",", ""))
                note = ""
                if x is not None and x > LIMITS[metric]:
                    note, x = f"publication value {v} looks like a typo; treated as missing", None
                rows.append(dict(source_table=tno, metric=metric, commodity=NAMES.get(label, label), year=year,
                                 port=port, value=x, note=note))
    d = pd.DataFrame(rows)
    gap = pd.DataFrame([dict(source_table="2.1.22", metric="idle_at_berth_h", commodity="Thermal coal", year=y, port=p, value=None,
                             note="row damaged in the publication (a cell reads '135/634*24' and only 12 of 13 values are printed); not used")
                        for y in ("2024-25", "2023-24") for p in PORTS])
    d = pd.concat([d, gap], ignore_index=True)
    d.to_csv(OUT, index=False)
    return d

if __name__ == "__main__":
    d = extract()
    print(len(d), "rows ->", OUT.relative_to(ROOT))
    print(d.groupby("metric").commodity.unique().apply(sorted).to_dict())
    nm = d[(d.port == "New Mangalore") & (d.year == "2024-25")].pivot_table(index="commodity", columns="metric", values="value", aggfunc="first")
    print(nm.round(1).to_string())
    print("flagged:", d[d.note.str.contains("typo")][["metric", "commodity", "year", "port", "note"]].values.tolist())
