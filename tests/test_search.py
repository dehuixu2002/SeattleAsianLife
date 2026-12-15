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


def test_multivalued_semicolon_cuisine_token_matching(places):
    extra_rows = pd.DataFrame(
        [
            {
                "place_id": "sal_osm_node_910001",
                "name": "mike's noodle house",
                "category": "restaurant",
                "cuisine": "chinese;noodles",
                "address": "418 8th ave s",
                "city": "seattle",
                "zip_code": "98104",
                "latitude": 47.6580,
                "longitude": -122.3130,
                "price": 14.0,
                "website": None,
                "opening_hours": None,
                "source": "OpenStreetMap",
                "source_id": "osm:node/910001",
                "updated_at": None,
            },
            {
                "place_id": "sal_osm_node_910002",
                "name": "kyoto sushi bar",
                "category": "restaurant",
                "cuisine": " Japanese ; ; Sushi ",
                "address": "4200 university way ne",
                "city": "seattle",
                "zip_code": "98105",
                "latitude": 47.6582,
                "longitude": -122.3132,
                "price": 19.0,
                "website": None,
                "opening_hours": None,
                "source": "OpenStreetMap",
                "source_id": "osm:node/910002",
                "updated_at": None,
            },
            {
                "place_id": "sal_osm_node_910003",
                "name": "saigon bake shop",
                "category": "cafe",
                "cuisine": "vietnamese;bakery; dim  sum ",
                "address": "4300 university way ne",
                "city": "seattle",
                "zip_code": "98105",
                "latitude": 47.6590,
                "longitude": -122.3135,
                "price": 12.0,
                "website": None,
                "opening_hours": None,
                "source": "OpenStreetMap",
                "source_id": "osm:node/910003",
                "updated_at": None,
            },
            {
                "place_id": "sal_osm_node_910004",
                "name": "fusion and blank tokens",
                "category": "restaurant",
                "cuisine": "chinese_bakery;indo-chinese;thai_fusion",
                "address": "4400 university way ne",
                "city": "seattle",
                "zip_code": "98105",
                "latitude": 47.6595,
                "longitude": -122.3136,
                "price": 16.0,
                "website": None,
                "opening_hours": None,
                "source": "OpenStreetMap",
                "source_id": "osm:node/910004",
                "updated_at": None,
            },
            {
                "place_id": "sal_osm_node_910005",
                "name": "empty token shop",
                "category": "cafe",
                "cuisine": " ; ; ",
                "address": "4500 university way ne",
                "city": "seattle",
                "zip_code": "98105",
                "latitude": 47.6598,
                "longitude": -122.3138,
                "price": 8.0,
                "website": None,
                "opening_hours": None,
                "source": "OpenStreetMap",
                "source_id": "osm:node/910005",
                "updated_at": None,
            },
        ],
        dtype=object,
    ).astype(PLACES_DTYPES)
    extended = pd.concat([places, extra_rows], ignore_index=True)

    # Single-valued fixture + semicolon-valued Mike's Noodle House both match "chinese"
    chinese_res = search_places(extended, cuisine="chinese")
    chinese_ids = {row["place_id"] for row in chinese_res["places"]}
    assert "sal_osm_node_900001" in chinese_ids
    assert "sal_osm_node_910001" in chinese_ids
    assert "sal_osm_node_910004" not in chinese_ids
    mikes = next(row for row in chinese_res["places"] if row["place_id"] == "sal_osm_node_910001")
    assert mikes["cuisine"] == "chinese;noodles"

    # Secondary token, whitespace, and case normalization
    assert [r["place_id"] for r in search_places(extended, cuisine="sushi")["places"]] == [
        "sal_osm_node_910002",
    ]
    assert [r["place_id"] for r in search_places(extended, cuisine="  Dim   Sum ")["places"]] == [
        "sal_osm_node_910003",
    ]

    # Exact complete tokens only: substrings and non-token delimiters do not match
    for non_matching_query in ("chi", "noodle", "thai", "", "   ", "chinese;noodles"):
        assert search_places(extra_rows, cuisine=non_matching_query)["status"] == "empty"

    # Null / empty-token rows stay safely excluded, and combined filters work cleanly
    combined = search_places(
        extended,
        category="restaurant",
        cuisine="chinese",
        max_price=15.0,
        origin=ORIGIN,
        max_distance_m=100.0,
    )
    assert [r["place_id"] for r in combined["places"]] == [
        "sal_osm_node_900001",
        "sal_osm_node_910001",
    ]
    json.dumps(combined, allow_nan=False)


@pytest.fixture
def cuisine_places(places):
    tokens = {
        "single": "sushi",
        "multiple": "japanese;sushi",
        "prefix": "japanese;sushi_bar",
        "suffix": "japanese;vegan_sushi",
        "canonical_dim_sum": "chinese;dim_sum",
        "literal_dim_sum": "chinese;dim sum",
    }
    template = places.iloc[0].to_dict()
    return pd.DataFrame([
        {**template, "place_id": place_id, "cuisine": value}
        for place_id, value in tokens.items()
    ]).astype(PLACES_DTYPES)


def test_sushi_matches_one_complete_token_in_single_and_multi_value_rows(cuisine_places):
    result = search_places(cuisine_places, cuisine="  ＳＵＳＨＩ  ", category="restaurant",
                           max_price=20)
    assert [place["place_id"] for place in result["places"]] == ["single", "multiple"]


@pytest.mark.parametrize("cuisine", ["sushi;japanese", "sushi,japanese", "sushi japanese"])
def test_delimited_or_multiword_cuisine_queries_remain_one_literal_token(cuisine_places, cuisine):
    assert search_places(cuisine_places, cuisine=cuisine)["status"] == "empty"


def test_cuisine_list_is_still_an_invalid_query(cuisine_places):
    assert search_places(cuisine_places, cuisine=["sushi", "japanese"])["status"] == "error"


@pytest.mark.parametrize(("query", "place_id"), [
    ("dim_sum", "canonical_dim_sum"),
    (" Dim   sum ", "literal_dim_sum"),
])
def test_dim_sum_spellings_are_distinct_tokens_in_python(cuisine_places, query, place_id):
    result = search_places(cuisine_places, cuisine=query)
    assert [place["place_id"] for place in result["places"]] == [place_id]


def test_keyword_search_matches_folded_apostrophes_spaces_and_vietnamese_accents(places):
    template = places.iloc[0].to_dict()
    frame = pd.DataFrame([
        {**template, "place_id": "p_lam", "name": "lam's seafood market"},
        {**template, "place_id": "p_hau", "name": "hau hau market"},
        {**template, "place_id": "p_pho", "name": "phở bắc"},
    ]).astype(PLACES_DTYPES)
    assert [p["place_id"] for p in search_places(frame, keyword="lams")["places"]] == ["p_lam"]
    assert [p["place_id"] for p in search_places(frame, keyword="hauhau")["places"]] == ["p_hau"]
    assert [p["place_id"] for p in search_places(frame, keyword="pho")["places"]] == ["p_pho"]
    assert search_places(frame, keyword=".*")["status"] == "empty"
