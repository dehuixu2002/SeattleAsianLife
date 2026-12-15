"""Shared destination accessibility normalization and Parking V2 eligibility filtering."""

from __future__ import annotations

import json
import math
from typing import Literal

import numpy as np
import pandas as pd

from SeattleAsianLife.accessibility import (
    _STATIC_NOTICE,
    _parse_source_override,
    get_destination_accessibility,
)
from SeattleAsianLife.geospatial import _coordinate_pair, calculate_distance
from SeattleAsianLife.models import (
    FACILITIES_REQUIRED_COLUMNS,
    DataLoadError,
    PlaceSearchRecord,
    TransportationMode,
    validate_required_columns,
)

from .dependencies import SnapshotStore

RequiredFacilityKind = Literal["verified_parking", "bicycle_parking", "transit"]


def decode_json_object(value: object) -> dict | None:
    """Parse a JSON dict from text when present, otherwise return None or an existing dict."""
    if value is None or isinstance(value, dict):
        return value
    if not isinstance(value, str) or not value.strip():
        return None
    try:
        parsed = json.loads(value)
    except ValueError:
        return None
    return parsed if isinstance(parsed, dict) else None


def normalize_facility_payload(facility: dict) -> dict:
    """Decode serialized provenance and conflict metadata on a facility dict."""
    if "source_provenance" not in facility and "conflict_details" not in facility:
        return facility
    normalized = dict(facility)
    for json_field in ("source_provenance", "conflict_details"):
        if json_field in normalized:
            normalized[json_field] = decode_json_object(normalized[json_field])
    return normalized


def compute_place_accessibility(
    store: SnapshotStore,
    place: PlaceSearchRecord,
    *,
    mode: TransportationMode | None = None,
    radius_m: float = 500.0,
    include_restricted_parking: bool = True,
    include_unverified_parking: bool = False,
    include_street_parking: bool | None = None,
    street_limit: int = 100,
    street_offset: int = 0,
) -> dict:
    """Filter a destination's nearby facilities without modifying the snapshot.

    Args:
        store (SnapshotStore): Loaded facility data and source states.
        place (PlaceSearchRecord): Destination ID and coordinates.
        mode (TransportationMode | None): Optional travel mode restriction.
        radius_m (float): Inclusive straight-line distance from the destination.
        include_restricted_parking (bool): Include customer or permit parking.
        include_unverified_parking (bool): Include unknown or disputed lots.
        include_street_parking (bool | None): Show curb rules independently. None
            inherits the legacy unverified parking flag.
        street_limit (int): Maximum street segments on this page.
        street_offset (int): Number of nearest street segments to skip.

    Returns:
        dict: Nearby records, category status and total eligible street segments.
        Street pagination leaves all other types intact. No network calls occur.
    """
    place_id = place["place_id"]
    result = get_destination_accessibility(
        place_id,
        (place.get("latitude"), place.get("longitude")),
        store.facilities,
        mode=mode,
        radius_m=radius_m,
        source_statuses=store.source_availability,
    )
    result["transit_stops"] = [
        normalize_facility_payload(facility) for facility in result["transit_stops"]
    ]
    result["bicycle_parking"] = [
        normalize_facility_payload(facility) for facility in result["bicycle_parking"]
    ]

    eligible_parking = []
    street_total = 0
    for facility in result["car_parking"]:
        access = facility.get("access_status")
        verification = facility.get("verification_status")
        if access in ("private", "prohibited"):
            continue
        if not include_restricted_parking and access in ("customers", "permit"):
            continue
        is_unverified = (
            facility["facility_type"] == "offstreet_parking_unknown"
            or not access
            or access == "unknown"
            or not verification
            or verification in ("unverified", "conflict_flagged")
        )
        if facility["facility_type"] == "street_parking":
            if not (include_unverified_parking if include_street_parking is None
                    else include_street_parking):
                continue
            street_total += 1
            if not street_offset < street_total <= street_offset + street_limit:
                continue
        elif is_unverified and not include_unverified_parking:
            continue
        eligible_parking.append(normalize_facility_payload(facility))

    result["street_total"] = street_total
    original_parking_count = len(result["car_parking"])
    result["car_parking"] = eligible_parking
    if len(eligible_parking) != original_parking_count:
        if eligible_parking:
            parking_message = None
        elif include_unverified_parking:
            parking_message = "No eligible nearby car parking matches the current filters."
        else:
            parking_message = "Unverified or legacy parking requires opt-in."
        if parking := result.get("source_availability", {}).get("car_parking"):
            parking.update(
                status="available" if eligible_parking else "empty",
                nearby_count=len(eligible_parking),
                message=parking_message,
            )
        if not (result["transit_stops"] or result["bicycle_parking"] or eligible_parking):
            result.update(status="empty", message="No eligible nearby facilities.")
        elif not (result["bicycle_parking"] or eligible_parking) and isinstance(
            result.get("message"), str
        ):
            cleaned = result["message"].replace(_STATIC_NOTICE, "").strip()
            if cleaned:
                result["message"] = cleaned
            else:
                result.pop("message", None)
    return dict(result)


_REQUIRED_FACILITY_SPECS: dict[
    RequiredFacilityKind, tuple[TransportationMode, tuple[str, ...], str]
] = {
    "verified_parking": ("driving", ("car_parking_lot", "parking_garage"), "car_parking"),
    "bicycle_parking": ("cycling", ("bicycle_rack",), "bicycle_parking"),
    "transit": ("transit", ("bus_stop", "light_rail_station"), "transit"),
}


def facility_source_marked_unavailable(store: SnapshotStore, kind: RequiredFacilityKind) -> bool:
    """Check the category's declared status without scanning the shared snapshot."""
    _, _, key = _REQUIRED_FACILITY_SPECS[kind]
    status, _ = _parse_source_override(store.source_availability.get(key))
    return status in ("not_loaded", "error")


def _extract_eligible_facility_coords(
    store: SnapshotStore,
    required_facility: RequiredFacilityKind,
    *,
    include_restricted_parking: bool,
    free_parking: bool,
) -> tuple[np.ndarray, np.ndarray, bool]:
    """Return pre-filtered `(lats, lons, source_unavailable)` for fast radius queries."""
    facilities = store.facilities
    if facilities is None or facility_source_marked_unavailable(store, required_facility):
        return np.empty(0, dtype=np.float64), np.empty(0, dtype=np.float64), True
    _, types, _ = _REQUIRED_FACILITY_SPECS[required_facility]
    try:
        validate_required_columns(facilities, FACILITIES_REQUIRED_COLUMNS, "transportation")
    except (DataLoadError, AttributeError):
        return np.empty(0, dtype=np.float64), np.empty(0, dtype=np.float64), True

    cache_key = (required_facility, include_restricted_parking, free_parking)
    cache = getattr(store, "_facility_coord_cache", None)
    if (
        isinstance(cache, dict)
        and cache.get("frame") is facilities
        and cache.get("length") == len(facilities)
        and cache_key in cache
    ):
        cached_lats, cached_lons = cache[cache_key]
        return cached_lats, cached_lons, False

    subset = facilities[facilities["facility_type"].isin(types)]
    if subset.empty:
        return np.empty(0, dtype=np.float64), np.empty(0, dtype=np.float64), False

    if required_facility == "verified_parking":
        if "access_status" not in subset.columns or "verification_status" not in subset.columns:
            return np.empty(0, dtype=np.float64), np.empty(0, dtype=np.float64), False
        access = subset["access_status"].astype("string").str.strip().str.lower().fillna("")
        verif = subset["verification_status"].astype("string").str.strip().str.lower().fillna("")
        allowed_access = {"public", "permissive"}
        if include_restricted_parking:
            allowed_access.update({"customers", "permit"})
        eligible = access.isin(allowed_access) & verif.isin(
            ("source_verified", "manually_verified", "cross_source_matched")
        )
        if free_parking:
            if "pricing_status" not in subset:
                return np.empty(0, dtype=np.float64), np.empty(0, dtype=np.float64), False
            eligible &= subset["pricing_status"].eq("free").fillna(False)
            if "source_provenance" in subset:
                conditional = subset["source_provenance"].map(
                    lambda value: bool((decode_json_object(value) or {}).get("price_conditions"))
                )
                eligible &= ~conditional
        subset = subset[eligible]

    if subset.empty:
        lats = np.empty(0, dtype=np.float64)
        lons = np.empty(0, dtype=np.float64)
    else:
        valid_ids = pd.Series(True, index=subset.index)
        for col in ("facility_id", "source", "source_id", "facility_type"):
            valid_ids &= subset[col].astype("string").str.strip().fillna("").ne("")
        lat_s = pd.to_numeric(subset["latitude"], errors="coerce")
        lon_s = pd.to_numeric(subset["longitude"], errors="coerce")
        no_bool = ~(
            subset["latitude"].map(pd.api.types.is_bool)
            | subset["longitude"].map(pd.api.types.is_bool)
        )
        valid_geo = (
            valid_ids
            & no_bool
            & lat_s.notna()
            & lon_s.notna()
            & lat_s.between(-90.0, 90.0)
            & lon_s.between(-180.0, 180.0)
            & np.isfinite(lat_s.to_numpy(dtype=np.float64, na_value=np.nan))
            & np.isfinite(lon_s.to_numpy(dtype=np.float64, na_value=np.nan))
        )
        lats = lat_s[valid_geo].to_numpy(dtype=np.float64)
        lons = lon_s[valid_geo].to_numpy(dtype=np.float64)

    if (
        not isinstance(cache, dict)
        or cache.get("frame") is not facilities
        or cache.get("length") != len(facilities)
    ):
        cache = {"frame": facilities, "length": len(facilities)}
        try:
            store._facility_coord_cache = cache  # type: ignore[attr-defined]
        except AttributeError:
            cache = None
    if isinstance(cache, dict):
        cache[cache_key] = (lats, lons)
    return lats, lons, False


def filter_places_by_required_facility(
    store: SnapshotStore,
    places: list[PlaceSearchRecord],
    required_facility: RequiredFacilityKind,
    *,
    radius_m: float = 500.0,
    include_restricted_parking: bool = True,
    free_parking: bool = False,
) -> tuple[list[PlaceSearchRecord], bool]:
    """Filter candidate places by verified nearby facility presence using spatial indexing.

    Args:
        store (SnapshotStore): Loaded facility snapshot store and source states.
        places (list[PlaceSearchRecord]): Candidate destination records to filter.
        required_facility (RequiredFacilityKind): Requested facility category filter.
        radius_m (float): Inclusive straight-line distance in meters.
        free_parking (bool): Require an explicit unconditional free parking record.
        include_restricted_parking (bool): Whether customer/permit lots count for
            ``verified_parking``.

    Returns:
        tuple[list[PlaceSearchRecord], bool]: Filtered places preserving input order and
        a flag indicating whether the required facility dataset was unavailable.
    """
    if not places or radius_m < 0 or not math.isfinite(radius_m):
        return [], False
    lats, lons, source_unavailable = _extract_eligible_facility_coords(
        store,
        required_facility,
        include_restricted_parking=include_restricted_parking,
        free_parking=free_parking,
    )
    if source_unavailable:
        return [], True
    if len(lats) == 0:
        return [], False

    d_lat = radius_m / 110_000.0 + 0.01
    matched: list[PlaceSearchRecord] = []
    for place in places:
        center = _coordinate_pair((place.get("latitude"), place.get("longitude")))
        if center is None:
            continue
        p_lat, p_lon = center
        d_lon = radius_m / (110_000.0 * max(0.05, math.cos(math.radians(p_lat)))) + 0.01
        if d_lon >= 180.0:
            candidate_idx = range(len(lats))
        else:
            mask = (np.abs(lats - p_lat) <= d_lat) & (np.abs(lons - p_lon) <= d_lon)
            if not mask.any():
                continue
            candidate_idx = np.flatnonzero(mask)
        if any(
            calculate_distance(center, (float(lats[idx]), float(lons[idx]))) <= radius_m
            for idx in candidate_idx
        ):
            matched.append(place)
    return matched, False


def place_has_required_facility(
    store: SnapshotStore,
    place: PlaceSearchRecord,
    required_facility: RequiredFacilityKind,
    *,
    radius_m: float = 500.0,
    include_restricted_parking: bool = True,
) -> tuple[bool, bool]:
    """Check whether a place has at least one eligible verified nearby facility.

    Args:
        store (SnapshotStore): Loaded facility snapshot store and source states.
        place (PlaceSearchRecord): Destination record containing identifier and coordinates.
        required_facility (RequiredFacilityKind): Requested facility category filter.
        radius_m (float): Search radius in meters around the destination.
        include_restricted_parking (bool): Whether customer/permit lots count for
            ``verified_parking``.

    Returns:
        tuple[bool, bool]: ``(matched, source_unavailable)`` where ``matched`` is
        True if at least one eligible verified facility is within ``radius_m`` and
        ``source_unavailable`` is True when the required facility source is missing or
        errored.
    """
    matched, unavailable = filter_places_by_required_facility(
        store,
        [place],
        required_facility,
        radius_m=radius_m,
        include_restricted_parking=include_restricted_parking,
    )
    return bool(matched), unavailable
