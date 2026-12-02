"""Trade by partner country: extraction, merged spellings, dependence, backup sources, doubtful values, API, tab placement."""
import re
from pathlib import Path

import pandas as pd
import pytest
from fastapi.testclient import TestClient

from backend.app.services import trade_countries as T
from backend.app.main import app

S = T.summary()
IMP, EXP = S["directions"]["import (unloaded)"], S["directions"]["export (loaded)"]


def test_totals_match_the_earlier_verified_extraction():
    assert IMP["nmpa_total_kt"] == pytest.approx(29094, abs=1)
    assert EXP["nmpa_total_kt"] == pytest.approx(8035, abs=1)


def test_spellings_are_merged():
    d = T._data()
    names = set(d.country)
    assert "Saudi Arabia" in names and not ({"Soudi Arabia", "Soud Arebia", "Soudi arebia", "Netherland", "Austalia"} & names)
    assert d[d.country != T.OTHER].country.nunique() < 105


def test_russia_is_the_largest_import_partner_and_china_takes_all_iron_ore():
    assert IMP["top_countries"][0]["country"] == "Russia" and IMP["top_countries"][0]["share_pct"] == pytest.approx(31.1, abs=0.2)
    iron = [c for c in EXP["cargos"] if c["cargo_group"].startswith("Iron ore")][0]
    assert iron["lead_country"] == "China" and iron["lead_share_pct"] == pytest.approx(100.0)


def test_dependence_levels_follow_the_rule():
    for c in IMP["cargos"] + EXP["cargos"]:
        expected = "high" if c["lead_share_pct"] >= 50 else ("medium" if c["lead_share_pct"] >= 30 else "low")
        assert c["dependence"] == expected


def test_backup_sources_exclude_the_lead_country_and_doubtful_rows():
    for c in IMP["cargos"]:
        names = [b["country"] for b in c["backups"]]
        assert c["lead_country"] not in names and T.OTHER not in names
        assert all(b["all_major_ports_kt"] >= T.MIN_BACKUP_KT for b in c["backups"])
    crude = [c for c in IMP["cargos"] if c["cargo_group"] == "POL crude"][0]
    assert "Pakistan" not in [b["country"] for b in crude["backups"]]
    assert S["doubtful"] and S["doubtful"][0]["country"] == "Pakistan"


def test_api():
    r = TestClient(app).get("/trade/countries").json()
    assert r["directions"]["import (unloaded)"]["top_countries"][0]["country"] == "Russia"


def test_section_lives_in_trade_intelligence_only():
    app_txt = (Path(__file__).resolve().parents[1] / "frontend" / "app.py").read_text(encoding="utf-8")
    cur, tabs = None, set()
    for l in app_txt.split("\n"):
        m = re.match(r"^with tabs\[(\d+)\]:", l)
        if m:
            cur = int(m.group(1))
        if "/trade/countries" in l:
            tabs.add(cur)
    assert tabs == {3}
