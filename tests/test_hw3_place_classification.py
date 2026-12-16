"""HW3 tests for the place classification rules."""

import pytest

from SeattleAsianLife.models import DataLoadError
from SeattleAsianLife.place_classification import classify_destination


@pytest.fixture
def candidate():
    return {
        "name": "SYNTHETIC: Campus Noodle Shop",
        "category": "restaurant",
        "cuisine": "japanese",
        "source_id": "osm:node/7",
        "osm_tags": {},
    }


def test_hw3_smoke_classify_destination_runs(candidate):
    """
    author: Yan15T
    reviewer: EvanFan1213
    category: smoke test
    """
    classify_destination(candidate)


def test_hw3_smoke_japanese_restaurant_is_confirmed(candidate):
    """
    author: Yan15T
    reviewer: EvanFan1213
    category: smoke test
    """
    result = classify_destination(candidate)

    assert result["status"] == "confirmed"
    assert result["category"] == "restaurant"
    assert result["reason"] == "asian_cuisine_tag"
    assert result["evidence"] == ["cuisine=japanese"]


def test_hw3_one_shot_disused_place_is_rejected(candidate):
    """
    author: Yan15T
    reviewer: EvanFan1213
    category: one-shot test
    """
    # A disused place should be rejected even if its cuisine tag matches.
    candidate["osm_tags"] = {"disused": "yes"}

    result = classify_destination(candidate)

    assert result["status"] == "rejected"
    assert result["reason"] == "explicitly_inactive"
    assert result["evidence"] == ["disused/abandoned=yes"]


def test_hw3_edge_malformed_osm_tags_raise_data_load_error(candidate):
    """
    author: Yan15T
    reviewer: EvanFan1213
    category: edge test
    """
    # Simulate malformed OSM tag data.
    candidate["osm_tags"] = "{invalid json"

    with pytest.raises(DataLoadError, match="Invalid serialized OSM tags"):
        classify_destination(candidate)


@pytest.mark.parametrize(
    ("cuisine", "expected_status", "expected_reason", "expected_evidence"),
    [
        ("chinese", "confirmed", "asian_cuisine_tag", ["cuisine=chinese"]),
        ("italian", "rejected", "explicit_unrelated_cuisine", ["cuisine=italian"]),
        # "Noodle" alone is not enough evidence to confirm the cuisine.
        ("noodle", "uncertain", "ambiguous_cuisine", ["cuisine=noodle"]),
        (None, "uncertain", "missing_asian_evidence", []),
    ],
)
def test_hw3_pattern_cuisine_evidence_controls_classification(
    candidate, cuisine, expected_status, expected_reason, expected_evidence
):
    """
    author: Yan15T
    reviewer: EvanFan1213
    category: pattern test
    """
    candidate["cuisine"] = cuisine

    result = classify_destination(candidate)

    assert result["status"] == expected_status
    assert result["reason"] == expected_reason
    assert result["evidence"] == expected_evidence
    assert result["category"] == "restaurant"
