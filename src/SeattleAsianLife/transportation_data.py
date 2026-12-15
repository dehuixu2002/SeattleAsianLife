"""Read and validate local GTFS, Seattle GIS and OpenStreetMap snapshots."""

from __future__ import annotations

import csv
import hashlib
import io
import json
from collections import defaultdict
from collections.abc import Iterator
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any
from zipfile import BadZipFile, ZipFile

import pandas as pd

from .geospatial import _coordinate_pair, calculate_distance
from .models import (
    FACILITIES_COLUMNS,
    FACILITIES_REQUIRED_COLUMNS,
    FACILITY_TYPES,
    PARKING_ACCESS_STATUSES,
    PARKING_PRICING_STATUSES,
    PARKING_V2_COLUMNS,
    PARKING_V2_DTYPES,
    PARKING_V2_FACILITY_TYPES,
    PARKING_VERIFICATION_STATUSES,
    DataLoadError,
    SourceMetadata,
    validate_required_columns,
)

_V2_PARKING_COLUMNS: tuple[str, ...] = tuple(
    col for col in PARKING_V2_COLUMNS if col not in FACILITIES_COLUMNS
)
_PARKING_STATUS_VALUES = {
    "access_status": (PARKING_ACCESS_STATUSES, "unknown"),
    "verification_status": (PARKING_VERIFICATION_STATUSES, "unverified"),
    "pricing_status": (PARKING_PRICING_STATUSES, "unknown"),
}

_SEATTLE_GIS = "https://services.arcgis.com/ZOyb2t4B0UYuYNYH/ArcGIS/rest/services"
SNAPSHOT_URLS = {
    "metro_gtfs": "https://metro.kingcounty.gov/GTFS/google_transit.zip",
    "sound_transit_gtfs": "https://gtfs.sound.obaweb.org/prod/40_gtfs.zip",
    "seattle_offstreet": f"{_SEATTLE_GIS}/Public_Garages_and_Parking_Lots/FeatureServer/1",
    "seattle_street": f"{_SEATTLE_GIS}/Parking_Features/FeatureServer/2",
    "seattle_bike": f"{_SEATTLE_GIS}/Bicycle_Racks_CDL/FeatureServer/0",
    "osm_bike": "https://overpass-api.de/api/interpreter",
}
_SOURCE_NAMES = {
    "metro_gtfs": "King County Metro",
    "sound_transit_gtfs": "Sound Transit",
    "seattle_offstreet": "City of Seattle / SDOT",
    "seattle_street": "City of Seattle / SDOT",
    "seattle_bike": "City of Seattle / SDOT",
    "osm_bike": "OpenStreetMap",
    "normalized_csv": "Local transportation snapshot",
}
_STREET_CATEGORIES = {
    "Carpool Parking", "Restricted Parking Zone", "Paid Parking",
    "Unrestricted Parking", "Time Limited Parking",
}
_OFFSTREET_TYPES = {
    "GARAGE": "parking_garage",
    "PARKING GARAGE": "parking_garage",
    "SURFACE LOT": "car_parking_lot",
    "SURFACE_LOT": "car_parking_lot",
}
_SEATTLE_REQUIRED_FIELDS: dict[str, tuple[str, ...]] = {
    "seattle_offstreet": ("FAC_TYPE",),
    "seattle_street": ("PARKING_CATEGORY",),
    "seattle_bike": ("CURRENT_STATUS",),
}


def resolve_manifest_snapshot(
    manifest_path: str | Path, *, verify_checksum: bool = True,
) -> tuple[Path, dict[str, Any]]:
    """Resolve and optionally SHA-256 verify a versioned snapshot file from its manifest."""
    manifest_file = Path(manifest_path)
    try:
        manifest = json.loads(manifest_file.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise DataLoadError(f"Could not read manifest {manifest_file}: {exc}") from exc
    if not isinstance(manifest, dict) or not _text(manifest.get("file")):
        raise DataLoadError(f"Manifest {manifest_file} is missing a valid 'file' reference.")
    data_name = str(manifest["file"])
    manifest_dir = manifest_file.resolve().parent
    resolved = (manifest_dir / data_name).resolve()
    if resolved.parent != manifest_dir:
        raise DataLoadError(f"Manifest {manifest_file} references a file outside its directory.")
    if not resolved.is_file():
        raise DataLoadError(
            f"Snapshot file {resolved} referenced by {manifest_file} does not exist."
        )
    if verify_checksum:
        expected_sha = _text(manifest.get("sha256"))
        if expected_sha is None:
            raise DataLoadError(f"Manifest {manifest_file} is missing required 'sha256' checksum.")
        actual_sha = hashlib.sha256(resolved.read_bytes()).hexdigest()
        if actual_sha != expected_sha:
            raise DataLoadError(
                f"Checksum mismatch for {resolved}: expected {expected_sha}, got {actual_sha}."
            )
    return resolved, manifest


def load_transportation_snapshot(
    manifest_path: str | Path,
    facility_source_type: str | None = None,
    *,
    verify_checksum: bool = True,
) -> tuple[pd.DataFrame, dict[str, Any]]:
    """Load the versioned snapshot referenced by a manifest after checksum verification."""
    data_path, manifest = resolve_manifest_snapshot(
        manifest_path, verify_checksum=verify_checksum,
    )
    inferred_kind = facility_source_type
    if inferred_kind is None:
        stem = Path(manifest_path).name.removesuffix(".manifest.json")
        inferred_kind = stem if stem in _SOURCE_NAMES else "normalized_csv"
    raw, _ = load_transportation_facilities(data_path, inferred_kind)
    return raw, manifest


def load_transportation_facilities(
    source: str | Path, facility_source_type: str,
) -> tuple[pd.DataFrame, SourceMetadata]:
    """Read one local snapshot into facility-shaped rows plus provenance metadata.

    Supported types are metro_gtfs, sound_transit_gtfs, seattle_offstreet,
    seattle_street, seattle_bike, osm_bike and normalized_csv. The timestamp
    records the local snapshot file's modification time. Use the acquisition
    script's manifest for the timestamp and checksum of a downloaded snapshot.
    """
    if not isinstance(facility_source_type, str) or facility_source_type not in _SOURCE_NAMES:
        raise DataLoadError(f"Unsupported transportation source type: {facility_source_type!r}")
    path = Path(source)
    kind = facility_source_type
    source_name = _SOURCE_NAMES[kind]
    try:
        if kind == "normalized_csv":
            # Keep IDs, codes and invalid values intact until cleaning and review.
            raw = pd.read_csv(path, dtype="string", keep_default_na=False)
            validate_required_columns(raw, FACILITIES_REQUIRED_COLUMNS, "transportation")
            file_format = "csv"
        elif kind.endswith("_gtfs"):
            with ZipFile(path) as archive:
                rows = _read_gtfs(archive, kind)
            raw = pd.DataFrame(rows, columns=FACILITIES_COLUMNS, dtype=object)
            file_format = "gtfs"
        else:
            with path.open(encoding="utf-8-sig") as snapshot:
                payload = json.load(snapshot)
            rows = _read_osm(payload) if kind == "osm_bike" else _read_seattle(payload, kind)
            raw_cols = (
                (*FACILITIES_COLUMNS, "sdot_buslic_id")
                if kind == "seattle_offstreet"
                and any(row.get("sdot_buslic_id") is not None for row in rows)
                else FACILITIES_COLUMNS
            )
            raw = pd.DataFrame(rows, columns=raw_cols, dtype=object)
            file_format = "json" if kind == "osm_bike" else "geojson"
        retrieved_at = datetime.fromtimestamp(path.stat().st_mtime, tz=timezone.utc).isoformat()
    except (OSError, ValueError, TypeError, AttributeError, KeyError, BadZipFile, csv.Error) as exc:
        raise DataLoadError(f"Could not read {kind} snapshot {path}: {exc}") from exc

    metadata: SourceMetadata = {
        "source": source_name, "format": file_format,
        "retrieved_at": retrieved_at, "record_count": len(raw),
    }
    if kind != "normalized_csv":
        metadata.update(url=SNAPSHOT_URLS[kind], attribution=source_name)
    if kind == "metro_gtfs":
        metadata["attribution"] = (
            "Transit scheduling, geographic, and real-time data provided by permission "
            "of King County"
        )
    elif kind == "osm_bike":
        metadata.update(attribution="© OpenStreetMap contributors", license="ODbL 1.0")
    return raw, metadata


def _gtfs_rows(archive: ZipFile, table: str, required: set[str]) -> Iterator[dict[str, str]]:
    with archive.open(table) as file, io.TextIOWrapper(file, encoding="utf-8-sig") as text:
        reader = csv.DictReader(text)
        if missing := required - set(reader.fieldnames or []):
            raise DataLoadError(f"{table} missing GTFS columns: {', '.join(sorted(missing))}")
        yield from reader


def _gtfs_stop_signature(row: dict[str, Any]) -> tuple[str | None, ...]:
    return (
        _text(row.get("stop_name")),
        _text(row.get("stop_lat")),
        _text(row.get("stop_lon")),
        _text(row.get("location_type")),
        _text(row.get("parent_station")),
    )


def _read_gtfs(archive: ZipFile, kind: str) -> list[dict[str, Any]]:
    rail = kind == "sound_transit_gtfs"
    facility_type = "light_rail_station" if rail else "bus_stop"
    route_type = "0" if rail else "3"
    route_ids = {
        row["route_id"] for row in _gtfs_rows(archive, "routes.txt", {"route_id", "route_type"})
        if row["route_type"] == route_type and row["route_id"]
    }
    trips = {
        row["trip_id"]: row["route_id"]
        for row in _gtfs_rows(archive, "trips.txt", {"trip_id", "route_id"})
        if row["route_id"] in route_ids
    }
    stops: dict[str, dict[str, str]] = {}
    stop_signatures: dict[str, tuple[str | None, ...]] = {}
    conflicts: set[str] = set()
    quarantined: list[dict[str, Any]] = []
    for row in _gtfs_rows(archive, "stops.txt", {"stop_id", "stop_name", "stop_lat", "stop_lon"}):
        stop_id = _text(row.get("stop_id"))
        if stop_id is None:
            quarantined.append(_record(
                kind, None, facility_type,
                row.get("stop_name"), row.get("stop_lat"), row.get("stop_lon"),
            ))
            continue
        signature = _gtfs_stop_signature(row)
        if stop_id not in stops:
            stops[stop_id] = {**row, "stop_id": stop_id}
            stop_signatures[stop_id] = signature
        elif stop_signatures[stop_id] != signature:
            conflicts.add(stop_id)
    if conflicts:
        raise DataLoadError(
            f"Conflicting duplicate GTFS stop_id(s) in {kind}: {', '.join(sorted(conflicts))}"
        )

    parents: dict[str, str] = {}
    if rail:
        for stop_id, stop in stops.items():
            parent_id = _text(stop.get("parent_station"))
            parent = stops.get(parent_id) if parent_id else None
            if parent and _text(parent.get("location_type")) == "1" and _coordinate_pair((
                parent["stop_lat"], parent["stop_lon"],
            )):
                parents[stop_id] = parent["stop_id"]

    routes_by_stop: dict[str, set[str]] = defaultdict(set)
    for row in _gtfs_rows(archive, "stop_times.txt", {"trip_id", "stop_id"}):
        route = trips.get(row["trip_id"])
        stop_id = _text(row.get("stop_id"))
        stop = stops.get(stop_id) if stop_id else None
        if route is None or stop is None or stop.get("location_type") not in (None, "", "0", "1"):
            continue
        routes_by_stop[parents.get(stop_id, stop_id)].add(route)

    rows = [
        _record(
            kind, stop_id, facility_type,
            stops[stop_id]["stop_name"], stops[stop_id]["stop_lat"], stops[stop_id]["stop_lon"],
            route_ids=";".join(sorted(routes)),
        )
        for stop_id, routes in sorted(routes_by_stop.items())
    ]
    return [*rows, *quarantined]


def _record(
    kind: str, source_id: Any, facility_type: str | None, name: Any,
    latitude: Any, longitude: Any, **optional: Any,
) -> dict[str, Any]:
    source_id = _text(source_id)
    return {
        "facility_id": f"{kind}:{source_id}" if source_id is not None else None,
        "source_id": source_id, "source": _SOURCE_NAMES[kind], "facility_type": facility_type,
        "name": name, "latitude": latitude, "longitude": longitude, **optional,
    }


def _labeled_fields(properties: dict, fields: tuple[tuple[str, str], ...]) -> str | None:
    values = [
        f"{label}: {value}" for field, label in fields
        if (value := _text(properties.get(field))) is not None
    ]
    return " | ".join(values) or None


def _geojson_pair(value: Any) -> tuple[float, float] | None:
    if isinstance(value, list) and len(value) >= 2:
        return _coordinate_pair((value[1], value[0]))
    return None


def _line_length(coordinates: list) -> float | None:
    points = [_geojson_pair(point) for point in coordinates]
    if len(points) < 2 or any(point is None for point in points):
        return None
    return sum(calculate_distance(a, b) for a, b in zip(points, points[1:]))


def _line_midpoint(coordinates: list) -> tuple[float, float] | None:
    points = [_geojson_pair(point) for point in coordinates]
    if len(points) < 2 or any(point is None for point in points):
        return None
    segments = [(a, b, calculate_distance(a, b)) for a, b in zip(points, points[1:])]
    total = sum(length for _, _, length in segments)
    if total == 0:
        return points[0]
    remaining = total / 2
    for start, end, length in segments:
        if 0 < length and remaining <= length:
            fraction = remaining / length
            return (
                start[0] + fraction * (end[0] - start[0]),
                start[1] + fraction * (end[1] - start[1]),
            )
        remaining -= length
    return points[-1]


def _multiline_midpoint(parts: list) -> tuple[float, float] | None:
    if not isinstance(parts, list):
        return None
    best_part: list | None = None
    best_length = -1.0
    for part in parts:
        if not isinstance(part, list):
            continue
        length = _line_length(part)
        if length is not None and length > best_length:
            best_length = length
            best_part = part
    return _line_midpoint(best_part) if best_part is not None else None


def _read_seattle(payload: dict, kind: str) -> list[dict[str, Any]]:
    if payload.get("type") != "FeatureCollection" or not isinstance(payload.get("features"), list):
        raise DataLoadError("Expected a Seattle GIS GeoJSON FeatureCollection.")
    if payload.get("properties", {}).get("exceededTransferLimit"):
        raise DataLoadError("Seattle GIS response is truncated. Fetch all pages first.")
    crs = payload.get("crs")
    if crs and crs.get("properties", {}).get("name") not in (
        "EPSG:4326", "urn:ogc:def:crs:OGC:1.3:CRS84", "urn:ogc:def:crs:EPSG::4326",
    ):
        raise DataLoadError("Seattle GIS exports must use WGS84 longitude and latitude.")

    rows = []
    required_fields = _SEATTLE_REQUIRED_FIELDS[kind]
    for feature in payload["features"]:
        if not isinstance(feature, dict) or not isinstance(feature.get("properties"), dict):
            raise DataLoadError(f"{kind} feature must include a JSON object 'properties' field.")
        props = feature["properties"]
        missing = [field for field in required_fields if field not in props]
        if missing:
            raise DataLoadError(f"{kind} feature missing required field(s): {', '.join(missing)}")
        if "OBJECTID" not in props and "id" not in feature and (
            kind != "seattle_bike" or "UNITID" not in props
        ):
            raise DataLoadError(f"{kind} feature missing required identifier field: OBJECTID")
        geometry = feature.get("geometry") or {}
        values = geometry.get("coordinates") or []
        coords = _geojson_pair(values) if geometry.get("type") == "Point" else None
        source_id = props.get("OBJECTID")
        if source_id is None:
            source_id = feature.get("id")
        if kind == "seattle_offstreet":
            if str(props.get("OUTOFSERV", "")).strip().upper() in ("Y", "YES", "TRUE", "1"):
                continue
            raw_type = _text(props.get("FAC_TYPE"))
            facility_type = _OFFSTREET_TYPES.get(raw_type.upper()) if raw_type else None
            name = (
                _text(props.get("FAC_NAME"))
                or _text(props.get("DEA_FACILITY_NAME"))
                or _text(props.get("OP_NAME"))
            )
            raw_buslic = props.get("BUSLIC_ID")
            if raw_buslic is None:
                raw_buslic = props.get("BUSLIC_LOCATION_ID")
            buslic_id = _text(raw_buslic)
            optional = {
                "address": props.get("DEA_FACILITY_ADDRESS"), "capacity": props.get("DEA_STALLS"),
                "parking_rate": _labeled_fields(props, (
                    ("RTE_1HR", "1 hour"), ("RTE_2HR", "2 hours"),
                    ("RTE_3HR", "3 hours"), ("RTE_ALLDAY", "All day"),
                )),
                "operating_hours": _labeled_fields(props, (
                    ("HRS_MONFRI", "Mon–Fri"), ("HRS_SAT", "Sat"), ("HRS_SUN", "Sun"),
                )),
                **({"sdot_buslic_id": buslic_id} if buslic_id is not None else {}),
            }
        elif kind == "seattle_street":
            category = _text(props.get("PARKING_CATEGORY"))
            if category == "No Parking Allowed":
                continue
            facility_type = "street_parking" if category in _STREET_CATEGORIES else None
            name = props.get("UNITDESC")
            if geometry.get("type") == "LineString":
                coords = _line_midpoint(values)
            elif geometry.get("type") == "MultiLineString":
                coords = _multiline_midpoint(values)
            restrictions = [
                category, _text(props.get("PEAK_HOUR")),
                f"RPZ {zone}" if (zone := _text(props.get("RPZ_ZONE"))) else None,
            ]
            optional = {"restrictions": " | ".join(filter(None, restrictions)) or None}
        else:
            if _text(props.get("CURRENT_STATUS")) != "INSVC":
                continue
            facility_type = "bicycle_rack"
            source_id = _text(props.get("UNITID")) or source_id
            name = _text(props.get("UNITDESC")) or "Bicycle parking"
            optional = {"capacity": props.get("RACK_CAPACITY")}
        latitude, longitude = coords if coords else (None, None)
        rows.append(_record(kind, source_id, facility_type, name, latitude, longitude, **optional))
    return rows


def _read_osm(payload: dict) -> list[dict[str, Any]]:
    if payload.get("remark") or not isinstance(payload.get("elements"), list):
        raise DataLoadError("Expected a complete Overpass JSON response.")
    rows = []
    for element in payload["elements"]:
        if not isinstance(element, dict) or "type" not in element or "id" not in element:
            raise DataLoadError("OSM element missing required 'type' or 'id' field.")
        tags = element.get("tags") or {}
        if not isinstance(tags, dict):
            raise DataLoadError("OSM element 'tags' field must be an object.")
        if tags.get("amenity") != "bicycle_parking" or tags.get("access") in ("private", "no"):
            continue
        coords = element.get("center") or element
        source_id = f"{element['type']}/{element['id']}"
        rows.append(_record(
            "osm_bike", source_id, "bicycle_rack",
            _text(tags.get("name")) or "Bicycle parking", coords.get("lat"), coords.get("lon"),
            capacity=tags.get("capacity"), restrictions=tags.get("access"),
        ))
    return rows


def _text(value: Any) -> str | None:
    return None if pd.isna(value) else str(value).strip() or None


def _capacity(value: Any) -> int | None:
    try:
        count = Decimal(str(value))
    except InvalidOperation:
        return None
    if count.is_finite() and 0 <= count < 2**63 and count == count.to_integral_value():
        return int(count)
    return None


def _norm_key_text(value: str | None) -> str:
    return " ".join((value or "").upper().split())


def clean_transportation_facilities(
    raw_facilities: pd.DataFrame,
    *,
    include_parking_v2: bool = False,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Return typed facilities and review rows without mutating the source frame.

    Reject invalid identities, facility types, coordinates and duplicate IDs.
    Keep a usable facility with an invalid capacity, clear that capacity, and
    flag the original row for review. Distinguishes zero-capacity non-facility
    business-license rows and exact duplicate off-street entries in review output.
    """
    validate_required_columns(raw_facilities, FACILITIES_REQUIRED_COLUMNS, "transportation")
    v2_cols = (
        tuple(col for col in _V2_PARKING_COLUMNS if col in raw_facilities.columns)
        if include_parking_v2
        else ()
    )
    output_columns = (*FACILITIES_COLUMNS, *v2_cols)
    output_dtypes = {col: PARKING_V2_DTYPES[col] for col in output_columns}
    allowed_types = PARKING_V2_FACILITY_TYPES if include_parking_v2 else FACILITY_TYPES

    clean, flagged = [], []
    seen_ids: set[str] = set()
    seen_source_ids: set[tuple[str, str]] = set()
    seen_offstreet_locations: set[tuple[str, str, str, float, float]] = set()
    seen_unclassified_locations: set[tuple[str, str, str, float, float]] = set()
    for row in raw_facilities.reindex(columns=output_columns).to_dict("records"):
        record = {
            key: _text(value) if output_dtypes[key] == "string" else value
            for key, value in row.items()
        }
        coordinates = _coordinate_pair((record["latitude"], record["longitude"]))
        identity = (record["source"], record["source_id"])
        facility_id = record["facility_id"]
        parsed_capacity = _capacity(row["capacity"])
        known_type = record["facility_type"] in allowed_types
        # A row kept only for review cannot reserve a location in the clean dataset.
        seen_locations = seen_offstreet_locations if known_type else seen_unclassified_locations
        offstreet_loc_key = None
        if (
            record["source"] == "City of Seattle / SDOT"
            and coordinates is not None
            and record["name"]
            and record["address"]
        ):
            offstreet_loc_key = (
                record["source"],
                _norm_key_text(record["name"]),
                _norm_key_text(record["address"]),
                round(coordinates[0], 5),
                round(coordinates[1], 5),
            )

        if not all((facility_id, *identity, record["name"])):
            reason = "missing facility identity"
        elif coordinates is None:
            reason = "invalid coordinates"
        elif facility_id in seen_ids or identity in seen_source_ids or (
            offstreet_loc_key is not None and offstreet_loc_key in seen_locations
        ):
            reason = "duplicate facility"
        elif not known_type:
            if parsed_capacity == 0:
                reason = "zero capacity non-facility"
            else:
                reason = "unknown facility type"
        else:
            record["latitude"], record["longitude"] = coordinates
            record["capacity"] = parsed_capacity
            invalid_statuses = []
            for key, (statuses, fallback) in _PARKING_STATUS_VALUES.items():
                if key in record and record[key] is not None and record[key] not in statuses:
                    record[key] = fallback
                    invalid_statuses.append(key)
            clean.append(record)
            seen_ids.add(facility_id)
            seen_source_ids.add(identity)
            if offstreet_loc_key is not None:
                seen_offstreet_locations.add(offstreet_loc_key)
            reason = (
                "invalid capacity" if _text(row["capacity"]) is not None
                and record["capacity"] is None else None
            )
            if invalid_statuses:
                reason = "invalid parking status: " + ", ".join(invalid_statuses)
        if reason:
            if offstreet_loc_key is not None and reason == "unknown facility type":
                seen_unclassified_locations.add(offstreet_loc_key)
            flagged.append({**row, "review_reason": reason})
    # Build from object records to keep integers exact until casting to nullable Int64.
    valid = pd.DataFrame(clean, columns=output_columns, dtype=object).astype(output_dtypes)
    review = pd.DataFrame(flagged, columns=(*output_columns, "review_reason"))
    return valid, review
