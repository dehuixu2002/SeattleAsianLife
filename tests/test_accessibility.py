"""Check transportation queries against the shared fixture contracts."""

import json
from pathlib import Path

import pandas as pd
import pytest

from SeattleAsianLife.accessibility import (
    get_destination_accessibility,
    get_nearby_bicycle_parking,
    get_nearby_car_parking,
    get_nearby_transit_stops,
)
from SeattleAsianLife.models import FACILITIES_DTYPES, AccessibilitySummary

FIXTURES = Path(__file__).parent / "fixtures"
ORIGIN = (47.6578, -122.3131)


@pytest.fixture
def facilities():
    return pd.read_csv(FIXTURES / "sample_facilities.csv", dtype=FACILITIES_DTYPES)


def test_shared_accessibility_cases(facilities):
    cases = json.loads((FIXTURES / "expected_outputs.json").read_text())
    for name in ("available", "empty", "invalid_coords"):
        case = cases[f"get_destination_accessibility_{name}"]
        summary = get_destination_accessibility(
            case["place_id"], tuple(case["destination"]), facilities, radius_m=case["radius_m"],
        )
        expected = case["expected_result"]
        assert AccessibilitySummary.__required_keys__ <= summary.keys()
        assert summary["status"] == expected["status"]
        if name == "available":
            assert summary["distance_unit"] == expected["distance_unit"]
            for key in ("transit_stops", "bicycle_parking", "car_parking"):
                id_key = key.removesuffix("s") + "_ids_sorted"
                assert [f["facility_id"] for f in summary[key]] == expected[id_key]
                for facility in summary[key]:
                    distance = expected["expected_distances_m_approx"][facility["facility_id"]]
                    assert facility["distance_m"] == pytest.approx(distance, abs=0.02)
        else:
            assert all(not summary[k] for k in ("transit_stops", "bicycle_parking", "car_parking"))


def test_all_six_types_metadata_and_radius(facilities):
    transit = get_nearby_transit_stops(ORIGIN, facilities)
    assert [f["facility_type"] for f in transit["facilities"]] == ["bus_stop", "light_rail_station"]
    bike = get_nearby_bicycle_parking(ORIGIN, facilities)["facilities"][0]
    assert bike["facility_type"] == "bicycle_rack"
    assert bike["capacity"] == 8 and bike["parking_rate"] is None
    boundary = get_nearby_bicycle_parking(ORIGIN, facilities, bike["distance_m"])
    assert boundary["facilities"] == [bike]
    lots = get_nearby_car_parking(ORIGIN, facilities, 10_000)["facilities"]
    assert {f["facility_type"] for f in lots} == {
        "car_parking_lot", "parking_garage", "street_parking",
    }
    assert lots[0]["parking_rate"] == "$4.00/hr"
    assert next(f for f in lots if f["facility_type"] == "street_parking")["restrictions"] == (
        "2-hr limit Mo-Sa 08:00-18:00"
    )


def test_modes_and_data_availability(facilities):
    summary = get_destination_accessibility("place", ORIGIN, facilities, mode="cycling")
    assert len(summary["bicycle_parking"]) == 1
    assert not summary["car_parking"] and not summary["transit_stops"]
    assert "static" in summary["message"].lower()
    assert get_destination_accessibility("place", ORIGIN, None)["status"] == "unavailable"
    assert get_destination_accessibility("place", ORIGIN, facilities.iloc[:0])["status"] == "empty"
    assert get_destination_accessibility("place", ORIGIN, facilities, mode="fly")["status"] == (
        "error"
    )
    broken = facilities.assign(latitude=pd.NA, facility_type=pd.NA)
    assert get_destination_accessibility("place", ORIGIN, broken)["status"] == "unavailable"
    assert get_nearby_transit_stops(ORIGIN, None)["status"] == "unavailable"


@pytest.mark.parametrize("bad_coords", [(91, 0), (pd.NA, -122.3), (None, -122.3)])
@pytest.mark.parametrize("bad_radius", [float("nan"), float("inf"), -10.0])
def test_accessibility_error_responses_strict_json_serializable(facilities, bad_coords, bad_radius):
    summary = get_destination_accessibility("place", bad_coords, facilities, radius_m=bad_radius)
    assert summary["status"] == "invalid_coordinates"
    assert summary["destination"] is None and summary["radius_m"] is None
    serialized = json.loads(json.dumps(summary, allow_nan=False))
    assert serialized["radius_m"] is None


def test_accessibility_valid_and_nan_radius_strict_json_serializable(facilities):
    valid = get_destination_accessibility("place", ORIGIN, facilities, radius_m=500.0)
    assert json.loads(json.dumps(valid, allow_nan=False))["status"] == "available"

    nan_radius = get_destination_accessibility("place", ORIGIN, facilities, radius_m=float("nan"))
    assert nan_radius["status"] == "error"
    assert nan_radius["radius_m"] is None
    assert json.loads(json.dumps(nan_radius, allow_nan=False))["status"] == "error"


def test_partial_transportation_source_availability(facilities):
    # Transit-only snapshot distinguishes available transit from unloaded bike and car sources.
    transit_only = facilities[facilities["facility_type"].isin(["bus_stop", "light_rail_station"])]
    partial = get_destination_accessibility("sal_osm_node_900001", ORIGIN, transit_only)
    assert partial["status"] == "available"
    assert partial["source_availability"]["transit"]["status"] == "available"
    assert partial["source_availability"]["bicycle_parking"]["status"] == "not_loaded"
    assert partial["source_availability"]["car_parking"]["status"] == "not_loaded"
    assert json.loads(json.dumps(partial, allow_nan=False))["status"] == "available"

    # Loaded snapshot with 0 nearby facilities vs explicit source error are distinguished cleanly.
    northgate_empty = get_destination_accessibility(
        "sal_osm_node_900007",
        (47.7085, -122.3235),
        transit_only,
        source_statuses={
            "transit": "loaded",
            "bicycle_parking": "not_loaded",
            "car_parking": {"status": "error", "message": "Checksum mismatch"},
        },
    )
    assert northgate_empty["source_availability"]["transit"]["status"] == "empty"
    assert northgate_empty["source_availability"]["bicycle_parking"]["status"] == "not_loaded"
    assert northgate_empty["source_availability"]["car_parking"]["status"] == "error"
    assert "Checksum mismatch" in northgate_empty["source_availability"]["car_parking"]["message"]
