"""Group nearby transit and static parking records for destination views."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

import pandas as pd

from .geospatial import _coordinate_pair, _nonnegative_number, find_nearby_facilities
from .models import (
    DISTANCE_CAVEAT,
    DISTANCE_UNIT,
    TRANSPORTATION_MODES,
    AccessibilitySummary,
    CategoryAvailability,
    FacilityType,
    NearbyFacilitiesResult,
    ProposedFacilityType,
    TransportationMode,
)

_TRANSIT: tuple[FacilityType, ...] = ("bus_stop", "light_rail_station")
_BIKE: tuple[FacilityType, ...] = ("bicycle_rack",)
_CAR: tuple[ProposedFacilityType, ...] = (
    "car_parking_lot",
    "parking_garage",
    "street_parking",
    "offstreet_parking_unknown",
)
_CATEGORY_GROUPS: tuple[tuple[str, tuple[ProposedFacilityType, ...]], ...] = (
    ("transit", _TRANSIT),
    ("bicycle_parking", _BIKE),
    ("car_parking", _CAR),
)
_MODE_TYPES: dict[TransportationMode, tuple[ProposedFacilityType, ...]] = {
    "transit": _TRANSIT, "cycling": _BIKE, "driving": _CAR,
}
_STATIC_NOTICE = "Parking capacity and rates describe static snapshot information."


def get_nearby_transit_stops(
    destination: tuple[float, float],
    transit_data: pd.DataFrame | None,
    radius_m: float = 500.0,
) -> NearbyFacilitiesResult:
    """Find bus stops and light rail stations in ascending straight-line distance.

    Args:
        destination (tuple[float, float]): Latitude, longitude in degrees.
        transit_data (pd.DataFrame | None): Facility records, or None for unavailable data.
        radius_m (float): Inclusive straight-line search radius in meters.

    Returns:
        NearbyFacilitiesResult: Query status and matching facilities ordered by distance.
    """
    return find_nearby_facilities(destination, transit_data, radius_m, _TRANSIT)


def get_nearby_bicycle_parking(
    destination: tuple[float, float],
    bicycle_parking_data: pd.DataFrame | None,
    radius_m: float = 300.0,
) -> NearbyFacilitiesResult:
    """Find bicycle racks with static capacity when the snapshot provides it.

    Args:
        destination (tuple[float, float]): Latitude, longitude in degrees.
        bicycle_parking_data (pd.DataFrame | None): Facility records, or None for unavailable data.
        radius_m (float): Inclusive straight-line search radius in meters.

    Returns:
        NearbyFacilitiesResult: Query status and matching facilities ordered by distance.
    """
    result = find_nearby_facilities(destination, bicycle_parking_data, radius_m, _BIKE)
    _add_static_notice(result)
    return result


def get_nearby_car_parking(
    destination: tuple[float, float],
    parking_data: pd.DataFrame | None,
    radius_m: float = 500.0,
) -> NearbyFacilitiesResult:
    """Find parking lots, garages and street parking with available static attributes.

    Args:
        destination (tuple[float, float]): Latitude, longitude in degrees.
        parking_data (pd.DataFrame | None): Facility records, or None for unavailable data.
        radius_m (float): Inclusive straight-line search radius in meters.

    Returns:
        NearbyFacilitiesResult: Query status and matching facilities ordered by distance.
    """
    result = find_nearby_facilities(destination, parking_data, radius_m, _CAR)
    _add_static_notice(result)
    return result


def _add_static_notice(result: NearbyFacilitiesResult | AccessibilitySummary) -> None:
    message = result.get("message")
    result["message"] = f"{message} {_STATIC_NOTICE}" if message else _STATIC_NOTICE


def _count_category_records(
    transportation_data: pd.DataFrame | None, types: tuple[ProposedFacilityType, ...],
) -> int:
    if transportation_data is None or "facility_type" not in transportation_data.columns:
        return 0
    return int(transportation_data["facility_type"].isin(types).sum())


def _parse_source_override(
    raw_status: str | Mapping[str, Any] | None,
) -> tuple[str | None, str | None]:
    if raw_status is None:
        return None, None
    if isinstance(raw_status, str):
        return raw_status, None
    if isinstance(raw_status, Mapping):
        status = raw_status.get("status")
        msg = raw_status.get("message")
        return (str(status) if status is not None else None), (
            str(msg) if msg is not None else None
        )
    return None, None


def _build_source_availability(
    transportation_data: pd.DataFrame | None,
    nearby_counts: dict[str, int],
    overall_status: str,
    overall_message: str | None,
    source_statuses: Mapping[str, str | Mapping[str, Any]] | None,
    mode: TransportationMode | None = None,
) -> dict[str, CategoryAvailability]:
    availability: dict[str, CategoryAvailability] = {}
    has_any_rows = transportation_data is not None and len(transportation_data) > 0
    requested_types = _MODE_TYPES.get(mode) if mode is not None else None
    for key, types in _CATEGORY_GROUPS:
        override_status, override_msg = _parse_source_override(
            source_statuses.get(key) if source_statuses is not None else None,
        )
        record_count = _count_category_records(transportation_data, types)
        nearby_count = nearby_counts[key]

        if override_status == "error":
            entry: CategoryAvailability = {
                "status": "error", "record_count": 0, "nearby_count": 0,
                "message": override_msg or "Source failed validation or acquisition.",
            }
        elif override_status == "not_loaded":
            entry = {
                "status": "not_loaded", "record_count": 0, "nearby_count": 0,
                "message": override_msg or "Source snapshot was not loaded.",
            }
        elif transportation_data is None and override_status not in ("loaded", "available"):
            entry = {
                "status": "not_loaded", "record_count": 0, "nearby_count": 0,
                "message": "Transportation snapshot was not loaded.",
            }
        elif overall_status == "error" or (
            overall_status == "unavailable" and has_any_rows and override_status is None
        ):
            entry = {
                "status": "error", "record_count": record_count, "nearby_count": 0,
                "message": overall_message or "Snapshot validation failed.",
            }
        elif nearby_count > 0:
            entry = {
                "status": "available", "record_count": record_count, "nearby_count": nearby_count,
            }
        elif record_count > 0 or override_status in ("loaded", "empty") or (
            transportation_data is not None and not has_any_rows
        ):
            msg = override_msg or "Source loaded with no matching facilities in radius."
            if requested_types is not None and requested_types != types:
                msg = f"Source loaded but skipped for mode={mode!r}."
            entry = {
                "status": "empty", "record_count": record_count, "nearby_count": 0,
                "message": msg,
            }
        else:
            entry = {
                "status": "not_loaded", "record_count": 0, "nearby_count": 0,
                "message": "No records for this category were loaded in the snapshot.",
            }
        availability[key] = entry
    return availability


def get_destination_accessibility(
    place_id: str,
    place_coords: tuple[float | None, float | None],
    transportation_data: pd.DataFrame | None,
    mode: TransportationMode | None = None,
    radius_m: float = 500.0,
    source_statuses: Mapping[str, str | Mapping[str, Any]] | None = None,
) -> AccessibilitySummary:
    """Summarize nearby facilities, with None indicating an unavailable snapshot.

    Transit, cycling and driving select their respective facility groups.
    Walking or an unspecified mode includes all groups in the vicinity.
    Optional `source_statuses` allows callers to specify per-category load or
    failure states (`"loaded"`, `"not_loaded"`, or `{"status": "error", "message": ...}`).
    """
    center = _coordinate_pair(place_coords)
    valid_radius = float(radius_m) if _nonnegative_number(radius_m) else None
    summary: AccessibilitySummary = {
        "place_id": place_id,
        "status": "invalid_coordinates",
        "radius_m": valid_radius,
        "distance_unit": DISTANCE_UNIT,
        "distance_caveat": DISTANCE_CAVEAT,
        "destination": center,
        "mode": mode,
        "transit_stops": [],
        "bicycle_parking": [],
        "car_parking": [],
    }
    if center is None:
        summary["message"] = "Destination coordinates are invalid or missing."
        return summary
    if mode is not None and (not isinstance(mode, str) or mode not in TRANSPORTATION_MODES):
        summary.update(status="error", message="Unknown transportation mode.")
        return summary

    nearby = find_nearby_facilities(center, transportation_data, radius_m, _MODE_TYPES.get(mode))
    summary.update(status=nearby["status"], radius_m=nearby["radius_m"])
    if "message" in nearby:
        summary["message"] = nearby["message"]
    for facility in nearby["facilities"]:
        kind = facility["facility_type"]
        if kind in _TRANSIT:
            summary["transit_stops"].append(facility)
        elif kind in _BIKE:
            summary["bicycle_parking"].append(facility)
        elif kind in _CAR:
            summary["car_parking"].append(facility)
    nearby_counts = {
        "transit": len(summary["transit_stops"]),
        "bicycle_parking": len(summary["bicycle_parking"]),
        "car_parking": len(summary["car_parking"]),
    }
    summary["source_availability"] = _build_source_availability(
        transportation_data, nearby_counts, nearby["status"], nearby.get("message"),
        source_statuses, mode,
    )
    if summary["bicycle_parking"] or summary["car_parking"]:
        _add_static_notice(summary)
    return summary
