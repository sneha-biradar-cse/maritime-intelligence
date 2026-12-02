"""Ship size per cargo: weighted averages, windows, mixed categories kept out of the headline, API, placement."""
import re
from pathlib import Path

import pandas as pd
import pytest
from fastapi.testclient import TestClient

from backend.app.services import trade_ship_size as S
from backend.app.main import app

ROOT = Path(__file__).resolve().parents[1]
R = S.summary()
BY = {r["label"]: r for r in R["cargos"]}


def test_size_is_all_tonnes_over_all_ships():
    d = S._data()
    r = BY["Crude imports"]
    end = pd.Period(R["latest_month"], "M")
    win = {str(p) for p in pd.period_range(end - 11, end, freq="M")}
    g = d[(d.commodity == r["commodity"]) & (d.section == "UNLOADED") & d.ym.isin(win)]
    assert r["size_last12_t"] == round(g.tonnes.sum() / g.ships.sum())


def test_windows_are_twelve_months_each_and_back_to_back():
    assert R["window_last12"].startswith("Nov 2025") and R["window_prev12"].startswith("Nov 2024")


def test_known_findings():
    assert BY["Iron ore exports"]["change_pct"] == pytest.approx(11.5, abs=0.1)
    assert BY["POL products exports"]["change_pct"] == pytest.approx(-21.3, abs=0.1)
    assert BY["POL products exports"]["ships_last12"] > BY["POL products exports"]["ships_prev12"]


def test_mixed_categories_never_lead_the_headline():
    assert all(r["mixed"] for r in R["cargos"] if r["commodity"] in ("OTHER CARGO", "OTH. LIQ. CARGOES", "PETROCHEMICALS"))
    assert "other cargo" not in R["headline"].lower() and "petrochemical" not in R["headline"].lower()


def test_small_cargos_are_left_out():
    assert all(r["tonnes_last12"] >= S.MIN_TONNES and r["ships_last12"] >= S.MIN_SHIPS for r in R["cargos"])


def test_api_and_placement():
    r = TestClient(app).get("/trade/ship-size").json()
    assert r["available"] and r["cargos"]
    txt = (ROOT / "frontend" / "app.py").read_text(encoding="utf-8")
    cur, tabs = None, set()
    for l in txt.split("\n"):
        m = re.match(r"^with tabs\[(\d+)\]:", l)
        if m:
            cur = int(m.group(1))
        if "/trade/ship-size" in l:
            tabs.add(cur)
    assert tabs == {3}
