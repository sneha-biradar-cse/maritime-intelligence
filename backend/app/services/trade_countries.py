"""Where New Mangalore's overseas cargo comes from and goes to (Trade Intelligence).

Plain words: for each cargo, which countries it comes from (or goes to), how much NMPA depends on one country, and which
other countries already supply India's major ports with the same cargo (possible backup sources, or customers to win).

Source: Ministry of Ports, Shipping and Waterways, Basic Port Statistics of India 2024-25, Tables 2.1.6 and 2.1.7
(scripts/extract_bps_countries.py). Annual figures for one year, major ports only, in thousand tonnes.
"""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Any

import pandas as pd

ROOT = Path(__file__).resolve().parents[3]
FILE = ROOT / "data" / "ministry_bps_2024_25" / "major_ports_overseas_cargo_by_country_2024_25.csv"
SOURCE = ("Ministry of Ports, Shipping and Waterways, Basic Port Statistics of India 2024-25, Tables 2.1.6 (unloaded) and "
          "2.1.7 (loaded), overseas cargo by country, major ports")
OTHER = "Other countries"          # an aggregate row in the publication, not a country
# the publication spells many countries several ways; each spelling is mapped to one name so tonnes are not split
NAMES = {"Austalia": "Australia", "Bagladesh": "Bangladesh", "Baharain": "Bahrain", "Behrain": "Bahrain", "Brunoi": "Brunei",
         "CIS (Ex. Russia)": "CIS (ex-Russia)", "CIS(Ex. Russia)": "CIS (ex-Russia)", "CIS (Ex Russia)": "CIS (ex-Russia)",
         "Camaroon": "Cameroon", "Cango": "Congo", "Chili": "Chile", "Equador": "Ecuador", "Ethopia": "Ethiopia", "Goban": "Gabon",
         "Guines": "Guinea", "Ivory Cost": "Ivory Coast", "Lebanan": "Lebanon", "Malayasia": "Malaysia", "Maxico": "Mexico",
         "Maxoco": "Mexico", "Mayanmar": "Myanmar", "Medagascar": "Madagascar", "Moracco": "Morocco", "Mouritius": "Mauritius",
         "Mozabique": "Mozambique", "Mozambiuique": "Mozambique", "Nageria": "Nigeria", "Netherland": "Netherlands",
         "New Zeland": "New Zealand", "Philipines": "Philippines", "Phillipines": "Philippines", "SOMALIA": "Somalia",
         "Soud Arebia": "Saudi Arabia", "Soudi Arabia": "Saudi Arabia", "Soudi Arebia": "Saudi Arabia", "Soudi arebia": "Saudi Arabia",
         "South korea": "South Korea", "Srilanka": "Sri Lanka", "Swedon": "Sweden", "U.A.E.": "UAE", "U.K": "United Kingdom",
         "UK": "United Kingdom", "Ukaraine": "Ukraine", "Ukrain": "Ukraine", "Venezuvela": "Venezuela", "Yeman": "Yemen",
         "germany": "Germany", "portugal": "Portugal", "Others": OTHER, "Others commodities- Include": OTHER}
# values printed in the publication that are implausible: kept as published, flagged, never offered as a backup source
DOUBTFUL = {("import (unloaded)", "POL crude", "Pakistan"):
            "8,031 thousand tonnes of crude from Pakistan to one major port, as printed on page 106: India does not import crude "
            "from Pakistan, so this is most likely another country's row mislabelled in the publication."}
MIN_BACKUP_KT = 100.0              # a country counts as a source of a cargo if it supplies at least 100,000 t to major ports


@lru_cache(maxsize=1)
def _data() -> pd.DataFrame:
    d = pd.read_csv(FILE)
    d = d[~d.is_total].copy()
    d["country"] = d.country.replace(NAMES)
    d = (d.groupby(["direction", "cargo_group", "country"], as_index=False)
         .agg(nmpa_000_tonnes=("nmpa_000_tonnes", "sum"), all_major_ports_000_tonnes=("all_major_ports_000_tonnes", "sum")))
    d["doubtful"] = [DOUBTFUL.get((a, b, c), "") for a, b, c in zip(d.direction, d.cargo_group, d.country)]
    return d


def _level(share: float) -> str:
    return "high" if share >= 50 else ("medium" if share >= 30 else "low")


def summary() -> dict[str, Any]:
    d = _data()
    out: dict[str, Any] = {"year": "2024-25", "unit": "thousand tonnes", "source": SOURCE, "directions": {}}
    for direction, g in d.groupby("direction"):
        nm = g[g.nmpa_000_tonnes > 0]
        total = float(nm.nmpa_000_tonnes.sum())
        by_country = (nm.groupby("country").nmpa_000_tonnes.sum().sort_values(ascending=False))
        top = by_country.drop(OTHER, errors="ignore").head(12)
        split = (nm[nm.country.isin(top.index)].pivot_table(index="country", columns="cargo_group", values="nmpa_000_tonnes",
                                                            aggfunc="sum", fill_value=0).reindex(top.index))
        cargos = []
        for cg, c in nm.groupby("cargo_group"):
            ctot = float(c.nmpa_000_tonnes.sum())
            named = c[c.country != OTHER].sort_values("nmpa_000_tonnes", ascending=False)
            lead = named.iloc[0] if len(named) else None
            lead_share = float(lead.nmpa_000_tonnes / ctot * 100) if lead is not None and ctot else 0.0
            # backup sources: countries that already supply India's major ports with this cargo, ranked by volume
            allc = g[(g.cargo_group == cg) & (g.country != OTHER) & (g.all_major_ports_000_tonnes >= MIN_BACKUP_KT) & (g.doubtful == "")]
            allc = allc.sort_values("all_major_ports_000_tonnes", ascending=False)
            backups = [{"country": r.country, "all_major_ports_kt": float(r.all_major_ports_000_tonnes),
                        "nmpa_kt": float(r.nmpa_000_tonnes),
                        "nmpa_share_of_country_pct": round(float(r.nmpa_000_tonnes / r.all_major_ports_000_tonnes * 100), 1)}
                       for r in allc.itertuples() if r.country != (lead.country if lead is not None else None)][:6]
            cargos.append({
                "cargo_group": cg, "nmpa_kt": round(ctot, 1), "share_of_direction_pct": round(ctot / total * 100, 1) if total else 0.0,
                "countries": int((named.nmpa_000_tonnes > 0).sum()),
                "lead_country": lead.country if lead is not None else None, "lead_share_pct": round(lead_share, 1),
                "dependence": _level(lead_share),
                "top3": [{"country": r.country, "kt": float(r.nmpa_000_tonnes), "share_pct": round(float(r.nmpa_000_tonnes / ctot * 100), 1)}
                         for r in named.head(3).itertuples()],
                "india_major_ports_kt": round(float(g[g.cargo_group == cg].all_major_ports_000_tonnes.sum()), 1),
                "backups": backups,
                "new_sources": [b for b in backups if b["nmpa_kt"] == 0][:4],
            })
        cargos.sort(key=lambda x: -x["nmpa_kt"])
        out["directions"][direction] = {
            "nmpa_total_kt": round(total, 1), "countries": int((by_country.drop(OTHER, errors="ignore") > 0).sum()),
            "top_countries": [{"country": k, "kt": round(float(v), 1), "share_pct": round(float(v / total * 100), 1)} for k, v in top.items()],
            "top_split": {"countries": list(split.index), "groups": list(split.columns),
                          "values": [[round(float(x), 1) for x in row] for row in split.values.tolist()]},
            "other_countries_kt": round(float(by_country.get(OTHER, 0.0)), 1),
            "cargos": cargos,
        }
    imp = out["directions"].get("import (unloaded)", {})
    high = [c for c in imp.get("cargos", []) if c["dependence"] == "high" and c["nmpa_kt"] >= 500]
    out["headline"] = (
        (f"In 2024-25, {len(high)} of NMPA's main import cargos came mostly (half or more) from one country: "
         + "; ".join(f"{c['cargo_group'].lower()} {c['lead_share_pct']:.0f}% from {c['lead_country']}" for c in high[:4]) + ".")
        if high else "No main import cargo depended on one country for half or more of its tonnes in 2024-25.")
    out["doubtful"] = [{"direction": k[0], "cargo_group": k[1], "country": k[2], "note": v} for k, v in DOUBTFUL.items()]
    out["names_merged"] = len(NAMES)
    out["limits"] = ("Country names are spelt several ways in the publication; spellings are merged (e.g. four spellings of Saudi Arabia). One year only (2024-25, the latest published), major ports only (private ports are not in these tables), "
                     "annual totals (no months). 'Other countries' is a total printed in the publication, not a country. "
                     "In the export table for 'other cargo (incl. containers)', NMPA's country figures add up to 2,054 thousand tonnes "
                     "but the printed total is 1,945: a discrepancy in the publication itself.")
    return out
