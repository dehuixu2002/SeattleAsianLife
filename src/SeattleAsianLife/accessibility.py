"""Group nearby transit and static parking records for destination views."""

from __future__ import annotations

import pandas as pd

from .geospatial import _coordinate_pair, find_nearby_facilities
from .models import (
    DISTANCE_CAVEAT,
    DISTANCE_UNIT,
    TRANSPORTATION_MODES,
    AccessibilitySummary,
    FacilityType,
    NearbyFacilitiesResult,
    TransportationMode,
)

_TRANSIT: tuple[FacilityType, ...] = ("bus_stop", "light_rail_station")
_BIKE: tuple[FacilityType, ...] = ("bicycle_rack",)
_CAR: tuple[FacilityType, ...] = ("car_parking_lot", "parking_garage", "street_parking")
_MODE_TYPES: dict[TransportationMode, tuple[FacilityType, ...]] = {
    "transit": _TRANSIT, "cycling": _BIKE, "driving": _CAR,
}
_STATIC_NOTICE = "Parking capacity and rates describe static snapshot information."


def get_nearby_transit_stops(
    destination: tuple[float, float],
    transit_data: pd.DataFrame | None,
    radius_m: float = 500.0,
) -> NearbyFacilitiesResult:
    """Find bus stops and light rail stations in ascending straight-line distance."""
    return find_nearby_facilities(destination, transit_data, radius_m, _TRANSIT)


def get_nearby_bicycle_parking(
    destination: tuple[float, float],
    bicycle_parking_data: pd.DataFrame | None,
    radius_m: float = 300.0,
) -> NearbyFacilitiesResult:
    """Find bicycle racks with static capacity when the snapshot provides it."""
    result = find_nearby_facilities(destination, bicycle_parking_data, radius_m, _BIKE)
    _add_static_notice(result)
    return result


def get_nearby_car_parking(
    destination: tuple[float, float],
    parking_data: pd.DataFrame | None,
    radius_m: float = 500.0,
) -> NearbyFacilitiesResult:
    """Find parking lots, garages and street parking with available static attributes."""
    result = find_nearby_facilities(destination, parking_data, radius_m, _CAR)
    _add_static_notice(result)
    return result


def _add_static_notice(result: NearbyFacilitiesResult | AccessibilitySummary) -> None:
    message = result.get("message")
    result["message"] = f"{message} {_STATIC_NOTICE}" if message else _STATIC_NOTICE


def get_destination_accessibility(
    place_id: str,
    place_coords: tuple[float | None, float | None],
    transportation_data: pd.DataFrame | None,
    mode: TransportationMode | None = None,
    radius_m: float = 500.0,
) -> AccessibilitySummary:
    """Summarize nearby facilities, with None indicating an unavailable snapshot.

    Transit, cycling and driving select their respective facility groups.
    Walking or an unspecified mode includes all groups in the vicinity.
    """
    center = _coordinate_pair(place_coords)
    summary: AccessibilitySummary = {
        "place_id": place_id,
        "status": "invalid_coordinates",
        "radius_m": radius_m,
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
    if summary["bicycle_parking"] or summary["car_parking"]:
        _add_static_notice(summary)
    return summary
