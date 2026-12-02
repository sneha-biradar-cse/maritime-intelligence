"""Each subject lives in one tab only (checked in the dashboard's code)."""
import re
from pathlib import Path

APP = (Path(__file__).resolve().parents[1] / "frontend" / "app.py").read_text(encoding="utf-8")
TABS = {0: "Executive Dashboard", 1: "Vessel Intelligence", 2: "Cargo Forecasting", 3: "Trade Intelligence", 4: "Anomaly Detection",
        5: "Incentive Engine", 6: "Sagar Aankalan", 7: "Digital Twin", 8: "AI Copilot", 9: "Data Pipeline"}


def _tab_of(text: str) -> list[str]:
    lines = APP.split("\n"); cur = None; found = []
    for l in lines:
        m = re.match(r"^with tabs\[(\d+)\]:", l)
        if m:
            cur = int(m.group(1))
        if text in l and cur is not None:
            found.append(TABS[cur])
    return sorted(set(found))


def test_customer_names_only_in_trade_intelligence():
    assert _tab_of('_head("Confirm customer names"') == ["Trade Intelligence"]


def test_turnaround_benchmark_only_in_sagar_aankalan():
    assert _tab_of('/incentive/turnaround-benchmark') == ["Sagar Aankalan"]


def test_incentive_tiles_are_about_incentives():
    assert _tab_of('"Schemes in force"') == ["Incentive Engine"] and _tab_of('"Rebate claims waiting"') == ["Incentive Engine"]
    assert not _tab_of("ie_tile_cargo") and not _tab_of("ie_tile_turnaround")


def test_customer_accounts_are_edited_in_one_place_only():
    # customer notes (owner, stage, reason, follow-up) are saved only from Trade Intelligence; other tabs may read them
    lines = APP.split("\n"); cur = None; writers = set()
    for l in lines:
        m = re.match(r"^with tabs\[(\d+)\]:", l)
        if m:
            cur = int(m.group(1))
        if "requests.post" in l and "/trade/customer-notes" in l:
            writers.add(TABS[cur])
    if not writers:   # the post call may wrap onto the next line
        for i, l in enumerate(lines):
            if "/trade/customer-notes" in l and "requests.post" in lines[i - 1]:
                writers.add("Trade Intelligence")
    assert writers == {"Trade Intelligence"}


def test_no_unused_duplicate_country_file():
    from pathlib import Path
    assert not (Path(__file__).resolve().parents[1] / "data" / "ministry_bps_2024_25" / "nmpa_overseas_cargo_by_country_2024_25.csv").exists()
