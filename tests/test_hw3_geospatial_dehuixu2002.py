"""HW3 contract tests for geospatial distance and nearby-facility queries."""

import pandas as pd
import pytest

from SeattleAsianLife.geospatial import calculate_distance, find_nearby_facilities
from SeattleAsianLife.models import DISTANCE_CAVEAT, DISTANCE_UNIT

ORIGIN = (47.6578, -122.3131)


@pytest.fixture
def sample_facilities() -> pd.DataFrame:
    # Keep rows intentionally out of distance order so sorting is actually exercised.
    return pd.DataFrame(
        [
            {
                "facility_id": "fac_rail_far",
                "facility_type": "light_rail_station",
                "name": "U District Station",
                "latitude": 47.6614,
                "longitude": -122.3131,
                "source": "sound_transit",
                "source_id": "st_1",
            },
            {
                "facility_id": "fac_bike_near",
                "facility_type": "bicycle_rack",
                "name": "Campus Bike Rack",
                "latitude": 47.6583,
                "longitude": -122.3132,
                "source": "sdot",
                "source_id": "sdot_1",
            },
            {
                "facility_id": "fac_bus_mid",
                "facility_type": "bus_stop",
                "name": "15th Ave NE Stop",
                "latitude": 47.6595,
                "longitude": -122.3131,
                "source": "king_county_metro",
                "source_id": "kcm_1",
            },
        ]
    )


def test_hw3_smoke_find_nearby_facilities(sample_facilities: pd.DataFrame) -> None:
    """
    author: dehuixu2002
    reviewer: xinyz62
    category: smoke test
    """
    result = find_nearby_facilities(ORIGIN, sample_facilities, radius_m=1000.0)

    assert result["status"] == "available"
    assert result["distance_unit"] == DISTANCE_UNIT
    assert result["distance_caveat"] == DISTANCE_CAVEAT
    assert len(result["facilities"]) == 3


def test_hw3_one_shot_type_filter_and_sort_order(sample_facilities: pd.DataFrame) -> None:
    """
    author: dehuixu2002
    reviewer: xinyz62
    category: one-shot test
    """
    result = find_nearby_facilities(
        ORIGIN,
        sample_facilities,
        radius_m=1000.0,
        facility_type=("bus_stop", "light_rail_station"),
    )

    assert result["status"] == "available"
    assert result["facility_type"] == ("bus_stop", "light_rail_station")
    # Bike rack should be filtered out, and transit stops sorted nearest first.
    assert [row["facility_id"] for row in result["facilities"]] == [
        "fac_bus_mid",
        "fac_rail_far",
    ]
    expected_bus_dist = calculate_distance(ORIGIN, (47.6595, -122.3131))
    assert result["facilities"][0]["distance_m"] == pytest.approx(expected_bus_dist)


def test_hw3_edge_unavailable_and_schema_errors(sample_facilities: pd.DataFrame) -> None:
    """
    author: dehuixu2002
    reviewer: xinyz62
    category: edge test
    """
    unloaded = find_nearby_facilities(ORIGIN, None, radius_m=500.0)
    assert unloaded["status"] == "unavailable"
    assert unloaded["facilities"] == []

    missing_col_df = sample_facilities.drop(columns=["source_id"])
    schema_err = find_nearby_facilities(ORIGIN, missing_col_df, radius_m=500.0)
    assert schema_err["status"] == "error"

    bad_type = find_nearby_facilities(
        ORIGIN, sample_facilities, radius_m=500.0, facility_type="subway"
    )
    assert bad_type["status"] == "error"


def test_hw3_edge_all_dirty_rows_return_unavailable(sample_facilities: pd.DataFrame) -> None:
    """
    author: dehuixu2002
    reviewer: xinyz62
    category: edge test
    """
    dirty = sample_facilities.copy()
    dirty["name"] = ""
    dirty.loc[0, "latitude"] = 95.0

    # All rows fail identity/coord checks, so status should be unavailable rather than empty.
    result = find_nearby_facilities(ORIGIN, dirty, radius_m=1000.0)
    assert result["status"] == "unavailable"
    assert result["facilities"] == []


@pytest.mark.parametrize(
    ("small_radius_m", "large_radius_m"),
    [
        (0.0, 100.0),
        (100.0, 300.0),
        (300.0, 1000.0),
    ],
)
def test_hw3_pattern_larger_radius_is_monotone_superset(
    sample_facilities: pd.DataFrame,
    small_radius_m: float,
    large_radius_m: float,
) -> None:
    """
    author: dehuixu2002
    reviewer: xinyz62
    category: pattern test
    """
    small_res = find_nearby_facilities(ORIGIN, sample_facilities, radius_m=small_radius_m)
    large_res = find_nearby_facilities(ORIGIN, sample_facilities, radius_m=large_radius_m)

    small_ids = {row["facility_id"] for row in small_res["facilities"]}
    large_ids = {row["facility_id"] for row in large_res["facilities"]}

    assert small_ids.issubset(large_ids)
    assert len(small_res["facilities"]) <= len(large_res["facilities"])
    assert all(row["distance_m"] <= small_radius_m for row in small_res["facilities"])
    assert all(row["distance_m"] <= large_radius_m for row in large_res["facilities"])
