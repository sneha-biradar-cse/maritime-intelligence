"""Official customer view from NMPA's berth-wise statistics: import checks, no double counting, shares, comparison, privacy, API."""
import re
from pathlib import Path

import pandas as pd
import pytest
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[1]
from backend.app.services import trade_official_customers as O  # noqa: E402
from backend.app.main import app  # noqa: E402

pytestmark = pytest.mark.skipif(not O.available(), reason="NMPA-shared berth-wise data not present (it is kept out of GitHub)")


def test_detail_lines_add_up_to_nmpa_grand_total():
    d = pd.read_csv(O.LINES)
    assert d.tonnes.sum() == pytest.approx(50_049_129, abs=1)
    g = d.groupby("cargo_group").tonnes.sum()
    assert g["Crude oil"] == pytest.approx(16_992_797, abs=1) and g["Coal and coke"] == pytest.approx(8_075_374, abs=1)


def test_importer_refuses_when_a_total_does_not_match(tmp_path):
    import sys
    sys.path.insert(0, str(ROOT / "scripts"))
    import import_nmpa_berthwise as imp
    src = ROOT / "data" / "nmpa_shared" / "originals" / "Berth wise statistics (2025-26).xlsx"
    if not src.exists():
        pytest.skip("original workbook not present")
    x = pd.read_excel(src, header=None)
    row = x.index[x[0].astype(str).str.strip() == "LPG (HPCL)"][0]
    x.iat[row, 19] = x.iat[row, 19] + 1000          # break one total
    bad = tmp_path / "bad.xlsx"; x.to_excel(bad, header=False, index=False)
    _, _, problems = imp.read(bad)
    assert any("TOTAL LPG" in p for p in problems)


def test_main_parties_and_shares():
    s = O.summary()
    top = {p["party"]: p for p in s["parties"]}
    assert top["MRPL"]["tonnes"] == pytest.approx(23_433_962, abs=1)
    c = {x["cargo_group"]: x for x in s["cargos"]}
    assert (c["LPG"]["lead_party"], round(c["LPG"]["lead_share_pct"])) == ("HPCL", 72)
    assert (c["Iron ore"]["lead_party"], round(c["Iron ore"]["lead_share_pct"])) == ("KIOCL", 84)
    assert c["Crude oil"]["lead_share_pct"] == pytest.approx(100.0)


def test_comparison_verdicts_are_fair():
    v = {c["cargo_group"]: c["reading"] for c in O.summary()["compare"]}
    assert v["Crude oil"].startswith("Agree") and v["Limestone"].startswith("Agree")
    assert v["Coal and coke"].startswith("Different roles") and v["LPG"].startswith("Different roles")
    assert v["Cement"].startswith("Differ")


def test_nmpa_shared_data_is_kept_out_of_github():
    assert "data/nmpa_shared/" in (ROOT / ".gitignore").read_text()


def test_api_and_placement():
    r = TestClient(app).get("/trade/official-customers").json()
    assert r["available"] and r["parties"][0]["party"] == "MRPL"
    txt = (ROOT / "frontend" / "app.py").read_text(encoding="utf-8")
    cur, tabs = None, set()
    for l in txt.split("\n"):
        m = re.match(r"^with tabs\[(\d+)\]:", l)
        if m:
            cur = int(m.group(1))
        if "/trade/official-customers" in l:
            tabs.add(cur)
    assert tabs == {3}
