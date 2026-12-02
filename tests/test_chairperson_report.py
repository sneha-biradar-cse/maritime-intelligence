"""Chairperson's monthly report: every section present, numbers equal to their owning module, decisions distinct, PDF, API."""
import re
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from backend.app.services import chairperson_report as C
from backend.app.services import trade_target as tt
from backend.app.services import lppi_cockpit as L
from backend.app.services import delay_alerts as D
from backend.app.main import app

R = C.build()


def test_all_sections_build():
    assert R["unavailable"] == {}
    for k in C.SECTIONS:
        assert R[k] and R[k].get("plain") and R[k].get("tab")


def test_numbers_equal_the_owning_modules():
    t = tt.get_target_tracker()
    assert R["target"]["done_t"] == t["done_tonnes"] and R["target"]["needed_per_month_t"] == t["needed_per_month_tonnes"]
    assert R["target"]["months_left"] == (len(t["months_left"]) if isinstance(t["months_left"], list) else t["months_left"])
    assert R["ranking"]["turnaround_needed_h"] == L.turnaround_needed()["needed_rest_of_year_h"]
    assert R["alerts"]["counts"] == D.all_alerts()["counts"]


def test_decisions_are_distinct_and_point_to_a_tab():
    ds = R["decisions"]
    assert ds and len({d["decision"] for d in ds}) == len(ds)
    tabs = {"Trade Intelligence", "Sagar Aankalan", "Anomaly Detection", "Incentive Engine"}
    assert all(d["tab"] in tabs and d["owner"] for d in ds)
    # no customer is the subject of two decisions
    named = [m.group(1) for d in ds for m in [re.search(r"(?:with|for) ([A-Z][A-Za-z+ &.]+?)(?: and|:)", d["decision"])] if m]
    assert len(named) == len(set(named))


def test_no_raw_lists_in_the_text():
    for k in C.SECTIONS:
        assert "['" not in R[k]["plain"]


def test_pdf():
    b = C.pdf(R)
    assert b[:4] == b"%PDF" and len(b) > 3000


def test_api_and_tab_uses_only_the_report():
    c = TestClient(app)
    assert c.get("/chairperson/report").json()["decisions"]
    assert c.get("/chairperson/report.pdf").content[:4] == b"%PDF"
    app_txt = (Path(__file__).resolve().parents[1] / "frontend" / "app.py").read_text(encoding="utf-8")
    a = app_txt.index("with tabs[0]:"); b = app_txt.index("with tabs[1]:")
    assert set(re.findall(r'api_get\("([^"]+)"', app_txt[a:b])) == {"/chairperson/report"}
