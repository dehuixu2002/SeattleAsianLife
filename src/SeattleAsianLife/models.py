"""Shared schema constants, data contracts, and lightweight validators for SeattleAsianLife.

This module defines the interface boundaries, canonical Pandas dtypes, distance unit
conventions, and TypedDict contracts shared across parallel development workstreams
without implementing full business logic.
"""

from __future__ import annotations

import math
from typing import Any, Iterable, Literal, TypedDict

import pandas as pd


class DataLoadError(Exception):
    """Raised when a place, inspection, or facility source fails to load or validate."""


# Canonical internal distance unit and presentation conversion constants.
DISTANCE_UNIT: Literal["meters"] = "meters"
METERS_PER_KM: float = 1000.0
METERS_PER_MILE: float = 1609.344
EARTH_RADIUS_M: float = 6371000.0

INSPECTION_DISCLAIMER: str = (
    "Historical inspection records reflect conditions observed on the recorded "
    "inspection date and do not guarantee current food safety."
)
DISTANCE_CAVEAT: str = (
    "Distances are straight-line geographic distances in meters, not actual "
    "walking, cycling, or driving route distances or travel times."
)

MATCH_STATUSES: tuple[str, ...] = ("confirmed", "uncertain", "unmatched")
MatchStatus = Literal["confirmed", "uncertain", "unmatched"]

InspectionStatus = Literal["available", "unavailable", "uncertain", "error"]
AccessibilityStatus = Literal[
    "available",
    "empty",
    "invalid_coordinates",
    "unavailable",
    "error",
]
CategoryAvailabilityStatus = Literal[
    "available",
    "empty",
    "not_loaded",
    "error",
]
SearchStatus = Literal["results", "empty", "invalid_origin", "error"]

PLACE_CATEGORIES: tuple[str, ...] = (
    "restaurant",
    "cafe",
    "grocery",
    "cultural",
    "other",
)
PlaceCategory = Literal["restaurant", "cafe", "grocery", "cultural", "other"]

FACILITY_TYPES: tuple[str, ...] = (
    "bus_stop",
    "light_rail_station",
    "bicycle_rack",
    "car_parking_lot",
    "parking_garage",
    "street_parking",
)
FacilityType = Literal[
    "bus_stop",
    "light_rail_station",
    "bicycle_rack",
    "car_parking_lot",
    "parking_garage",
    "street_parking",
]

PARKING_V2_FACILITY_TYPES: tuple[str, ...] = (
    *FACILITY_TYPES,
    "offstreet_parking_unknown",
)
ProposedFacilityType = Literal[
    "bus_stop",
    "light_rail_station",
    "bicycle_rack",
    "car_parking_lot",
    "parking_garage",
    "street_parking",
    "offstreet_parking_unknown",
]

PARKING_ACCESS_STATUSES: tuple[str, ...] = (
    "public",
    "permissive",
    "customers",
    "permit",
    "private",
    "prohibited",
    "unknown",
)
ParkingAccessStatus = Literal[
    "public",
    "permissive",
    "customers",
    "permit",
    "private",
    "prohibited",
    "unknown",
]

PARKING_VERIFICATION_STATUSES: tuple[str, ...] = (
    "source_verified",
    "cross_source_matched",
    "manually_verified",
    "unverified",
    "conflict_flagged",
)
ParkingVerificationStatus = Literal[
    "source_verified",
    "cross_source_matched",
    "manually_verified",
    "unverified",
    "conflict_flagged",
]

PARKING_PRICING_STATUSES: tuple[str, ...] = (
    "paid",
    "free",
    "free_with_validation",
    "unknown",
)
ParkingPricingStatus = Literal["paid", "free", "free_with_validation", "unknown"]

TRANSPORTATION_MODES: tuple[str, ...] = (
    "walking",
    "cycling",
    "transit",
    "driving",
)
TransportationMode = Literal["walking", "cycling", "transit", "driving"]

# Canonical column order for normalized DataFrames exchanged between components.
PLACES_COLUMNS: tuple[str, ...] = (
    "place_id",
    "name",
    "category",
    "cuisine",
    "address",
    "city",
    "zip_code",
    "latitude",
    "longitude",
    "price",
    "website",
    "opening_hours",
    "source",
    "source_id",
    "updated_at",
)

PLACES_REQUIRED_RAW_COLUMNS: tuple[str, ...] = (
    "name",
    "category",
    "source",
    "source_id",
)

PLACES_DTYPES: dict[str, str] = {
    "place_id": "string",
    "name": "string",
    "category": "string",
    "cuisine": "string",
    "address": "string",
    "city": "string",
    "zip_code": "string",
    "latitude": "Float64",
    "longitude": "Float64",
    "price": "Float64",
    "website": "string",
    "opening_hours": "string",
    "source": "string",
    "source_id": "string",
    "updated_at": "string",
}

# Reconciled with verified Public Health - Seattle & King County dataset (r878-4sxa).
KING_COUNTY_RAW_COLUMNS: tuple[str, ...] = (
    "name",
    "program_identifier",
    "inspection_date",
    "classification",
    "address",
    "city",
    "zip_code",
    "inspection_type",
    "inspection_score",
    "inspection_result",
    "inspection_closed_business",
    "seating_range",
    "risk_category",
    "violation_type",
    "violation_description",
    "violation_points",
    "grade",
    "parcel_number",
    "business_id",
    "inspection_serial_num",
)

KING_COUNTY_RAW_DTYPES: dict[str, str] = {
    "name": "string",
    "program_identifier": "string",
    "inspection_date": "string",
    "classification": "string",
    "address": "string",
    "city": "string",
    "zip_code": "string",
    "inspection_type": "string",
    "inspection_score": "Float64",
    "inspection_result": "string",
    "inspection_closed_business": "string",
    "seating_range": "string",
    "risk_category": "string",
    "violation_type": "string",
    "violation_description": "string",
    "violation_points": "Float64",
    "grade": "string",
    "parcel_number": "string",
    "business_id": "string",
    "inspection_serial_num": "string",
}

INSPECTIONS_REQUIRED_RAW_COLUMNS: tuple[str, ...] = (
    "name",
    "inspection_date",
    "address",
    "inspection_result",
    "business_id",
    "inspection_serial_num",
)

INSPECTIONS_COLUMNS: tuple[str, ...] = (
    "inspection_id",
    "establishment_id",
    "inspection_serial_num",
    "business_name",
    "address",
    "city",
    "zip_code",
    "inspection_date",
    "inspection_type",
    "inspection_result",
    "inspection_score",
    "grade",
    "inspection_closed_business",
    "violation_type",
    "violation_description",
    "violation_points",
    "source",
)

INSPECTIONS_DTYPES: dict[str, str] = {
    "inspection_id": "string",
    "establishment_id": "string",
    "inspection_serial_num": "string",
    "business_name": "string",
    "address": "string",
    "city": "string",
    "zip_code": "string",
    "inspection_type": "string",
    "inspection_result": "string",
    "inspection_score": "Float64",
    "grade": "string",
    "inspection_closed_business": "string",
    "violation_type": "string",
    "violation_description": "string",
    "violation_points": "Float64",
    "source": "string",
}

MATCHES_COLUMNS: tuple[str, ...] = (
    "place_id",
    "establishment_id",
    "match_status",
    "match_method",
    "match_score",
)

MATCHES_DTYPES: dict[str, str] = {
    "place_id": "string",
    "establishment_id": "string",
    "match_status": "string",
    "match_method": "string",
    "match_score": "Float64",
}

FACILITIES_REQUIRED_COLUMNS: tuple[str, ...] = (
    "facility_id",
    "facility_type",
    "name",
    "latitude",
    "longitude",
    "source",
    "source_id",
)

FACILITIES_COLUMNS: tuple[str, ...] = (
    "facility_id",
    "facility_type",
    "name",
    "latitude",
    "longitude",
    "address",
    "capacity",
    "parking_rate",
    "operating_hours",
    "restrictions",
    "route_ids",
    "source",
    "source_id",
    "updated_at",
)

FACILITIES_DTYPES: dict[str, str] = {
    "facility_id": "string",
    "facility_type": "string",
    "name": "string",
    "latitude": "Float64",
    "longitude": "Float64",
    "address": "string",
    "capacity": "Int64",
    "parking_rate": "string",
    "operating_hours": "string",
    "restrictions": "string",
    "route_ids": "string",
    "source": "string",
    "source_id": "string",
    "updated_at": "string",
}

PARKING_V2_COLUMNS: tuple[str, ...] = (
    *FACILITIES_COLUMNS,
    "access_status",
    "verification_status",
    "pricing_status",
    "source_provenance",
    "conflict_details",
)

PARKING_V2_DTYPES: dict[str, str] = {
    **FACILITIES_DTYPES,
    "access_status": "string",
    "verification_status": "string",
    "pricing_status": "string",
    "source_provenance": "string",
    "conflict_details": "string",
}


# ---------------------------------------------------------------------------
# TypedDict contracts (Python 3.10 inheritance separates required vs optional)
# ---------------------------------------------------------------------------


class _SourceMetadataRequired(TypedDict):
    source: str
    format: str
    retrieved_at: str
    record_count: int


class SourceMetadata(_SourceMetadataRequired, total=False):
    """Provenance metadata returned alongside raw loaded DataFrames."""

    url: str
    license: str
    attribution: str


class _PlaceRecordRequired(TypedDict):
    place_id: str
    name: str
    category: str
    source: str
    source_id: str


class PlaceRecord(_PlaceRecordRequired, total=False):
    """Normalized place row contract."""

    cuisine: str | None
    address: str | None
    city: str | None
    zip_code: str | None
    latitude: float | None
    longitude: float | None
    price: float | None
    menu_sample: dict[str, str] | None
    website: str | None
    opening_hours: str | None
    updated_at: str | None


class PlaceSearchRecord(PlaceRecord, total=False):
    """Place record returned in search results with optional straight-line distance."""

    distance_m: float | None


class _SearchResultRequired(TypedDict):
    status: SearchStatus
    total_count: int
    places: list[PlaceSearchRecord]
    distance_unit: Literal["meters"]


class SearchResult(_SearchResultRequired, total=False):
    """Structured return contract for search_places."""

    origin: tuple[float, float]
    distance_caveat: str
    message: str


class ViolationRecord(TypedDict):
    """Single official food safety violation attached to an inspection event."""

    violation_type: str | None
    violation_description: str | None
    violation_points: float | None


class _InspectionEventRequired(TypedDict):
    inspection_id: str
    establishment_id: str
    inspection_serial_num: str
    business_name: str
    inspection_date: str
    inspection_result: str
    violations: list[ViolationRecord]
    source: str


class InspectionEvent(_InspectionEventRequired, total=False):
    """Grouped inspection event collapsing multi-violation rows by serial number."""

    address: str | None
    city: str | None
    zip_code: str | None
    inspection_type: str | None
    inspection_score: float | None
    grade: str | None
    inspection_closed_business: str | None


class _InspectionHistoryRequired(TypedDict):
    place_id: str
    status: InspectionStatus
    match_status: MatchStatus
    source: str
    disclaimer: str
    inspections: list[InspectionEvent]


class InspectionHistoryResult(_InspectionHistoryRequired, total=False):
    """Structured return contract for get_inspection_history."""

    establishment_id: str | None
    message: str
    error_detail: str


class _InspectionSummaryRequired(TypedDict):
    place_id: str
    status: InspectionStatus
    match_status: MatchStatus
    source: str
    disclaimer: str
    latest_inspection: InspectionEvent | None


class InspectionSummary(_InspectionSummaryRequired, total=False):
    """Structured return contract for get_latest_inspection."""

    establishment_id: str | None
    message: str
    error_detail: str


class ParkingSourceProvenance(TypedDict, total=False):
    """Per-field multi-source provenance for SDOT and OSM parking records."""

    sdot_object_id: str | None
    sdot_buslic_id: str | None
    osm_id: str | None
    sdot_updated_at: str | None
    osm_updated_at: str | None
    access_conditions: str | None
    price_conditions: str | None
    verification_url: str | None
    verified_at: str | None
    notes: str | None


class _FacilityRecordRequired(TypedDict):
    facility_id: str
    facility_type: FacilityType | ProposedFacilityType
    name: str
    latitude: float
    longitude: float
    source: str
    source_id: str


class FacilityRecord(_FacilityRecordRequired, total=False):
    """Normalized transportation facility row contract."""

    address: str | None
    capacity: int | None
    parking_rate: str | None
    operating_hours: str | None
    restrictions: str | None
    route_ids: str | None
    updated_at: str | None
    access_status: ParkingAccessStatus | None
    verification_status: ParkingVerificationStatus | None
    pricing_status: ParkingPricingStatus | None
    source_provenance: ParkingSourceProvenance | None
    conflict_details: dict[str, Any] | None


class _NearbyFacilityRequired(_FacilityRecordRequired):
    distance_m: float


class NearbyFacilityRecord(_NearbyFacilityRequired, total=False):
    """Transportation facility enriched with straight-line distance in meters."""

    address: str | None
    capacity: int | None
    parking_rate: str | None
    operating_hours: str | None
    restrictions: str | None
    route_ids: str | None
    updated_at: str | None
    access_status: ParkingAccessStatus | None
    verification_status: ParkingVerificationStatus | None
    pricing_status: ParkingPricingStatus | None
    source_provenance: ParkingSourceProvenance | None
    conflict_details: dict[str, Any] | None


class _NearbyFacilitiesResultRequired(TypedDict):
    destination: tuple[float, float] | None
    radius_m: float | None
    distance_unit: Literal["meters"]
    status: AccessibilityStatus
    facilities: list[NearbyFacilityRecord]


class NearbyFacilitiesResult(_NearbyFacilitiesResultRequired, total=False):
    """Structured return contract for nearby facility queries."""

    facility_type: FacilityType | tuple[FacilityType, ...] | None
    distance_caveat: str
    message: str


class _CategoryAvailabilityRequired(TypedDict):
    status: CategoryAvailabilityStatus
    record_count: int
    nearby_count: int


class CategoryAvailability(_CategoryAvailabilityRequired, total=False):
    """Per-category snapshot load and proximity availability status."""

    message: str


class _AccessibilitySummaryRequired(TypedDict):
    place_id: str
    status: AccessibilityStatus
    radius_m: float | None
    distance_unit: Literal["meters"]
    distance_caveat: str
    transit_stops: list[NearbyFacilityRecord]
    bicycle_parking: list[NearbyFacilityRecord]
    car_parking: list[NearbyFacilityRecord]


class AccessibilitySummary(_AccessibilitySummaryRequired, total=False):
    """Structured return contract for get_destination_accessibility."""

    destination: tuple[float, float] | None
    mode: TransportationMode | None
    message: str
    source_availability: dict[str, CategoryAvailability]


class _PlaceDetailSummaryRequired(TypedDict):
    place: PlaceSearchRecord
    inspection_summary: InspectionSummary
    accessibility_summary: AccessibilitySummary
    missing_fields: list[str]


class PlaceDetailSummary(_PlaceDetailSummaryRequired, total=False):
    """Structured UI view-model contract for build_place_summary."""

    map_url: str | None
    directions_url: str | None


# ---------------------------------------------------------------------------
# Lightweight shared contract validation utilities
# ---------------------------------------------------------------------------


def validate_coordinates(lat: Any, lon: Any) -> bool:
    """Return True if lat and lon are finite WGS84 decimal degrees in valid bounds."""
    if isinstance(lat, bool) or isinstance(lon, bool):
        return False
    if lat is None or lon is None or pd.isna(lat) or pd.isna(lon):
        return False
    try:
        lat_val = float(lat)
        lon_val = float(lon)
    except (TypeError, ValueError):
        return False
    if not (math.isfinite(lat_val) and math.isfinite(lon_val)):
        return False
    return -90.0 <= lat_val <= 90.0 and -180.0 <= lon_val <= 180.0


def validate_required_columns(
    df: pd.DataFrame,
    required_columns: Iterable[str],
    dataset_name: str = "dataset",
) -> None:
    """Raise DataLoadError if any required column is absent from df."""
    missing = [col for col in required_columns if col not in df.columns]
    if missing:
        missing_str = ", ".join(missing)
        raise DataLoadError(f"{dataset_name} missing required column(s): {missing_str}")
