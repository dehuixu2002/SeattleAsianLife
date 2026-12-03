"""Offline CSV/JSON readers and provenance-aware place snapshot loading."""

import csv
import json
from collections.abc import Mapping
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

from SeattleAsianLife.models import (
    PLACES_DTYPES,
    PLACES_REQUIRED_RAW_COLUMNS,
    DataLoadError,
    SourceMetadata,
    validate_required_columns,
)


def read_csv_records(
    source: str | Path,
    dtypes: Mapping[str, str] | None = None,
) -> pd.DataFrame:
    """Read a local UTF-8 CSV without losing IDs or literal ``NA`` strings.

    Unspecified dtypes default to nullable strings. Explicit dtype mappings are
    applied only to present columns; conversion and malformed-row errors raise
    DataLoadError. Empty cells become pd.NA, including in header-only tables.
    """
    try:
        with Path(source).open("r", encoding="utf-8-sig", newline="") as file:
            reader = csv.reader(file, strict=True)
            columns = next(reader, [])
            if not columns or any(not column.strip() for column in columns):
                raise ValueError("CSV requires nonblank column names")
            if len(set(columns)) != len(columns):
                raise ValueError("CSV contains duplicate column names")
            records = []
            for row in reader:
                if not row:
                    continue
                if len(row) != len(columns):
                    raise ValueError(f"Wrong number of fields at CSV line {reader.line_num}")
                records.append(row)
        frame = pd.DataFrame(records, columns=columns, dtype="string").replace("", pd.NA)
        return frame.astype({key: value for key, value in (dtypes or {}).items() if key in frame})
    except (OSError, csv.Error, UnicodeError, TypeError, ValueError, OverflowError) as exc:
        raise DataLoadError(f"Could not read CSV {source!s}: {exc}") from exc


def load_places(source: str | Path) -> tuple[pd.DataFrame, SourceMetadata]:
    """Load a canonical CSV/JSON table or cached Nominatim jsonv2 result array.

    Raw scalar fields remain nullable strings so cleaning can report invalid
    numeric rows individually. No network requests or file writes occur here.
    """
    from SeattleAsianLife.place_snapshots import resolve_place_source

    source_path, provenance = resolve_place_source(Path(source))
    suffix = source_path.suffix.lower()

    if suffix == ".csv":
        raw_df = read_csv_records(source_path)
    elif suffix == ".json":
        raw_df = read_json_records(source_path)

        if {"osm_type", "osm_id"} & set(raw_df.columns):
            raw_df = _nominatim_places(raw_df)
        for column in PLACES_DTYPES:
            if column in raw_df.columns:
                if raw_df[column].map(lambda value: isinstance(value, (dict, list))).any():
                    raise DataLoadError(f"Expected scalar values in place column {column!r}")
                # Preserve invalid booleans until row validation; never turn an
                # identifier True or a website False into apparently valid text.
                if raw_df[column].map(pd.api.types.is_bool).any():
                    raw_df[column] = raw_df[column].astype(object)
                else:
                    raw_df[column] = raw_df[column].astype("string").replace("", pd.NA)
    else:
        raise DataLoadError(f"Unsupported place file format {suffix!r}; expected .csv or .json")

    validate_required_columns(
        raw_df,
        PLACES_REQUIRED_RAW_COLUMNS,
        dataset_name="places",
    )

    source_names = sorted(
        {
            value.strip()
            for value in raw_df["source"].dropna()
            if isinstance(value, str) and value.strip()
        }
    )
    source_name = ", ".join(source_names) if source_names else "unknown"
    retrieved = provenance.get("retrieved_at") or provenance.get("source_snapshot", {}).get(
        "snapshot_timestamp"
    )
    if not retrieved:
        try:
            retrieved = datetime.fromtimestamp(
                source_path.stat().st_mtime, timezone.utc
            ).isoformat()
        except OSError as exc:
            raise DataLoadError(f"Cannot read snapshot timestamp for {source_path}: {exc}") from exc

    metadata: SourceMetadata = {
        "source": source_name,
        "format": source_path.suffix.lstrip(".").lower(),
        "retrieved_at": retrieved,
        "record_count": len(raw_df),
    }
    raw_df.attrs["loaded_at"] = datetime.now(timezone.utc).isoformat()
    raw_df.attrs["snapshot_provenance"] = provenance
    if source_names == ["OpenStreetMap"]:
        metadata.update(
            url="https://www.openstreetmap.org/",
            license="ODbL-1.0",
            attribution="© OpenStreetMap contributors",
        )

    return raw_df, metadata


def read_json_records(source: str | Path) -> pd.DataFrame:
    """Read a local JSON object array, preserving numeric identifier spellings.

    JSON integer/float tokens stay strings; nested objects are preserved for
    source-specific adapters. Invalid JSON, non-array roots and scalar rows
    raise DataLoadError. An empty array returns an empty, columnless DataFrame.
    """
    try:
        with Path(source).open("r", encoding="utf-8") as file:
            records = json.load(
                file, parse_int=str, parse_float=str, parse_constant=_reject_json_constant
            )
    except (OSError, UnicodeDecodeError, ValueError) as exc:
        raise DataLoadError(f"Could not read JSON {source!s}: {exc}") from exc

    if not isinstance(records, list) or not all(isinstance(record, dict) for record in records):
        raise DataLoadError(f"Expected a JSON array of objects in {source!s}")

    return pd.DataFrame.from_records(records)


def _reject_json_constant(value: str):
    raise ValueError(f"Invalid JSON numeric constant: {value}")


def _nominatim_places(records: pd.DataFrame) -> pd.DataFrame:
    """Adapt cached jsonv2 objects without guessing prices or Asian affiliation."""
    validate_required_columns(records, ("osm_type", "osm_id", "name", "type"), "Nominatim")
    rows = []
    for record in records.to_dict("records"):
        address = record.get("address")
        tags = record.get("extratags")
        if not isinstance(address, (dict, list)) and pd.isna(address):
            address = {}
        if not isinstance(tags, (dict, list)) and pd.isna(tags):
            tags = {}
        if not isinstance(address, dict) or not isinstance(tags, dict):
            raise DataLoadError("Nominatim address and extratags must be objects")
        osm_type, osm_id = record["osm_type"], record["osm_id"]
        if not isinstance(osm_type, str) or osm_type not in {"node", "way", "relation"}:
            raise DataLoadError("Invalid Nominatim OSM object type")
        if not str(osm_id).isascii() or not str(osm_id).isdigit():
            raise DataLoadError("Invalid Nominatim OSM object identifier")
        for field in ("house_number", "road", "pedestrian", "residential", "footway", "unit"):
            if address.get(field) is not None and not isinstance(address[field], str):
                raise DataLoadError(f"Nominatim address component {field} must be text")
        road = (
            address.get("road")
            or address.get("pedestrian")
            or address.get("residential")
            or address.get("footway")
        )
        street = " ".join(value for value in (address.get("house_number"), road) if value)
        if address.get("unit"):
            street = (street + " unit " + address["unit"]).strip()
        rows.append(
            {
                "name": record["name"],
                "category": record["type"],
                "cuisine": tags.get("cuisine"),
                "address": street or None,
                "city": (
                    address.get("city")
                    or address.get("town")
                    or address.get("village")
                    or address.get("municipality")
                ),
                "zip_code": address.get("postcode"),
                "latitude": record.get("lat"),
                "longitude": record.get("lon"),
                "price": None,
                "website": tags.get("website") or tags.get("contact:website"),
                "opening_hours": tags.get("opening_hours"),
                "source": "OpenStreetMap",
                "source_id": f"osm:{osm_type}/{osm_id}",
                "updated_at": None,
                "source_address": address,
                "osm_tags": tags,
            }
        )
    return pd.DataFrame(rows)
