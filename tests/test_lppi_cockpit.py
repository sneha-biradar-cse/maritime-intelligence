"""Sagar Aankalan cockpit: extraction, scoring, validation against the official 2024-25 LPPI, and the API."""
import math
import pandas as pd
import pytest
from fastapi.testclient import TestClient

from backend.app.services import lppi_cockpit as L
from backend.app.main import app

IND = pd.read_csv(L.IND)


def _v(metric, commodity, port="New Mangalore", year="2024-25"):
    r = IND[(IND.metric == metric) & (IND.commodity == commodity) & (IND.port == port) & (IND.year == year)]
    return r.value.iloc[0]


def test_extracted_values_match_ministry_headlines():
    # NMPA's all-cargo figures equal the Ministry's published headline numbers for 2024-25
    assert _v("turnaround_h", "All cargo") == pytest.approx(40.43)
    assert _v("prebirthing_wait_h", "All cargo") == pytest.approx(19.50)
    assert _v("output_per_berth_day_t", "All cargo") == pytest.approx(24114)
    assert _v("turnaround_h", "Containers") == pytest.approx(19.42)   # not averaged with the all-cargo total row


def test_publication_typos_are_flagged_not_used():
    assert math.isnan(_v("output_per_berth_day_t", "Iron ore"))
    assert math.isnan(_v("turnaround_h", "Other dry bulk", port="V.O. Chidambaranar"))
    assert IND.note.fillna("").str.contains("typo").sum() == 2
    thermal_idle = IND[(IND.metric == "idle_at_berth_h") & (IND.commodity == "Thermal coal")]
    assert thermal_idle.value.isna().all() and len(thermal_idle) == 26


def test_every_port_and_both_years_present():
    assert set(IND.port) >= {"New Mangalore", "Paradip", "Deendayal", "JNPA", "Visakhapatnam"}
    assert set(IND.year) == {"2023-24", "2024-25"}


def test_scores_are_between_0_and_100_and_ranks_are_complete():
    r = L.ranking()
    assert r.score.between(0, 100).all()
    for _, g in r.groupby(["segment", "category"]):
        assert sorted(g["rank"]) == list(range(1, len(g) + 1)) or g["rank"].min() == 1


def test_official_results_for_nmpa():
    o = L.official_view()
    assert (o["Container"]["rank"], o["Container"]["ports_in_group"], o["Container"]["score"]) == (2, 5, 54.70)
    assert (o["Liquid bulk"]["rank"], o["Liquid bulk"]["ports_in_group"], o["Liquid bulk"]["rank_among_majors"]) == (5, 12, 3)
    assert (o["Dry bulk"]["rank"], o["Dry bulk"]["ports_in_group"], o["Dry bulk"]["rank_among_majors"]) == (16, 20, 7)
    assert o["Container"]["leader"] == "Deendayal" and o["Liquid bulk"]["leader"].startswith("Sikka")


def test_official_weights_are_used():
    w = L.weights()
    assert w["status"] == "official"
    for seg in ("Dry bulk", "Liquid bulk"):
        assert sum(w["indicators_by_segment"][seg].values()) == pytest.approx(1.0)
        assert w["indicators_by_segment"][seg]["cargo"] == 0.26
    assert w["indicators_by_segment"]["Container"]["turnaround_h"] == 0.12


def test_replica_agrees_with_official_order():
    v = {c["segment"]: c for c in L.validation()}
    assert v["Container"]["order_agreement"] == pytest.approx(1.0)
    assert v["Container"]["nmpa_replica_rank_among_majors"] == v["Container"]["nmpa_official_rank_among_majors"] == 2
    assert sum(c["order_agreement"] for c in v.values()) / len(v) >= 0.7


def test_validation_reports_mismatches_honestly():
    assert any(not c["matches"] for c in L.validation())


def test_kolkata_and_haldia_are_one_port_as_officially():
    t = L.segment_table("2024-25")
    assert "Syama Prasad Mookerjee" in set(t.port) and not ({"Kolkata Dock System", "Haldia Dock Complex"} & set(t.port))


def test_zero_turnaround_means_no_ships_not_instant():
    t = L.segment_table("2024-25")
    assert (t.turnaround_h.dropna() > 0).all()


def test_nmpa_position_and_gaps():
    pos = {p["segment"]: p for p in L.nmpa_position()}
    assert pos["Container"]["rank"] == 2 and pos["Container"]["leader"] == "Deendayal"
    liq = pd.DataFrame(pos["Liquid bulk"]["gaps"]).set_index("key")
    assert liq.loc["prebirthing_wait_h", "nmpa"] > liq.loc["prebirthing_wait_h", "group_middle"]   # NMPA tankers wait longer than the middle port


def test_what_if_better_turnaround_never_lowers_the_score():
    for seg in ("Liquid bulk", "Dry bulk", "Container"):
        w = L.what_if(seg, turnaround_change_pct=-30)
        assert w["after"]["score"] >= w["before"]["score"] - 1e-9
        assert w["after"]["rank"] <= w["before"]["rank"]


def test_this_year_and_turnaround_needed():
    ty = L.this_year()
    assert ty["rows"] and {r["status"] for r in ty["rows"]} <= {"improving", "worse", "about the same"}
    overall = [r for r in ty["rows"] if r["segment"] == "All cargo" and r["indicator"] == "Turnaround time"][0]
    assert overall["status"] == "worse"   # 45.54 h vs 41.36 h in Apr-Sep
    tn = L.turnaround_needed()
    assert tn["last_full_year_turnaround_h"] == pytest.approx(43.23)
    assert tn["needed_rest_of_year_h"] < tn["this_year_so_far_h"]


def test_api():
    c = TestClient(app)
    s = c.get("/lppi/summary").json()
    assert {"nmpa", "validation", "official", "this_year", "turnaround_needed", "weights"} <= set(s)
    w = c.get("/lppi/what-if", params={"segment": "Liquid bulk", "turnaround_change_pct": -25}).json()
    assert w["after"]["rank"] <= w["before"]["rank"]
