"""HW3 tests for the latest food inspection summary."""

from pathlib import Path

import pandas as pd
import pytest

from SeattleAsianLife.inspections import get_latest_inspection

FIXTURES = Path(__file__).parent / "fixtures"
NOODLE_HOUSE = "sal_osm_node_900001"
MATCHA_CAFE = "sal_osm_node_900002"


@pytest.fixture
def inspection_data():
    inspections = pd.read_csv(FIXTURES / "sample_inspections_clean.csv")
    matches = pd.read_csv(FIXTURES / "sample_matches.csv", dtype="string")
    return inspections, matches


def test_hw3_inspection_smoke_returns_available_summary(inspection_data):
    """
    author: EvanFan1213
    reviewer: Yan15T
    category: smoke test
    """
    inspections, matches = inspection_data

    summary = get_latest_inspection(NOODLE_HOUSE, inspections, matches)

    assert summary["status"] == "available"
    assert summary["latest_inspection"] is not None


def test_hw3_inspection_one_shot_returns_matcha_cafe_event(inspection_data):
    """
    author: EvanFan1213
    reviewer: Yan15T
    category: one-shot test
    """
    inspections, matches = inspection_data

    event = get_latest_inspection(MATCHA_CAFE, inspections, matches)["latest_inspection"]

    assert event["inspection_id"] == "PFE-SYN-1002__PFE-SER-2026-02"
    assert event["inspection_date"] == "2026-05-19"
    assert event["inspection_result"] == "Satisfactory"


def test_hw3_inspection_edge_confirmed_match_without_records(inspection_data):
    """
    author: EvanFan1213
    reviewer: Yan15T
    category: edge test
    """
    inspections, matches = inspection_data
    other_inspections = inspections.loc[inspections["establishment_id"] != "PFE-SYN-1002"]

    summary = get_latest_inspection(MATCHA_CAFE, other_inspections, matches)

    assert summary["match_status"] == "confirmed"
    assert summary["status"] == "unavailable"
    assert summary["latest_inspection"] is None


@pytest.mark.parametrize("ascending", [True, False], ids=["oldest-first", "newest-first"])
def test_hw3_inspection_pattern_latest_ignores_row_order(inspection_data, ascending):
    """
    author: EvanFan1213
    reviewer: Yan15T
    category: pattern test
    """
    inspections, matches = inspection_data
    inspections = inspections.sort_values("inspection_date", ascending=ascending)

    event = get_latest_inspection(NOODLE_HOUSE, inspections, matches)["latest_inspection"]

    assert event["inspection_date"] == "2026-08-14"
