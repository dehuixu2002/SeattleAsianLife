"""Offline tests for straight-line distances and inclusive facility searches."""

import json
from pathlib import Path

import pandas as pd
import pytest

from SeattleAsianLife.geospatial import calculate_distance, find_nearby_facilities
from SeattleAsianLife.models import DISTANCE_CAVEAT, FACILITIES_DTYPES

ORIGIN = (47.6578, -122.3131)
FIXTURES = Path(__file__).parent / "fixtures"


def test_haversine_reference_distance_and_symmetry():
    other = (47.6583, -122.3132)
    assert calculate_distance(ORIGIN, ORIGIN) == 0
    assert calculate_distance(ORIGIN, other) == pytest.approx(56.10, abs=0.02)
    assert calculate_distance(ORIGIN, other) == pytest.approx(calculate_distance(other, ORIGIN))
    assert calculate_distance((0, 0), (0, 180)) == pytest.approx(20_015_087, abs=1)


@pytest.mark.parametrize("coords", [(91, 0), (0, -181), (None, 0), (0, pd.NA), (True, 0), (1,)])
def test_invalid_coordinates(coords):
    with pytest.raises(ValueError):
        calculate_distance(coords, ORIGIN)


@pytest.mark.parametrize("radius", [-1, float("nan"), float("inf"), float("-inf"), True, "500"])
def test_invalid_radius_returns_error_and_is_json_serializable(radius):
    facilities = pd.read_csv(FIXTURES / "sample_facilities.csv", dtype=FACILITIES_DTYPES)
    response = find_nearby_facilities(ORIGIN, facilities, radius)
    assert response["status"] == "error"
    assert response["radius_m"] is None
    serialized = json.loads(json.dumps(response, allow_nan=False))
    assert serialized["radius_m"] is None


@pytest.mark.parametrize(
    "bad_dest",
    [(91, 0), (float("nan"), -122.3), (pd.NA, -122.3), (None, None), (1,)],
)
def test_invalid_destination_error_response_is_json_serializable(bad_dest):
    facilities = pd.read_csv(FIXTURES / "sample_facilities.csv", dtype=FACILITIES_DTYPES)
    response = find_nearby_facilities(bad_dest, facilities, float("nan"))
    assert response["status"] == "invalid_coordinates"
    assert response["destination"] is None
    assert response["radius_m"] is None
    serialized = json.loads(json.dumps(response, allow_nan=False))
    assert serialized["destination"] is None


def test_inclusive_boundary_sorting_zero_radius_and_no_mutation():
    facilities = pd.read_csv(FIXTURES / "sample_facilities.csv", dtype=FACILITIES_DTYPES)
    facilities.loc[2, ["latitude", "longitude"]] = ORIGIN
    facilities.loc[4, "latitude"] = pd.NA
    original = facilities.copy(deep=True)
    radius = calculate_distance(ORIGIN, (47.6583, -122.3132))
    result = find_nearby_facilities(ORIGIN, facilities, radius)
    assert result["status"] == "available"
    assert result["distance_caveat"] == DISTANCE_CAVEAT
    assert [r["facility_id"] for r in result["facilities"]] == [
        "fac_osm_bike_103", "fac_kcm_stop_101",
    ]
    assert result["facilities"][1]["distance_m"] == radius
    assert result["facilities"][1]["route_ids"] == "044;049;070"
    assert result["facilities"][1]["capacity"] is None
    zero = find_nearby_facilities(ORIGIN, facilities, 0)
    assert [r["distance_m"] for r in zero["facilities"]] == [0.0]
    assert find_nearby_facilities(ORIGIN, facilities.iloc[:0], radius)["status"] == "empty"
    assert find_nearby_facilities((None, 0), facilities, radius)["status"] == "invalid_coordinates"
    pd.testing.assert_frame_equal(facilities, original)
