"""The platform's monthly figures checked line by line against NMPA's own Excel statement (March 2026)."""
import re
from pathlib import Path

import pandas as pd
import pytest
from fastapi.testclient import TestClient

from backend.app.services import trade_statement_check as S
from backend.app.main import app

ROOT = Path(__file__).resolve().parents[1]
pytestmark = pytest.mark.skipif(not S.statements(), reason="NMPA-shared Excel statement not present (kept out of GitHub)")
C = {c["month"]: c for c in S.summary()["checks"]}


def test_march_2026_cargo_lines_are_identical():
    c = C["2026-03"]["cargo"]
    assert c["lines"] == 21 and not c["only_platform"] and not c["only_statement"]
    assert all(v == 21 for v in c["fields_identical"].values())
    assert c["tonnes_platform"] == c["tonnes_statement"] == 4_167_152


def test_march_2026_container_lines_are_identical_and_empties_explained():
    c = C["2026-03"]["containers"]
    assert c["lines"] == 61 and all(v == 61 for v in c["fields_identical"].values())
    assert c["only_statement"] == ["Empty Container", "Empty Container-Reefer"] and c["only_statement_note"]


def test_true_meaning_of_two_columns():
    # vessels_prev_year = previous financial year to date (here: all of 2024-25), not March 2025
    x = S._excel_cargo(next(p for m, p in S.statements() if m == "2026-03"))
    p = pd.read_csv(S.CARGO); p = p[(p.month == "March") & (p.year == 2026)]
    edible = p[p.commodity == "EDIBLE OIL"].iloc[0]
    row = x[x.name == "EDIBLE OIL"].iloc[0]
    assert edible.vessels_prev_year == row.ships_prev_year_to_date == 86
    assert edible.pct_variation_yoy == pytest.approx(round(row.pct_year_to_date, 2), abs=0.01)
    assert "previous financial year to date" in S.COLUMN_MEANING["vessels_prev_year"]


def test_no_code_presents_the_year_to_date_column_as_monthly():
    txt = (ROOT / "backend" / "app" / "services" / "ml_models.py").read_text(encoding="utf-8")
    assert "pct_variation_yoy-derived" not in txt


def test_api_and_placement():
    r = TestClient(app).get("/trade/statement-check").json()
    assert r["available"] and r["checks"][0]["all_identical"]
    app_txt = (ROOT / "frontend" / "app.py").read_text(encoding="utf-8")
    cur, tabs = None, set()
    for l in app_txt.split("\n"):
        m = re.match(r"^with tabs\[(\d+)\]:", l)
        if m:
            cur = int(m.group(1))
        if "/trade/statement-check" in l:
            tabs.add(cur)
    assert tabs == {3}
