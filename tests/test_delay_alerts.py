"""Alerts and delay explanations: rules, like-with-like comparisons, record checks, agreement with Trade Intelligence, API."""
import pandas as pd
import pytest
from fastapi.testclient import TestClient

from backend.app.services import delay_alerts as D
from backend.app.services import trade_waiting as tw
from backend.app.main import app

R = D.all_alerts()
A = R["alerts"]


def test_every_alert_explains_itself():
    assert A, "no alerts built"
    for a in A:
        assert a["title"] and a["detail"] and a["what_to_check"] and a["source"]
        assert a["severity"] in {"high", "medium", "info", "check"}
        assert a["type"] in D.LABELS


def test_rules_are_written_for_every_type_shown():
    assert set(a["type"] for a in A if a["type"] != "court_arrest") <= set(D.RULES)


def test_waiting_events_agree_with_trade_intelligence():
    mine, theirs = D.waiting_events(), tw.build_waiting_events()
    mine = mine[mine.wait.notna()]   # Trade Intelligence keeps only events with a stated waiting time
    assert len(mine) == len(theirs)
    assert mine.wait.sum() == pytest.approx(theirs.wait.sum())


def test_non_cargo_calls_are_kept_out_of_waiting_statistics():
    ev = D.waiting_events()
    assert ev[ev.reason.str.upper().str.contains("COURT ARREST")].non_cargo.all()
    assert ev[ev.vessel.str.match(r"^TUG\b") & ~ev.vessel.str.contains("BARGE")].non_cargo.all()
    w = D.waiting_breakdown()
    assert w["excluded_non_cargo"] > 0 and w["events"] == int((~ev.non_cargo & ev.wait.notna()).sum())


def test_long_waits_exceed_their_cargo_norm():
    ev = D.waiting_events(); norms = D._family_norms(ev)
    for a in (a for a in A if a["type"] == "long_wait"):
        fam = ev[ev.cargo == a["cargo"]].family.iloc[0]
        assert a["value"] >= max(norms[fam]["p90"], 2.0)


def test_departure_slips_are_within_plausible_range():
    for a in (a for a in A if a["type"] == "departure_slip" and "departures slipped" not in a["title"]):
        assert 3 <= a["value"] <= 10
    # implausible 'slips' (over 10 days) become records to check, never delay alerts
    x = D.departure_slips()
    assert (x.slip_days <= 0).mean() > 0.7


def test_very_long_stays_are_records_to_check_not_delays():
    assert all(a["value"] is None or a["value"] <= 20 for a in A if a["type"] == "long_stay")


def test_customer_side_is_the_largest_share_of_waiting():
    w = D.waiting_breakdown()
    assert w["share_customer_side_pct"] > w["share_port_side_pct"]
    assert w["customers"][0]["ship_days"] >= w["customers"][-1]["ship_days"]


def test_severity_order():
    order = [D.SEV_ORDER[a["severity"]] for a in A]
    assert order == sorted(order)


def test_api():
    c = TestClient(app)
    s = c.get("/alerts/summary").json()
    assert {"alerts", "counts", "rules", "as_of"} <= set(s) and len(s["alerts"]) == len(A)
    w = c.get("/alerts/waiting").json()
    assert {"by_month", "customers", "share_customer_side_pct"} <= set(w)


def test_cargo_trends_stay_in_trade_intelligence():
    assert not any(a["type"] == "cargo_decline" for a in A)
    assert "cargo_decline" not in D.RULES and "cargo_decline" not in D.LABELS
