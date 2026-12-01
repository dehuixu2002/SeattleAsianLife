"""Verify filter combinations, missing values and distance sorting offline."""

import json
from pathlib import Path

import pandas as pd
import pytest

from SeattleAsianLife.geospatial import calculate_distance
from SeattleAsianLife.models import PLACES_DTYPES, PlaceSearchRecord
from SeattleAsianLife.search import search_places

FIXTURES = Path(__file__).parent / "fixtures"
ORIGIN = (47.6578, -122.3131)


@pytest.fixture
def places():
    return pd.read_csv(FIXTURES / "sample_places_clean.csv", dtype=PLACES_DTYPES)


def test_literal_keywords_and_casefolded_category_cuisine(places):
    assert search_places(places, "NOODLE hOuse")["total_count"] == 1
    assert search_places(places, "4120 university")["total_count"] == 1
    assert search_places(places, keyword=".*")["status"] == "empty"
    result = search_places(places, keyword="pavilion", category=" CULTURAL ", cuisine="Chinese")
    place, = result["places"]
    assert PlaceSearchRecord.__required_keys__ <= place.keys()
    assert place["price"] is None and place["latitude"] is None
    assert search_places(places, category="grocery")["total_count"] == 1
    assert search_places(places, category="cafe")["total_count"] == 1


def test_budget_fixture_and_inclusive_price(places):
    case = json.loads((FIXTURES / "expected_outputs.json").read_text())[
        "search_places_chinese_under_20"
    ]
    result = search_places(places, **case["query"])
    expected = case["expected_result"]
    assert result["status"] == expected["status"]
    assert result["total_count"] == expected["total_count"]
    assert [row["place_id"] for row in result["places"]] == expected["place_ids"]
    assert search_places(places, keyword="Chinese", max_price=15)["total_count"] == 1


def test_radius_boundary_stable_order_and_input_preservation(places):
    places = places.iloc[::-1].copy()
    duplicate = places.loc[[0]].assign(place_id="second-at-origin")
    places = pd.concat([places, duplicate])
    original = places.copy(deep=True)
    radius = calculate_distance(ORIGIN, (47.6596, -122.3131))
    result = search_places(
        places, category="restaurant", cuisine="chinese", max_price=18,
        origin=ORIGIN, max_distance_m=radius,
    )
    assert [item["place_id"] for item in result["places"]] == [
        "sal_osm_node_900001", "second-at-origin", "sal_osm_node_900005",
    ]
    assert [item["distance_m"] for item in result["places"]] == [0.0, 0.0, radius]
    assert search_places(places, origin=ORIGIN)["places"][-1]["distance_m"] is None
    assert search_places(places, origin=ORIGIN, max_distance_m=0)["total_count"] == 2
    pd.testing.assert_frame_equal(places, original)


@pytest.mark.parametrize("filters", [
    {"max_price": -1}, {"max_price": float("inf")}, {"max_price": True},
    {"max_distance_m": 50}, {"max_distance_m": -2, "origin": ORIGIN},
    {"category": "museum"}, {"keyword": []}, {"cuisine": 3},
])
def test_invalid_filters(places, filters):
    assert search_places(places, **filters)["status"] == "error"


def test_empty_and_invalid_origin(places):
    assert search_places(places.iloc[:0])["status"] == "empty"
    assert search_places(places, keyword="asdjka")["status"] == "empty"
    assert search_places(places, origin=(47, -181))["status"] == "invalid_origin"
    assert search_places(places.drop(columns="source"))["status"] == "error"
