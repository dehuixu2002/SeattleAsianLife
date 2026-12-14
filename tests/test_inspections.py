import json
from pathlib import Path

import pandas as pd

from SeattleAsianLife.inspections import get_inspection_history, get_latest_inspection
from SeattleAsianLife.models import INSPECTION_DISCLAIMER, INSPECTIONS_COLUMNS, MATCHES_COLUMNS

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


def _event_rows(outcomes=("Satisfactory", "Satisfactory")):
    shared = {
        "establishment_id": "e1",
        "inspection_serial_num": "event-1",
        "business_name": "Moved Cafe",
        "city": "Seattle",
        "zip_code": "98101",
        "inspection_date": pd.Timestamp("2026-01-01"),
        "inspection_type": "Routine",
        "inspection_score": 0.0,
        "grade": "Excellent",
        "inspection_closed_business": "No",
        "source": "Public Health - Seattle & King County",
    }
    return pd.DataFrame(
        [
            {
                **shared,
                "inspection_id": f"e1__event-1__{index}",
                "address": "500 Pine Ave",
                "inspection_result": outcome,
                "violation_type": violation,
                "violation_description": f"Violation {index}",
                "violation_points": 5.0,
            }
            for index, (outcome, violation) in enumerate(zip(outcomes, ("RED", "BLUE")))
        ],
        columns=INSPECTIONS_COLUMNS,
    )


def _confirmed_match():
    return pd.DataFrame(
        [
            {
                "place_id": "p1",
                "establishment_id": "e1",
                "match_status": "confirmed",
                "match_method": "exact_name_address_city",
                "match_score": 1.0,
            }
        ],
        columns=MATCHES_COLUMNS,
    )


def test_conflicting_outcomes_for_one_event_are_withheld_in_any_row_order():
    inspections = _event_rows(("Satisfactory", "Unsatisfactory"))
    matches = _confirmed_match()

    forward = get_inspection_history("p1", inspections, matches)
    reversed_rows = get_inspection_history("p1", inspections.iloc[::-1], matches)

    assert forward["status"] == reversed_rows["status"] == "unavailable"
    assert forward["inspections"] == reversed_rows["inspections"] == []
    assert "conflicting source details" in forward["message"]
    assert forward["message"] == reversed_rows["message"]
    json.dumps(forward, allow_nan=False)


def test_move_history_keeps_each_event_address_and_result():
    old_event = _event_rows(("Satisfactory", "Satisfactory"))
    old_event.loc[:, "inspection_serial_num"] = "old-event"
    old_event.loc[:, "inspection_id"] = ["e1__old-event__0", "e1__old-event__1"]
    old_event.loc[:, "address"] = "10 Main St"
    old_event.loc[:, "inspection_date"] = pd.Timestamp("2025-01-01")
    new_event = _event_rows(("Unsatisfactory", "Unsatisfactory"))
    inspections = pd.concat([old_event, new_event], ignore_index=True)
    matches = _confirmed_match()

    forward = get_inspection_history("p1", inspections, matches)
    reversed_rows = get_inspection_history("p1", inspections.iloc[::-1], matches)
    forward_events = [
        (event["address"], event["inspection_result"]) for event in forward["inspections"]
    ]
    reversed_events = [
        (event["address"], event["inspection_result"])
        for event in reversed_rows["inspections"]
    ]

    assert forward_events == reversed_events == [
        ("500 Pine Ave", "Unsatisfactory"),
        ("10 Main St", "Satisfactory"),
    ]


def test_non_finite_inspection_values_are_safe_for_strict_json_serialization():
    inspections = _event_rows()
    inspections.loc[:, "inspection_score"] = float("inf")
    inspections.loc[0, "violation_points"] = float("-inf")

    history = get_inspection_history("p1", inspections, _confirmed_match())
    serialized = json.dumps(history, allow_nan=False)

    assert history["status"] == "available"
    assert history["inspections"][0]["inspection_score"] is None
    assert any(
        violation["violation_points"] is None
        for violation in history["inspections"][0]["violations"]
    )
    assert "Infinity" not in serialized


def test_missing_source_pd_na_falls_back_without_error():
    inspections = _event_rows()
    inspections["source"] = pd.Series([pd.NA, pd.NA], dtype="object")

    history = get_inspection_history("p1", inspections, _confirmed_match())

    assert history["status"] == "available"
    assert history["inspections"][0]["source"] == "Public Health - Seattle & King County"


def test_equivalent_integer_and_float_scores_do_not_conflict():
    inspections = _event_rows()
    inspections["inspection_score"] = pd.Series([8, 8.0], dtype=object)

    history = get_inspection_history("p1", inspections, _confirmed_match())

    assert history["status"] == "available"
    assert len(history["inspections"]) == 1
    assert history["inspections"][0]["inspection_score"] in (8, 8.0)
    json.dumps(history, allow_nan=False)


def test_missing_serials_are_withheld_without_na_event_ids_or_cross_row_merges():
    valid = _event_rows().iloc[[0]].copy()
    valid.loc[:, "inspection_serial_num"] = "valid-event"
    missing = _event_rows(("Satisfactory", "Unsatisfactory"))
    missing.loc[:, "inspection_serial_num"] = pd.Series([pd.NA, "   "], dtype="string")
    inspections = pd.concat([valid, missing], ignore_index=True)

    history = get_inspection_history("p1", inspections, _confirmed_match())

    assert history["status"] == "available"
    assert [event["inspection_serial_num"] for event in history["inspections"]] == [
        "valid-event"
    ]
    assert all("<NA>" not in event["inspection_id"] for event in history["inspections"])
    assert "missing identifiers" in history["message"]
    json.dumps(history, allow_nan=False)


def test_duplicate_place_id_with_conflicting_match_rows_is_order_independent():
    matches = pd.concat(
        [
            _confirmed_match(),
            pd.DataFrame(
                [
                    {
                        "place_id": "p1",
                        "establishment_id": "e2",
                        "match_status": "confirmed",
                        "match_method": "exact_name_address_city",
                        "match_score": 1.0,
                    }
                ],
                columns=MATCHES_COLUMNS,
            ),
        ],
        ignore_index=True,
    )

    forward = get_inspection_history("p1", _event_rows(), matches)
    reversed_rows = get_inspection_history("p1", _event_rows(), matches.iloc[::-1])

    assert forward["status"] == reversed_rows["status"] == "uncertain"
    assert forward["inspections"] == reversed_rows["inspections"] == []
    json.dumps(forward, allow_nan=False)


def test_event_uses_known_closure_value_when_another_violation_row_omits_it():
    inspections = _event_rows()
    inspections.loc[0, "inspection_closed_business"] = "Yes"
    inspections.loc[1, "inspection_closed_business"] = pd.NA

    forward = get_latest_inspection("p1", inspections, _confirmed_match())
    reversed_rows = get_latest_inspection(
        "p1", inspections.iloc[::-1], _confirmed_match()
    )

    assert forward["latest_inspection"]["inspection_closed_business"] == "Yes"
    assert reversed_rows["latest_inspection"]["inspection_closed_business"] == "Yes"
    json.dumps(forward, allow_nan=False)
    json.dumps(reversed_rows, allow_nan=False)


def test_different_known_closure_values_still_withhold_the_event():
    inspections = _event_rows()
    inspections.loc[0, "inspection_closed_business"] = "Yes"
    inspections.loc[1, "inspection_closed_business"] = "No"

    history = get_inspection_history("p1", inspections, _confirmed_match())

    assert history["status"] == "unavailable"
    assert history["inspections"] == []
    assert "conflicting source details" in history["message"]


def test_placeholder_rows_do_not_count_as_violations_or_hide_results():
    for outcome in ("Satisfactory", "Complete", "Unsatisfactory"):
        rows = _event_rows((outcome, outcome))
        rows["violation_type"] = None
        rows["violation_description"] = " "
        rows["violation_points"] = [0.0, None]

        def latest():
            return get_latest_inspection("p1", rows, _confirmed_match())["latest_inspection"]

        assert latest()["inspection_result"] == outcome
        assert latest()["violations"] == []
        rows.loc[0, "violation_description"] = "Observed at visit"
        assert len(latest()["violations"]) == 1
        rows.loc[1, "violation_points"] = 5.0
        assert len(latest()["violations"]) == 2
