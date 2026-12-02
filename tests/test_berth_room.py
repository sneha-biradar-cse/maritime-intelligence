"""Incentive Engine berth room on NMPA's official 2025-26 figures: occupancy, tonnes vs usable capacity, who can use a berth."""
import pytest
from fastapi.testclient import TestClient

from backend.app.services import incentive_decision_aids as da
from backend.app.main import app

pytestmark = pytest.mark.skipif(not da._official_berths(), reason="NMPA-shared berth-wise data not present (kept out of GitHub)")
R = da.berth_room()
B = {r["key"]: r for r in R["rows"]}


def test_official_tonnes_and_utilisation_agree():
    off = da._official_berths()
    for k, o in off.items():
        if o["tonnes"] > 0:
            assert o["tonnes"] / (o["rated_capacity_mt"] * 1e6) * 100 == pytest.approx(o["utilisation_rated_pct"], abs=0.1)


def test_berths_above_usable_capacity():
    assert B["16"]["usable_used_pct"] == pytest.approx(133.4, abs=0.1) and B["16"]["room_t"] < 0
    assert B["8"]["usable_used_pct"] > 100 and B["13"]["usable_used_pct"] > 100
    assert R["headline"].startswith("3 berth(s) already handled more than NMPA's usable capacity")


def test_captive_and_concession_berths_are_not_offered_as_room_for_others():
    assert "UPCL" in B["15"]["who_can_use"] and "concessionaire" in B["14"]["who_can_use"]
    room_part = R["headline"].split("Most room left")[1].split("(Berth 15")[0]
    assert "Berth 15" not in room_part and "Berth 14" not in room_part


def test_coast_guard_berth_left_out():
    assert "1" not in B


def test_berth_check_uses_official_occupancy():
    b = da.berth_check("LPG", 10.0)
    r13 = next(r for r in b["rows"] if r["berth"] == "13")
    assert r13["busy_source"] == "official" and r13["busy_now_pct"] == pytest.approx(75.1, abs=0.1)
    assert r13["capacity_used_pct"] == pytest.approx(101.6, abs=0.1)
    assert b["months"] == "NMPA official 2025-26"


def test_estimate_overstates_general_cargo_berths():
    # the reason the official figure replaces it: e.g. Berth 4 is 12% busy officially, ~71% by the daily-report count
    assert B["4"]["occupancy_pct"] < 20 < B["4"]["estimate_busy_pct"]


def test_api():
    r = TestClient(app).get("/incentive/berth-room").json()
    assert r["available"] and len(r["rows"]) == 16
