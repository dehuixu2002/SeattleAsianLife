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
