"""Shared schema constants, data contracts, and exceptions for SeattleAsianLife.

This module defines the interface boundaries shared across all parallel
development workstreams without implementing business logic.
"""

from __future__ import annotations

from typing import Literal, TypedDict


class DataLoadError(Exception):
    """Raised when a place, inspection, or facility source fails to load or validate."""


MATCH_STATUSES: tuple[str, ...] = ("confirmed", "uncertain", "unmatched")
MatchStatus = Literal["confirmed", "uncertain", "unmatched"]

PLACE_CATEGORIES: tuple[str, ...] = (
    "restaurant",
    "cafe",
    "grocery",
    "cultural",
    "other",
)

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

TRANSPORTATION_MODES: tuple[str, ...] = (
    "walking",
    "cycling",
    "transit",
    "driving",
)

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

MATCHES_COLUMNS: tuple[str, ...] = (
    "place_id",
    "establishment_id",
    "match_status",
    "match_method",
    "match_score",
)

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


class PlaceRecord(TypedDict, total=False):
    """Typed dictionary representing one normalized place row."""

    place_id: str
    name: str
    category: str
    cuisine: str | None
    address: str | None
    city: str | None
    zip_code: str | None
    latitude: float | None
    longitude: float | None
    price: float | None
    website: str | None
    opening_hours: str | None
    source: str
    source_id: str
    updated_at: str | None


class FacilityRecord(TypedDict, total=False):
    """Typed dictionary representing one normalized transportation facility row."""

    facility_id: str
    facility_type: FacilityType
    name: str
    latitude: float
    longitude: float
    address: str | None
    capacity: int | None
    parking_rate: str | None
    operating_hours: str | None
    restrictions: str | None
    route_ids: str | None
    source: str
    source_id: str
    updated_at: str | None


class InspectionSummary(TypedDict, total=False):
    """Typed dictionary representing grouped inspection output for UI consumption."""

    place_id: str
    status: Literal["available", "unavailable", "uncertain"]
    source: str
    disclaimer: str
    inspections: list[dict[str, object]]
