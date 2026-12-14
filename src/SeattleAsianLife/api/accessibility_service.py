"""Shared destination accessibility normalization and Parking V2 eligibility filtering."""

from __future__ import annotations

import json
from typing import Literal

from SeattleAsianLife.accessibility import _STATIC_NOTICE, get_destination_accessibility
from SeattleAsianLife.models import PlaceSearchRecord, TransportationMode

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


_REQUIRED_FACILITY_SPECS: dict[RequiredFacilityKind, tuple[TransportationMode, str, str]] = {
    "verified_parking": ("driving", "car_parking", "car_parking"),
    "bicycle_parking": ("cycling", "bicycle_parking", "bicycle_parking"),
    "transit": ("transit", "transit_stops", "transit"),
}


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
    mode, list_key, avail_key = _REQUIRED_FACILITY_SPECS[required_facility]
    acc = compute_place_accessibility(
        store,
        place,
        mode=mode,
        radius_m=radius_m,
        include_restricted_parking=include_restricted_parking,
        include_unverified_parking=False,
        include_street_parking=False,
    )
    if acc.get(list_key):
        return True, False
    cat_status = (acc.get("source_availability") or {}).get(avail_key, {}).get("status")
    unavailable = acc.get("status") in ("unavailable", "error") or cat_status in (
        "not_loaded",
        "error",
    )
    return False, unavailable
