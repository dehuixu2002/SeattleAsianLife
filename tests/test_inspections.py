import json
from pathlib import Path

import pandas as pd

from SeattleAsianLife.inspections import get_inspection_history, get_latest_inspection
from SeattleAsianLife.models import INSPECTION_DISCLAIMER

FIXTURES = Path(__file__).parent / "fixtures"


def _data():
    inspections = pd.read_csv(FIXTURES / "sample_inspections_clean.csv")
    inspections["inspection_date"] = pd.to_datetime(inspections.inspection_date)
    matches = pd.read_csv(FIXTURES / "sample_matches.csv", dtype="string")
    return inspections, matches


def test_history_groups_violations_and_sorts_newest_first():
    inspections, matches = _data()
    history = get_inspection_history("sal_osm_node_900001", inspections, matches)
    expected = json.loads((FIXTURES / "expected_outputs.json").read_text())[
        "get_inspection_history_confirmed_multi_violation"
    ]["expected_result"]
    assert history["status"] == expected["status"]
    assert history["match_status"] == expected["match_status"]
    assert history["establishment_id"] == expected["establishment_id"]
    assert len(history["inspections"]) == expected["inspection_count"]
    assert [event["inspection_serial_num"] for event in history["inspections"]] == expected[
        "ordered_serial_nums"
    ]
    assert len(history["inspections"][0]["violations"]) == expected["first_event_violation_count"]
    assert history["disclaimer"] == INSPECTION_DISCLAIMER
    assert (
        get_latest_inspection("sal_osm_node_900001", inspections, matches)["latest_inspection"]
        == history["inspections"][0]
    )


def test_unmatched_uncertain_and_unknown_place_states():
    inspections, matches = _data()
    unmatched = get_inspection_history("sal_osm_node_900005", inspections, matches)
    uncertain = get_inspection_history("sal_osm_node_900006", inspections, matches)
    unknown = get_inspection_history("not-present", inspections, matches)
    assert (unmatched["status"], unmatched["match_status"], unmatched["inspections"]) == (
        "unavailable",
        "unmatched",
        [],
    )
    assert (uncertain["status"], uncertain["match_status"], uncertain["inspections"]) == (
        "uncertain",
        "uncertain",
        [],
    )
    assert unknown["status"] == "unavailable"


def test_invalid_inputs_return_error_with_disclaimer():
    result = get_inspection_history("p", pd.DataFrame(), pd.DataFrame())
    assert result["status"] == "error"
    assert result["disclaimer"] == INSPECTION_DISCLAIMER
