"""Straight-line geographic distance and facility queries in meters."""

from __future__ import annotations

import math
from numbers import Real
from typing import cast

import pandas as pd

from .models import (
    DISTANCE_CAVEAT,
    DISTANCE_UNIT,
    EARTH_RADIUS_M,
    FACILITIES_COLUMNS,
    FACILITIES_REQUIRED_COLUMNS,
    PARKING_V2_COLUMNS,
    PARKING_V2_FACILITY_TYPES,
    DataLoadError,
    FacilityType,
    NearbyFacilitiesResult,
    NearbyFacilityRecord,
    ProposedFacilityType,
    validate_coordinates,
    validate_required_columns,
)

_V2_PARKING_COLUMNS: tuple[str, ...] = tuple(
    col for col in PARKING_V2_COLUMNS if col not in FACILITIES_COLUMNS
)

__all__ = ["calculate_distance", "find_nearby_facilities", "validate_coordinates"]


def _coordinate_pair(value: object) -> tuple[float, float] | None:
    if not isinstance(value, (tuple, list)) or len(value) != 2:
        return None
    lat, lon = value
    if not pd.api.types.is_scalar(lat) or not pd.api.types.is_scalar(lon):
        return None
    # NumPy booleans can occur in DataFrames and do not subclass bool.
    if pd.api.types.is_bool(lat) or pd.api.types.is_bool(lon):
        return None
    try:
        if validate_coordinates(lat, lon):
            return float(lat), float(lon)
    except OverflowError:
        pass
    return None


def _nonnegative_number(value: object) -> bool:
    if not isinstance(value, Real) or isinstance(value, bool):
        return False
    try:
        return math.isfinite(value) and value >= 0
    except OverflowError:
        return False


def _json_scalar(value: object) -> object:
    """Convert Pandas/NumPy scalars and non-finite floats into JSON-safe values."""
    if value is None:
        return None
    if pd.api.types.is_scalar(value) and pd.isna(value):
        return None
    if hasattr(value, "item") and pd.api.types.is_scalar(value):
        value = value.item()
    if isinstance(value, float) and not math.isfinite(value):
        return None
    return value


def calculate_distance(origin: tuple[float, float], destination: tuple[float, float]) -> float:
    """Return Haversine distance in meters or raise ValueError for invalid coordinates."""
    start = _coordinate_pair(origin)
    end = _coordinate_pair(destination)
    if start is None or end is None:
        raise ValueError("Expected finite WGS84 latitude and longitude pairs.")
    lat1, lon1 = start
    lat2, lon2 = end
    delta_lat = math.radians(lat2 - lat1)
    delta_lon = math.radians(math.remainder(lon2 - lon1, 360))
    a = (
        math.sin(delta_lat / 2) ** 2
        + math.cos(math.radians(lat1)) * math.cos(math.radians(lat2))
        * math.sin(delta_lon / 2) ** 2
    )
    return 2 * EARTH_RADIUS_M * math.asin(math.sqrt(min(1.0, max(0.0, a))))


def find_nearby_facilities(
    destination: tuple[float, float],
    facilities: pd.DataFrame | None,
    radius_m: float,
    facility_type: (
        FacilityType
        | ProposedFacilityType
        | tuple[FacilityType | ProposedFacilityType, ...]
        | None
    ) = None,
) -> NearbyFacilitiesResult:
    """Return valid facilities inside an inclusive radius with stable distance ordering.

    Pass None for an unavailable dataset. A valid empty frame represents
    an available snapshot with no records. Invalid input produces an explicit status.
    """
    center = _coordinate_pair(destination)
    valid_radius = float(radius_m) if _nonnegative_number(radius_m) else None
    result: NearbyFacilitiesResult = {
        "destination": center,
        "radius_m": valid_radius,
        "distance_unit": DISTANCE_UNIT,
        "distance_caveat": DISTANCE_CAVEAT,
        "facility_type": facility_type,
        "status": "empty",
        "facilities": [],
    }
    if center is None:
        result.update(status="invalid_coordinates", message="Destination coordinates are invalid.")
        return result
    types = facility_type if isinstance(facility_type, tuple) else (facility_type,)
    if valid_radius is None or (
        facility_type is not None
        and any(
            not isinstance(kind, str) or kind not in PARKING_V2_FACILITY_TYPES for kind in types
        )
    ):
        result.update(status="error", message="Expected a nonnegative radius and valid types.")
        return result
    if facilities is None:
        result.update(status="unavailable", message="Transportation snapshot is unavailable.")
        return result
    try:
        validate_required_columns(facilities, FACILITIES_REQUIRED_COLUMNS, "transportation")
    except (DataLoadError, AttributeError) as exc:
        result.update(status="error", message=str(exc))
        return result

    selected = facilities if facility_type is None else facilities[
        facilities["facility_type"].isin(types)
    ]
    extra_cols = tuple(col for col in _V2_PARKING_COLUMNS if col in selected.columns)
    nearby = result["facilities"]
    skipped = 0
    for row in selected.reindex(columns=(*FACILITIES_COLUMNS, *extra_cols)).to_dict("records"):
        coords = _coordinate_pair((row["latitude"], row["longitude"]))
        kind = row["facility_type"]
        missing_identity = any(
            pd.isna(row[key]) or not str(row[key]).strip()
            for key in ("facility_id", "name", "source", "source_id")
        )
        if (
            coords is None
            or not isinstance(kind, str)
            or kind not in PARKING_V2_FACILITY_TYPES
            or missing_identity
        ):
            skipped += 1
            continue
        distance = calculate_distance(center, coords)
        if distance <= valid_radius:
            record = {key: _json_scalar(value) for key, value in row.items()}
            record.update(latitude=coords[0], longitude=coords[1], distance_m=distance)
            nearby.append(cast(NearbyFacilityRecord, record))
    nearby.sort(key=lambda record: record["distance_m"])
    if nearby:
        result["status"] = "available"
        if skipped:
            result["message"] = "Some facility records lacked valid location or identity data."
    elif skipped == len(selected) and skipped:
        result.update(status="unavailable", message="No usable records in this facility snapshot.")
    else:
        result["message"] = "No usable facilities in this snapshot within the radius."
    return result
