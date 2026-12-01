"""Baseline smoke and contract tests for SeattleAsianLife shared interfaces."""

import json
import math
from pathlib import Path

import pandas as pd
import pytest

import SeattleAsianLife
from SeattleAsianLife import (
    DISTANCE_UNIT,
    FACILITIES_COLUMNS,
    FACILITIES_DTYPES,
    FACILITIES_REQUIRED_COLUMNS,
    FACILITY_TYPES,
    INSPECTIONS_COLUMNS,
    INSPECTIONS_DTYPES,
    INSPECTIONS_REQUIRED_RAW_COLUMNS,
    KING_COUNTY_RAW_COLUMNS,
    KING_COUNTY_RAW_DTYPES,
    MATCH_STATUSES,
    MATCHES_COLUMNS,
    MATCHES_DTYPES,
    METERS_PER_KM,
    METERS_PER_MILE,
    PLACES_COLUMNS,
    PLACES_DTYPES,
    PLACES_REQUIRED_RAW_COLUMNS,
    AccessibilitySummary,
    DataLoadError,
    FacilityRecord,
    InspectionHistoryResult,
    InspectionSummary,
    NearbyFacilitiesResult,
    PlaceDetailSummary,
    PlaceRecord,
    SearchResult,
    SourceMetadata,
    validate_coordinates,
    validate_required_columns,
)

FIXTURES_DIR = Path(__file__).parent / "fixtures"


def test_package_exports_and_distance_constants() -> None:
    """Verify package metadata, distance unit conventions, and column validation."""
    assert isinstance(SeattleAsianLife.__version__, str)
    assert len(SeattleAsianLife.__version__) > 0
    assert DISTANCE_UNIT == "meters"
    assert METERS_PER_KM == 1000.0
    assert METERS_PER_MILE == pytest.approx(1609.344)

    df = pd.DataFrame({"name": ["Test"]})
    with pytest.raises(DataLoadError, match="missing required column"):
        validate_required_columns(df, ["name", "category"], dataset_name="places")


def test_validate_coordinates_rules() -> None:
    """Verify coordinate validator accepts valid bounds and rejects invalid/bool/NaN."""
    assert validate_coordinates(47.6578, -122.3131) is True
    assert validate_coordinates(-90.0, 180.0) is True
    assert validate_coordinates(90.0, -180.0) is True

    assert validate_coordinates(90.1, -122.3) is False
    assert validate_coordinates(47.6, -180.1) is False
    assert validate_coordinates(None, -122.3) is False
    assert validate_coordinates(pd.NA, -122.3) is False
    assert validate_coordinates(float("nan"), -122.3) is False
    assert validate_coordinates(float("inf"), -122.3) is False
    assert validate_coordinates(True, False) is False
    assert validate_coordinates("bad", -122.3) is False


def test_typeddict_required_and_optional_contracts() -> None:
    """Verify TypedDicts separate required from optional fields rather than making all optional."""
    assert PlaceRecord.__required_keys__ == {
        "place_id",
        "name",
        "category",
        "source",
        "source_id",
    }
    assert "price" in PlaceRecord.__optional_keys__
    assert FacilityRecord.__required_keys__ == {
        "facility_id",
        "facility_type",
        "name",
        "latitude",
        "longitude",
        "source",
        "source_id",
    }
    assert "capacity" in FacilityRecord.__optional_keys__
    assert "parking_rate" in FacilityRecord.__optional_keys__

    assert {"status", "total_count", "places", "distance_unit"}.issubset(
        SearchResult.__required_keys__
    )
    assert {"place_id", "status", "match_status", "inspections", "disclaimer"}.issubset(
        InspectionHistoryResult.__required_keys__
    )
    assert {"place_id", "status", "match_status", "latest_inspection", "disclaimer"}.issubset(
        InspectionSummary.__required_keys__
    )
    assert {"destination", "radius_m", "distance_unit", "status", "facilities"}.issubset(
        NearbyFacilitiesResult.__required_keys__
    )
    assert {
        "place_id",
        "status",
        "radius_m",
        "distance_unit",
        "transit_stops",
        "bicycle_parking",
        "car_parking",
    }.issubset(AccessibilitySummary.__required_keys__)
    assert {"place", "inspection_summary", "accessibility_summary", "missing_fields"}.issubset(
        PlaceDetailSummary.__required_keys__
    )
    assert SourceMetadata.__required_keys__ == {
        "source",
        "format",
        "retrieved_at",
        "record_count",
    }


def test_raw_and_clean_inspection_fixtures_preserve_leading_zeros() -> None:
    """Verify raw/clean inspection fixtures preserve string IDs, parcels, and multi-violations."""
    raw_places = pd.read_csv(FIXTURES_DIR / "sample_places_raw.csv", dtype=str)
    raw_inspections = pd.read_csv(
        FIXTURES_DIR / "sample_inspections_raw.csv",
        dtype=KING_COUNTY_RAW_DTYPES,
    )
    clean_inspections = pd.read_csv(
        FIXTURES_DIR / "sample_inspections_clean.csv",
        dtype=INSPECTIONS_DTYPES,
        parse_dates=["inspection_date"],
    )

    assert set(PLACES_REQUIRED_RAW_COLUMNS).issubset(raw_places.columns)
    assert tuple(raw_inspections.columns) == KING_COUNTY_RAW_COLUMNS
    assert set(INSPECTIONS_REQUIRED_RAW_COLUMNS).issubset(raw_inspections.columns)
    assert tuple(clean_inspections.columns) == INSPECTIONS_COLUMNS

    # Leading zeros on parcel_number and zip_code must remain exact strings.
    assert raw_inspections["parcel_number"].iloc[0] == "0000000001"
    assert str(clean_inspections["zip_code"].dtype) == "string"
    assert pd.api.types.is_datetime64_any_dtype(clean_inspections["inspection_date"])

    # Confirm multi-violation rows share one inspection_serial_num and multiple dates exist.
    serial_counts = clean_inspections["inspection_serial_num"].value_counts()
    assert (serial_counts > 1).any()
    assert clean_inspections.loc[
        clean_inspections["establishment_id"] == "PFE-SYN-1001", "inspection_date"
    ].nunique() == 2


def test_places_matches_facilities_and_expected_outputs() -> None:
    """Verify clean fixtures, nullable dtypes, leading zeros, and expected outputs consistency."""
    places_clean = pd.read_csv(FIXTURES_DIR / "sample_places_clean.csv", dtype=PLACES_DTYPES)
    matches = pd.read_csv(FIXTURES_DIR / "sample_matches.csv", dtype=MATCHES_DTYPES)
    facilities = pd.read_csv(FIXTURES_DIR / "sample_facilities.csv", dtype=FACILITIES_DTYPES)
    expected = json.loads((FIXTURES_DIR / "expected_outputs.json").read_text(encoding="utf-8"))

    assert tuple(places_clean.columns) == PLACES_COLUMNS
    assert tuple(matches.columns) == MATCHES_COLUMNS
    assert tuple(facilities.columns) == FACILITIES_COLUMNS

    # Nullable numeric dtypes and missing-value edge cases.
    assert str(places_clean["price"].dtype) == "Float64"
    assert str(facilities["capacity"].dtype) == "Int64"
    assert places_clean["price"].isna().any()
    assert places_clean["latitude"].isna().any()
    assert facilities["parking_rate"].isna().any()
    assert facilities["capacity"].isna().any()

    # Leading zeros preserved in route_ids and required fields non-null in facilities.
    bus_routes = facilities.loc[facilities["facility_type"] == "bus_stop", "route_ids"].iloc[0]
    assert bus_routes.startswith("044")
    assert not facilities[list(FACILITIES_REQUIRED_COLUMNS)].isna().any().any()
    assert facilities["updated_at"].notna().all()

    # All match statuses and facility types represented.
    assert set(matches["match_status"]) == set(MATCH_STATUSES)
    assert set(facilities["facility_type"]) == set(FACILITY_TYPES)

    # Verify expected_outputs.json references valid fixture IDs and matches Haversine math.
    assert set(expected["search_places_chinese_under_20"]["expected_result"]["place_ids"]).issubset(
        set(places_clean["place_id"])
    )
    lat1, lon1 = expected["get_destination_accessibility_available"]["destination"]
    for fid, exp_dist in expected["get_destination_accessibility_available"]["expected_result"][
        "expected_distances_m_approx"
    ].items():
        row = facilities.loc[facilities["facility_id"] == fid].iloc[0]
        p1, p2 = math.radians(lat1), math.radians(float(row["latitude"]))
        dp = math.radians(float(row["latitude"]) - lat1)
        dl = math.radians(float(row["longitude"]) - lon1)
        a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
        actual_dist = 2 * 6371000.0 * math.asin(math.sqrt(a))
        assert actual_dist == pytest.approx(exp_dist, abs=0.05)
