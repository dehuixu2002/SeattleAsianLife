"""Offline OSM parking extraction and conservative SDOT-OSM resolution (Parking V2)."""

from __future__ import annotations

import json
import math
import re
import unicodedata
from collections import defaultdict
from datetime import date
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

import pandas as pd

from .geospatial import _coordinate_pair, calculate_distance
from .models import (
    PARKING_V2_COLUMNS,
    PARKING_V2_DTYPES,
    DataLoadError,
)
from .osm_places import DEFAULT_PBF, ensure_pbf

_OPERATOR_PHRASES = (
    "diamond parking",
    "republic parking",
    "laz parking",
    "u park",
    "sp plus",
)
_OPERATOR_STOPWORDS = {
    "diamond",
    "upark",
    "impark",
    "republic",
    "sp",
    "laz",
    "parking",
    "lot",
    "garage",
    "llc",
    "inc",
    "corp",
    "seattle",
}

_STREET_ALIASES = {
    "street": "st",
    "avenue": "ave",
    "boulevard": "blvd",
    "road": "rd",
    "drive": "dr",
    "place": "pl",
    "way": "way",
    "north": "n",
    "south": "s",
    "east": "e",
    "west": "w",
    "northeast": "ne",
    "northwest": "nw",
    "southeast": "se",
    "southwest": "sw",
}

_OSM_PARKING_TYPE_MAP = {
    "multi-storey": "parking_garage",
    "underground": "parking_garage",
    "rooftop": "parking_garage",
    "surface": "car_parking_lot",
}

_OSM_ACCESS_MAP = {
    "yes": "public",
    "public": "public",
    "permissive": "permissive",
    "customers": "customers",
    "customer": "customers",
    "permit": "permit",
    "private": "private",
    "no": "prohibited",
    "prohibited": "prohibited",
}

_CONDITIONAL_ACCESS_TAGS = (
    "access:conditional", "vehicle:conditional", "motor_vehicle:conditional",
    "motorcar:conditional",
)
_CONDITIONAL_PRICE_TAGS = ("fee:conditional", "charge:conditional")
_CONDITION_FIELDS = ("access_conditions", "price_conditions")


def _text(value: Any) -> str | None:
    if value is None or (pd.api.types.is_scalar(value) and pd.isna(value)):
        return None
    text = unicodedata.normalize("NFKC", str(value)).strip()
    return text or None


def _norm(value: Any) -> str:
    text = _text(value)
    if text is None:
        return ""
    return re.sub(r"[^a-z0-9]+", " ", text.casefold()).strip()


def _norm_address(value: Any) -> str:
    tokens = _norm(value).split()
    normalized = " ".join(_STREET_ALIASES.get(tok, tok) for tok in tokens)
    return re.sub(r"\s+seattle(?:\s+wa(?:\s+\d{5}(?:\s+\d{4})?)?)?$", "", normalized)


def _extract_lot_numbers(value: Any) -> set[str]:
    text = _norm(value)
    if not text:
        return set()
    return set(
        re.findall(r"\b(?:lot|stall|site|wx|wu)?\s*(\d+[a-z]?)\b(?!\s*(?:hours?|hrs?)\b)", text)
    )


def _first_text(*values: Any) -> str | None:
    for value in values:
        text = _text(value)
        if text is not None:
            return text
    return None


def _strip_operator_words(value: Any) -> str:
    text = _norm(value)
    for phrase in _OPERATOR_PHRASES:
        text = re.sub(rf"\b{re.escape(phrase)}\b", " ", text)
    tokens = [tok for tok in text.split() if tok not in _OPERATOR_STOPWORDS]
    return " ".join(tokens)


def _clean_review_record(record: dict[str, Any], reason: str) -> dict[str, Any]:
    cleaned = {key: value for key, value in record.items() if key not in {"_idx", "_polygon"}}
    if isinstance(cleaned.get("osm_tags"), dict):
        cleaned["osm_tags"] = json.dumps(cleaned["osm_tags"], sort_keys=True)
    cleaned["review_reason"] = reason
    return cleaned


def _parse_capacity(value: Any) -> int | None:
    if value is None or isinstance(value, bool):
        return None
    if pd.api.types.is_scalar(value) and pd.isna(value):
        return None
    try:
        dec = Decimal(str(value).strip())
    except (InvalidOperation, ValueError):
        return None
    if dec.is_finite() and 0 <= dec < 2**63 and dec == dec.to_integral_value():
        return int(dec)
    return None


def map_osm_parking_type(parking_tag: Any) -> str:
    """Map OSM ``parking=*`` values conservatively; unknown tags stay unclassified."""
    key = _norm(parking_tag).replace(" ", "-")
    return _OSM_PARKING_TYPE_MAP.get(key, "offstreet_parking_unknown")


def map_osm_access_status(
    access_tag: Any, motorcar_tag: Any = None, *,
    motor_vehicle_tag: Any = None, vehicle_tag: Any = None,
) -> str:
    """Use the most specific tag applicable to cars, even when its value is unknown."""
    tag = _first_text(motorcar_tag, motor_vehicle_tag, vehicle_tag, access_tag)
    return _OSM_ACCESS_MAP.get(_norm(tag), "unknown")


def map_osm_pricing_status(fee_tag: Any) -> str:
    """Map OSM ``fee`` tags; unset tags remain ``unknown``."""
    key = _norm(fee_tag)
    if key == "no":
        return "free"
    if key == "yes":
        return "paid"
    return "unknown"


def _conditions(row: dict, tags: dict, keys: tuple[str, ...]) -> str | None:
    findings = []
    for key in keys:
        if condition := _first_text(row.get(key), tags.get(key)):
            findings.append(f"{key}={condition}")
    return " | ".join(findings) or None


def _osm_rate(value: Any) -> str | None:
    rate = _text(value)
    return rate if rate and rate.casefold() not in {"yes", "no"} else None


def _osm_dependencies():
    try:
        import osmium
        from shapely import wkb
        from shapely.geometry import LineString, Point, Polygon, shape
        from shapely.ops import unary_union
    except ImportError as exc:
        raise DataLoadError(
            "OSM parking extraction requires the optional 'osm' extra: pip install '.[osm]'"
        ) from exc
    return osmium, wkb, LineString, Polygon, Point, shape, unary_union


def extract_osm_parking(
    pbf_path: str | Path = DEFAULT_PBF,
    *,
    boundary: dict[str, Any] | None = None,
    download: bool = False,
    expected_sha256: str | None = None,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Extract Seattle ``amenity=parking`` features offline from a BBBike PBF snapshot."""
    osmium, wkb, LineString, Polygon, Point, shape, unary_union = _osm_dependencies()
    from shapely.errors import GEOSException
    from shapely.prepared import prep

    path = Path(pbf_path)
    source_meta = ensure_pbf(path, download=download, expected_sha256=expected_sha256)

    city_geom = None
    if boundary is not None:
        try:
            geoms = [shape(feat["geometry"]) for feat in boundary["features"]]
            if not geoms or any(
                g.geom_type not in {"Polygon", "MultiPolygon"} or not g.is_valid or g.is_empty
                for g in geoms
            ):
                raise ValueError("Boundary must contain valid Polygon/MultiPolygon features")
            city_geom = unary_union(geoms)
        except (KeyError, TypeError, ValueError) as exc:
            raise DataLoadError(f"Invalid Seattle boundary: {exc}") from exc

    factory = osmium.geom.WKBFactory()
    records: dict[str, dict[str, Any]] = {}
    boundaries: list[Any] = []

    class ParkingCollector(osmium.SimpleHandler):
        """Osmium stream handler extracting Seattle parking facilities and boundary."""

        def _save(
            self,
            obj: Any,
            kind: str,
            identifier: int,
            point: Any = None,
            area_geom: Any = None,
        ) -> None:
            tags = dict(obj.tags)
            if tags.get("amenity") != "parking":
                return
            key = f"osm:{kind}/{identifier}"
            street = " ".join(
                tags[k] for k in ("addr:housenumber", "addr:street") if tags.get(k)
            )
            address = tags.get("addr:full") or street or None
            row = {
                "source_id": key,
                "osm_type": kind,
                "osm_id": str(identifier),
                "name": _text(tags.get("name")) or _text(tags.get("operator")) or "OSM Parking",
                "operator": _text(tags.get("operator")),
                "address": _text(address),
                "latitude": point.y if point is not None else None,
                "longitude": point.x if point is not None else None,
                "facility_type": map_osm_parking_type(tags.get("parking")),
                "access_status": map_osm_access_status(
                    tags.get("access"), tags.get("motorcar"),
                    motor_vehicle_tag=tags.get("motor_vehicle"), vehicle_tag=tags.get("vehicle"),
                ),
                "pricing_status": map_osm_pricing_status(tags.get("fee")),
                "capacity": _parse_capacity(tags.get("capacity")),
                "operating_hours": _text(tags.get("opening_hours")),
                "parking_rate": _osm_rate(tags.get("charge")),
                "updated_at": str(obj.timestamp),
                "osm_tags": tags,
                "_polygon": area_geom,
            }
            prev = records.get(key)
            if prev is None or (area_geom is not None and prev.get("_polygon") is None):
                records[key] = row

        def node(self, node: Any) -> None:
            """Record an OSM node tagged `amenity=parking`."""
            if dict(node.tags).get("amenity") == "parking":
                pt = Point(node.location.lon, node.location.lat) if node.location.valid() else None
                self._save(node, "node", node.id, point=pt)

        def way(self, way: Any) -> None:
            """Extract polygon or line geometry for an OSM parking way."""
            if dict(way.tags).get("amenity") != "parking":
                return
            pt, geom = None, None
            try:
                coords = [(n.lon, n.lat) for n in way.nodes]
                if way.is_closed() and len(coords) >= 4:
                    poly = Polygon(coords)
                    if poly.is_valid and not poly.is_empty:
                        geom = poly
                        pt = poly.representative_point()
                elif len(coords) >= 2:
                    pt = LineString(coords).interpolate(0.5, normalized=True)
            except (RuntimeError, ValueError, GEOSException):
                pass
            self._save(way, "way", way.id, point=pt, area_geom=geom)

        def relation(self, relation: Any) -> None:
            """Record an OSM parking relation awaiting area resolution."""
            self._save(relation, "relation", relation.id)

        def area(self, area: Any) -> None:
            """Capture Seattle boundary polygon or multipolygon parking area."""
            tags = dict(area.tags)
            is_city = (
                city_geom is None
                and tags.get("boundary") == "administrative"
                and tags.get("admin_level") == "8"
                and tags.get("name") == "Seattle"
            )
            if not is_city and tags.get("amenity") != "parking":
                return
            try:
                geom = wkb.loads(factory.create_multipolygon(area), hex=True)
                if not geom.is_valid or geom.is_empty:
                    return
                if is_city:
                    boundaries.append(geom)
                else:
                    kind = "way" if area.from_way() else "relation"
                    self._save(
                        area,
                        kind,
                        area.orig_id(),
                        point=geom.representative_point(),
                        area_geom=geom,
                    )
            except (RuntimeError, ValueError, GEOSException):
                return

    try:
        ParkingCollector().apply_file(str(path), locations=True)
    except (RuntimeError, OSError, ValueError) as exc:
        raise DataLoadError(f"Could not parse OSM parking extract {path}: {exc}") from exc

    if city_geom is None:
        if len(boundaries) != 1:
            raise DataLoadError("Expected one complete Seattle administrative polygon in the PBF")
        city_geom = boundaries[0]

    prepared_city = prep(city_geom)
    in_city: list[dict[str, Any]] = []
    for row in records.values():
        coords = _coordinate_pair((row["latitude"], row["longitude"]))
        if coords is not None and prepared_city.covers(Point(coords[1], coords[0])):
            in_city.append(row)
    return in_city, source_meta


def _capacity_conflict(sdot_cap: int | None, osm_cap: int | None) -> dict[str, int] | None:
    if sdot_cap is None or osm_cap is None or sdot_cap <= 0 or osm_cap <= 0:
        return None
    diff = abs(sdot_cap - osm_cap)
    if diff > 10 and (diff / max(sdot_cap, osm_cap)) > 0.25:
        return {"sdot": sdot_cap, "osm": osm_cap}
    return None


def _specific_name_agreement(sdot_name: str | None, osm_name: str | None) -> bool:
    s_specific = _strip_operator_words(sdot_name)
    o_specific = _strip_operator_words(osm_name)
    if not s_specific or not o_specific:
        return False
    s_lots = _extract_lot_numbers(sdot_name)
    o_lots = _extract_lot_numbers(osm_name)
    if s_lots and o_lots and s_lots != o_lots:
        return False
    return s_specific == o_specific or (
        min(len(s_specific), len(o_specific)) >= 6
        and (s_specific in o_specific or o_specific in s_specific)
    )


def _point_inside_osm(lat: float, lon: float, osm: dict[str, Any]) -> bool:
    poly = osm.get("_polygon")
    if poly is None:
        return False
    try:
        from shapely.geometry import Point

        return bool(poly.covers(Point(lon, lat)))
    except Exception:
        return False


def _is_candidate_match(sdot: dict[str, Any], osm: dict[str, Any]) -> str | None:
    """Return match basis if conservative multi-signal rules agree, else None.

    Operator-brand similarity alone (e.g. 'Diamond Parking' or 'U-Park') is never
    sufficient. Requires either normalized street-address agreement within 150 m
    (without conflicting lot numbers), or polygon containment/25 m proximity
    paired with specific facility name/lot-number agreement.
    """
    s_coords = _coordinate_pair((sdot.get("latitude"), sdot.get("longitude")))
    o_coords = _coordinate_pair((osm.get("latitude"), osm.get("longitude")))
    if s_coords is None or o_coords is None:
        return None
    dist = calculate_distance(s_coords, o_coords)
    if dist > 150.0:
        return None

    s_lots = _extract_lot_numbers(sdot.get("name"))
    o_lots = _extract_lot_numbers(osm.get("name"))
    if s_lots and o_lots and s_lots != o_lots:
        return None

    s_addr = _norm_address(sdot.get("address"))
    o_addr = _norm_address(osm.get("address"))
    if s_addr and o_addr and s_addr == o_addr:
        return "address_and_proximity"

    inside = _point_inside_osm(s_coords[0], s_coords[1], osm)
    if (inside or dist <= 25.0) and _specific_name_agreement(sdot.get("name"), osm.get("name")):
        return "polygon_and_specific_name" if inside else "proximity_and_specific_name"
    return None


def _normalize_sdot_input(sdot_raw: pd.DataFrame) -> list[dict[str, Any]]:
    rows = []
    for row in sdot_raw.to_dict("records"):
        if (_text(row.get("OUTOFSERV")) or "").upper() in {"Y", "YES", "TRUE", "1"}:
            continue
        source_id = _first_text(row.get("source_id"), row.get("OBJECTID"))
        buslic_id = _first_text(row.get("BUSLIC_ID"), row.get("sdot_buslic_id"))
        raw_type = _first_text(row.get("facility_type"), row.get("FAC_TYPE"))
        ftype = (
            raw_type
            if raw_type in {"car_parking_lot", "parking_garage", "offstreet_parking_unknown"}
            else "parking_garage"
            if _norm(raw_type) in {"garage", "parking garage"}
            else "car_parking_lot"
            if _norm(raw_type) in {"surface lot", "surface_lot"}
            else "offstreet_parking_unknown"
        )
        rate = _text(row.get("parking_rate"))
        rows.append(
            {
                "facility_id": _text(row.get("facility_id"))
                or (f"seattle_offstreet:{source_id}" if source_id else None),
                "source_id": source_id,
                "sdot_buslic_id": buslic_id,
                "name": _first_text(
                    row.get("name"),
                    row.get("FAC_NAME"),
                    row.get("DEA_FACILITY_NAME"),
                    row.get("OP_NAME"),
                ),
                "address": _first_text(row.get("address"), row.get("DEA_FACILITY_ADDRESS")),
                "latitude": row.get("latitude"),
                "longitude": row.get("longitude"),
                "facility_type": ftype,
                "capacity": _parse_capacity(
                    row.get("capacity") if "capacity" in row else row.get("DEA_STALLS")
                ),
                "parking_rate": rate,
                "operating_hours": _text(row.get("operating_hours")),
                "restrictions": _text(row.get("restrictions")),
                "updated_at": _text(row.get("updated_at")),
                "pricing_status": "paid" if rate else "unknown",
            }
        )
    return rows


def load_parking_curation(path: Path) -> dict[str, dict[str, str]]:
    """Load operator-confirmed decisions keyed by the exact normalized facility ID."""
    fields = {
        "expected_name", "verification_url", "verified_at", "access_status",
        "pricing_status", "parking_rate", "restrictions", "address",
    }
    reviewed_access = {"public", "permissive", "customers", "permit", "unknown"}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(data, dict):
            raise ValueError("Expected an object keyed by facility ID")
        for facility_id, entry in data.items():
            optional = {"expected_point", "expected_address", "facility_type", "display_name"}
            if not facility_id.strip() or not isinstance(entry, dict) or (
                set(entry) - optional not in (
                    fields, fields | {"duplicate_id", "duplicate_name", "duplicate_address"},
                )
            ):
                raise ValueError(f"Missing or unexpected fields for {facility_id}")
            if not all(isinstance(value, str) and value.strip() for value in entry.values()):
                raise ValueError(f"Evidence fields must be nonempty strings for {facility_id}")
            if "expected_point" in entry and _coordinate_pair(
                tuple(float(part) for part in entry["expected_point"].split(","))
            ) is None:
                raise ValueError(f"Invalid expected point for {facility_id}")
            if "facility_type" in entry and (
                entry["facility_type"] not in {"parking_garage", "car_parking_lot"}
                or "expected_address" not in entry
            ):
                raise ValueError(f"Invalid facility type or missing address for {facility_id}")
            url = urlsplit(entry["verification_url"])
            if url.scheme != "https" or not url.hostname:
                raise ValueError(f"Expected an HTTPS evidence URL for {facility_id}")
            if date.fromisoformat(entry["verified_at"]).isoformat() != entry["verified_at"]:
                raise ValueError(f"Expected an ISO verification date for {facility_id}")
            if entry["access_status"] not in reviewed_access:
                raise ValueError(f"Invalid reviewed parking access for {facility_id}")
            if entry["pricing_status"] not in {"paid", "free_with_validation", "free", "unknown"}:
                raise ValueError(f"Invalid reviewed parking pricing for {facility_id}")
        return data
    except (OSError, ValueError) as exc:
        raise DataLoadError(f"Cannot read parking evidence {path}: {exc}") from exc


def _apply_parking_curation(
    rows: list[dict[str, Any]], evidence: dict[str, dict[str, str]],
) -> list[dict[str, str]]:
    by_id = {row["facility_id"]: row for row in rows}
    skipped = []
    for facility_id, entry in evidence.items():
        row = by_id.get(facility_id)
        if (
            not row or _norm(row["name"]) != _norm(entry["expected_name"])
            or ("expected_point" in entry and calculate_distance(
                (row["latitude"], row["longitude"]),
                tuple(float(part) for part in entry["expected_point"].split(",")),
            ) > 40)
            or ("expected_address" in entry
                and _norm(row["address"]) != _norm(entry["expected_address"]))
            or ("facility_type" in entry and row["facility_type"] not in
                {"offstreet_parking_unknown", entry["facility_type"]})
        ):
            skipped.append({
                "facility_id": facility_id, "review_reason": "curation_identity_mismatch",
            })
            continue
        provenance = json.loads(row["source_provenance"])
        if (
            row["conflict_details"] or provenance.get("access_conditions")
            or row["access_status"] in {"private", "prohibited"}
            or (row["access_status"] in {"permit", "customers"}
                and entry["access_status"] in {"public", "permissive"})
        ):
            skipped.append({
                "facility_id": facility_id, "review_reason": "curation_source_conflict",
            })
            continue
        if duplicate_id := entry.get("duplicate_id"):
            other = by_id.get(duplicate_id)
            if (
                other and other is not row and other in rows and duplicate_id not in evidence
                and other["facility_type"] == row["facility_type"]
                and calculate_distance(
                    (other["latitude"], other["longitude"]), (row["latitude"], row["longitude"])
                ) <= 30
                and other["access_status"] == "unknown" and not other["conflict_details"]
                and _norm(other["name"]) == _norm(entry["duplicate_name"])
                and _norm(other["address"]) == _norm(entry["duplicate_address"])
                and _norm(row["address"]) == _norm(entry["address"])
            ):
                skipped.append({**other, "review_reason": "operator_confirmed_duplicate",
                                "canonical_id": facility_id})
                rows.remove(other)
                provenance["duplicate_id"] = duplicate_id
                if other["capacity"] != row["capacity"]:
                    row["capacity"] = None
            else:
                skipped.append({"facility_id": duplicate_id,
                                "review_reason": "duplicate_identity_mismatch"})
        provenance.update({key: entry[key] for key in ("verification_url", "verified_at")})
        row.update({
            key: entry[key] for key in (
                "access_status", "pricing_status", "parking_rate", "restrictions", "address",
            )
        })
        if "display_name" in entry:
            provenance["notes"] = f"Original source name: {row['name']}"
            row["name"] = entry["display_name"]
        if "facility_type" in entry:
            row["facility_type"] = entry["facility_type"]
        row["verification_status"] = "manually_verified"
        row["source_provenance"] = json.dumps(provenance, sort_keys=True)
    return skipped


def resolve_offstreet_parking(
    sdot_raw: pd.DataFrame,
    osm_candidates: list[dict[str, Any]] | pd.DataFrame,
    *,
    curation: dict[str, dict[str, str]] | None = None,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Conservatively resolve SDOT off-street rows against offline OSM parking features.

    - Keeps raw SDOT and OSM identifiers separate via ``source_provenance``.
    - Never infers ``public`` access or ``free`` pricing from missing tags.
    - Quarantines 1:N / N:1 collisions and capacity/type conflicts as ``conflict_flagged``.
    - Excludes explicit ``private`` and ``prohibited`` facilities from clean output.
    """
    sdot_rows = _normalize_sdot_input(sdot_raw)
    osm_list = (
        osm_candidates.to_dict("records")
        if isinstance(osm_candidates, pd.DataFrame)
        else [dict(item) for item in osm_candidates]
    )

    clean_rows: list[dict[str, Any]] = []
    review_rows: list[dict[str, Any]] = []

    valid_sdot: list[dict[str, Any]] = []
    seen_sdot_ids: set[str] = set()
    seen_sdot_loc: set[tuple[str, str, float, float]] = set()
    # A classified row must reserve the ID and location before its unclassified duplicate.
    preferred_order = sorted(
        sdot_rows, key=lambda row: row["facility_type"] == "offstreet_parking_unknown",
    )
    for sdot in preferred_order:
        coords = _coordinate_pair((sdot.get("latitude"), sdot.get("longitude")))
        if not sdot.get("source_id") or not sdot.get("name") or coords is None:
            review_rows.append({**sdot, "review_reason": "invalid_sdot_identity_or_coordinates"})
            continue
        if sdot.get("capacity") == 0:
            review_rows.append({**sdot, "review_reason": "zero_capacity_non_facility"})
            continue
        if sdot["source_id"] in seen_sdot_ids:
            review_rows.append({**sdot, "review_reason": "duplicate_sdot_id"})
            continue
        loc_key = (
            _norm(sdot["name"]),
            _norm(sdot.get("address")),
            round(coords[0], 5),
            round(coords[1], 5),
        )
        if sdot.get("address") and loc_key in seen_sdot_loc:
            review_rows.append({**sdot, "review_reason": "duplicate_sdot_location"})
            continue
        seen_sdot_ids.add(sdot["source_id"])
        if sdot.get("address"):
            seen_sdot_loc.add(loc_key)
        sdot["latitude"], sdot["longitude"] = coords
        valid_sdot.append(sdot)

    valid_osm: list[dict[str, Any]] = []
    seen_osm_ids: set[str] = set()
    for idx, osm in enumerate(osm_list):
        coords = _coordinate_pair((osm.get("latitude"), osm.get("longitude")))
        source_id = _text(osm.get("source_id"))
        if not source_id or coords is None:
            review_rows.append(_clean_review_record(osm, "invalid_osm_identity_or_coordinates"))
            continue
        if source_id in seen_osm_ids:
            review_rows.append(_clean_review_record(osm, "duplicate_osm_id"))
            continue
        seen_osm_ids.add(source_id)
        embedded_tags = osm.get("osm_tags")
        tags = embedded_tags if isinstance(embedded_tags, dict) else {}
        # Keep curb features out of off-street matching, even when their
        # addresses coincide with an SDOT garage. Street data is loaded separately.
        parking_tag = (_first_text(tags.get("parking"), osm.get("parking")) or "").casefold()
        if parking_tag in {"street_side", "lane", "on_kerb", "half_on_kerb", "shoulder"}:
            review_rows.append(_clean_review_record(osm, "street_parking_out_of_scope"))
            continue
        if parking_tag == "no":
            review_rows.append(_clean_review_record(osm, "explicit_no_parking"))
            continue
        motorcar = _first_text(osm.get("motorcar"), tags.get("motorcar"))
        motor_vehicle = _first_text(osm.get("motor_vehicle"), tags.get("motor_vehicle"))
        vehicle = _first_text(osm.get("vehicle"), tags.get("vehicle"))
        general = _first_text(osm.get("access"), tags.get("access"))
        access = map_osm_access_status(
            general, motorcar, motor_vehicle_tag=motor_vehicle, vehicle_tag=vehicle,
        )
        if all(tag is None for tag in (general, motorcar, motor_vehicle, vehicle)):
            access = _text(osm.get("access_status")) or access
        access_conditions = _conditions(osm, tags, _CONDITIONAL_ACCESS_TAGS)
        price_conditions = _conditions(osm, tags, _CONDITIONAL_PRICE_TAGS)
        if access_conditions and access not in {"private", "prohibited"}:
            access = "unknown"
        item = {
            **osm,
            "_idx": idx,
            "latitude": coords[0],
            "longitude": coords[1],
            "facility_type": _text(osm.get("facility_type"))
            or map_osm_parking_type(osm.get("parking")),
            "access_status": access,
            "access_conditions": access_conditions,
            "price_conditions": price_conditions,
            "pricing_status": "unknown" if price_conditions else (
                _text(osm.get("pricing_status"))
                or map_osm_pricing_status(_first_text(osm.get("fee"), tags.get("fee")))
            ),
            "parking_rate": None if price_conditions else _osm_rate(
                _first_text(osm.get("charge"), tags.get("charge"), osm.get("parking_rate"))
            ),
            "capacity": _parse_capacity(osm.get("capacity")),
        }
        valid_osm.append(item)

    sdot_to_osm: dict[int, list[tuple[int, str]]] = defaultdict(list)
    osm_to_sdot: dict[int, list[int]] = defaultdict(list)
    for si, sdot in enumerate(valid_sdot):
        s_lat, s_lon = sdot["latitude"], sdot["longitude"]
        d_lat = 0.002
        d_lon = 0.002 / max(0.1, math.cos(math.radians(s_lat)))
        for oi, osm in enumerate(valid_osm):
            if abs(s_lat - osm["latitude"]) > d_lat:
                continue
            lon_diff = abs(((s_lon - osm["longitude"] + 180.0) % 360.0) - 180.0)
            if lon_diff > d_lon:
                continue
            basis = _is_candidate_match(sdot, osm)
            if basis is not None:
                sdot_to_osm[si].append((oi, basis))
                osm_to_sdot[oi].append(si)

    matched_osm_indices: set[int] = set()
    for si, sdot in enumerate(valid_sdot):
        links = sdot_to_osm.get(si, [])
        provenance: dict[str, Any] = {
            "sdot_object_id": sdot["source_id"],
            "sdot_buslic_id": sdot.get("sdot_buslic_id"),
            "sdot_updated_at": sdot.get("updated_at"),
        }
        conflicts: dict[str, Any] = {}
        ftype = sdot["facility_type"]
        access = "unknown"
        pricing = sdot["pricing_status"]
        rate = sdot["parking_rate"]
        capacity = sdot["capacity"]
        verification = (
            "source_verified" if ftype != "offstreet_parking_unknown" else "unverified"
        )

        if len(links) == 1:
            oi, basis = links[0]
            osm = valid_osm[oi]
            matched_osm_indices.add(oi)
            provenance["osm_id"] = osm["source_id"]
            provenance["osm_updated_at"] = osm.get("updated_at")
            provenance["notes"] = f"Matched via {basis}"
            provenance.update({key: osm[key] for key in _CONDITION_FIELDS if osm[key]})

            if len(osm_to_sdot[oi]) > 1:
                conflicts["collision"] = {
                    "type": "N:1",
                    "sdot_count": len(osm_to_sdot[oi]),
                }
            cap_diff = _capacity_conflict(capacity, osm["capacity"])
            if cap_diff is not None:
                conflicts["capacity"] = cap_diff
            if capacity is None and osm["capacity"] is not None:
                capacity = osm["capacity"]

            if ftype == "offstreet_parking_unknown":
                ftype = osm["facility_type"]
            elif (
                osm["facility_type"] != "offstreet_parking_unknown"
                and ftype != osm["facility_type"]
            ):
                conflicts["facility_type"] = {"sdot": ftype, "osm": osm["facility_type"]}

            access = osm["access_status"]
            if osm["price_conditions"]:
                pricing, rate = "unknown", None
            elif pricing == "unknown":
                pricing = osm["pricing_status"]
                rate = osm["parking_rate"]
            verification = (
                "conflict_flagged" if conflicts else
                "unverified" if osm["access_conditions"] else
                "cross_source_matched"
            )
        elif len(links) > 1:
            for oi, _ in links:
                matched_osm_indices.add(oi)
            conflicts["collision"] = {
                "type": "1:N",
                "osm_ids": [valid_osm[oi]["source_id"] for oi, _ in links],
            }
            restricted_ids = [
                valid_osm[oi]["source_id"] for oi, _ in links
                if valid_osm[oi]["access_status"] in {"private", "prohibited"}
            ]
            if restricted_ids:
                conflicts["restricted_candidates"] = restricted_ids
                review_rows.append({
                    **sdot,
                    "source_provenance": json.dumps(provenance, sort_keys=True),
                    "conflict_details": json.dumps(conflicts, sort_keys=True),
                    "review_reason": "conflict_flagged",
                })
                continue
            verification = "conflict_flagged"

        if access in {"private", "prohibited"}:
            review_rows.append(
                {
                    **sdot,
                    "access_status": access,
                    "source_provenance": json.dumps(provenance, sort_keys=True),
                    "review_reason": "excluded_private_or_prohibited",
                }
            )
            continue

        if conflicts:
            review_rows.append(
                {
                    **sdot,
                    "source_provenance": json.dumps(provenance, sort_keys=True),
                    "conflict_details": json.dumps(conflicts, sort_keys=True),
                    "review_reason": "conflict_flagged",
                }
            )

        clean_rows.append(
            {
                "facility_id": sdot["facility_id"],
                "facility_type": ftype,
                "name": sdot["name"],
                "latitude": sdot["latitude"],
                "longitude": sdot["longitude"],
                "address": sdot.get("address"),
                "capacity": capacity,
                "parking_rate": rate,
                "operating_hours": sdot.get("operating_hours"),
                "restrictions": sdot.get("restrictions"),
                "route_ids": None,
                "source": "City of Seattle / SDOT",
                "source_id": sdot["source_id"],
                "updated_at": sdot.get("updated_at"),
                "access_status": access,
                "verification_status": verification,
                "pricing_status": pricing,
                "source_provenance": json.dumps(provenance, sort_keys=True),
                "conflict_details": json.dumps(conflicts, sort_keys=True) if conflicts else None,
            }
        )

    for oi, osm in enumerate(valid_osm):
        if oi in matched_osm_indices:
            continue
        if osm["access_status"] in {"private", "prohibited"}:
            review_rows.append(_clean_review_record(osm, "excluded_private_or_prohibited"))
            continue
        provenance = {
            "osm_id": osm["source_id"],
            "osm_updated_at": osm.get("updated_at"),
        }
        provenance.update({key: osm[key] for key in _CONDITION_FIELDS if osm[key]})
        verification = (
            "source_verified"
            if osm["facility_type"] != "offstreet_parking_unknown"
            and osm["access_status"] != "unknown"
            else "unverified"
        )
        clean_rows.append(
            {
                "facility_id": f"osm_parking:{osm['source_id']}",
                "facility_type": osm["facility_type"],
                "name": _text(osm.get("name")) or "OSM Parking",
                "latitude": osm["latitude"],
                "longitude": osm["longitude"],
                "address": osm.get("address"),
                "capacity": osm["capacity"],
                "parking_rate": osm.get("parking_rate"),
                "operating_hours": osm.get("operating_hours"),
                "restrictions": None,
                "route_ids": None,
                "source": "OpenStreetMap",
                "source_id": osm["source_id"],
                "updated_at": osm.get("updated_at"),
                "access_status": osm["access_status"],
                "verification_status": verification,
                "pricing_status": osm["pricing_status"],
                "source_provenance": json.dumps(provenance, sort_keys=True),
                "conflict_details": None,
            }
        )

    if curation:
        review_rows.extend(_apply_parking_curation(clean_rows, curation))
    clean_df = pd.DataFrame(clean_rows, columns=PARKING_V2_COLUMNS, dtype=object).astype(
        PARKING_V2_DTYPES
    )
    review_df = pd.DataFrame(review_rows)
    return clean_df, review_df


def filter_recommended_parking(
    parking_df: pd.DataFrame,
    *,
    include_restricted: bool = True,
    include_unverified: bool = False,
) -> pd.DataFrame:
    """Filter Parking V2 rows according to access and verification eligibility rules."""
    if parking_df.empty:
        return parking_df.copy()
    access = parking_df["access_status"].astype("string").fillna("unknown")
    verification = parking_df["verification_status"].astype("string").fillna("unverified")
    mask = ~access.isin(["private", "prohibited"])
    if not include_restricted:
        mask &= ~access.isin(["customers", "permit"])
    if not include_unverified:
        mask &= ~access.isin(["unknown"])
        mask &= ~verification.isin(["unverified", "conflict_flagged"])
    return parking_df.loc[mask].copy()
