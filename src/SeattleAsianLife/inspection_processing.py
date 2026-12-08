"""Loading and normalization for King County food inspection snapshots."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pandas as pd

from .models import (
    INSPECTIONS_COLUMNS,
    INSPECTIONS_DTYPES,
    INSPECTIONS_REQUIRED_RAW_COLUMNS,
    KING_COUNTY_RAW_COLUMNS,
    KING_COUNTY_RAW_DTYPES,
    DataLoadError,
    SourceMetadata,
    validate_required_columns,
)

INSPECTION_SOURCE = "Public Health - Seattle & King County"
INSPECTION_URL = "https://data.kingcounty.gov/resource/r878-4sxa"


def _read_json_records(path: Path) -> pd.DataFrame:
    """Read supported Socrata JSON arrays and JSON-lines snapshots."""
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
        if isinstance(payload, dict):
            payload = payload.get("data", payload.get("results", payload))
        if isinstance(payload, list):
            return pd.DataFrame(payload)
    except json.JSONDecodeError:
        pass
    try:
        return pd.read_json(path, lines=True, dtype=False)
    except (ValueError, OSError) as exc:
        raise DataLoadError(f"Unable to read inspection JSON snapshot: {path}") from exc


def load_inspections(source: str | Path) -> tuple[pd.DataFrame, SourceMetadata]:
    """Load a local King County CSV/JSON snapshot with IDs preserved as strings.

    Network retrieval is intentionally left to the acquisition workflow: tests and
    normal application runs consume reproducible local snapshots. Because no fetch
    time is stored with these files, ``retrieved_at`` uses the file modification
    time expressed in UTC; it is a local snapshot timestamp proxy.
    """
    path = Path(source)
    if not path.is_file():
        raise DataLoadError(f"Inspection snapshot does not exist: {path}")
    suffix = path.suffix.lower()
    try:
        if suffix == ".csv":
            frame = pd.read_csv(path, dtype=KING_COUNTY_RAW_DTYPES, keep_default_na=True)
            fmt = "csv"
        elif suffix in (".json", ".jsonl", ".ndjson"):
            frame = _read_json_records(path)
            for column, dtype in KING_COUNTY_RAW_DTYPES.items():
                if column in frame.columns:
                    frame[column] = frame[column].astype(dtype)
            fmt = "json"
        else:
            raise DataLoadError(f"Unsupported inspection snapshot format: {suffix or '(none)'}")
    except DataLoadError:
        raise
    except (OSError, ValueError, TypeError) as exc:
        raise DataLoadError(f"Unable to read inspection snapshot: {path}") from exc
    validate_required_columns(frame, INSPECTIONS_REQUIRED_RAW_COLUMNS, "inspections")
    metadata: SourceMetadata = {
        "source": INSPECTION_SOURCE,
        "format": fmt,
        # POSIX mtime is an epoch timestamp; make the UTC interpretation explicit.
        "retrieved_at": datetime.fromtimestamp(path.stat().st_mtime, timezone.utc).isoformat(),
        "record_count": len(frame),
        "url": INSPECTION_URL,
        "license": "Public Domain",
        "attribution": INSPECTION_SOURCE,
    }
    return frame.reindex(columns=KING_COUNTY_RAW_COLUMNS), metadata


def _text(value: Any) -> str | None:
    if pd.isna(value):
        return None
    result = str(value).strip()
    return result or None


def clean_inspections(raw_inspections: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Normalize inspection rows and return invalid/duplicate rows for review."""
    validate_required_columns(raw_inspections, INSPECTIONS_REQUIRED_RAW_COLUMNS, "inspections")
    frame = raw_inspections.copy(deep=True)
    for column, dtype in KING_COUNTY_RAW_DTYPES.items():
        if column in frame.columns and dtype == "string":
            frame[column] = frame[column].astype("string")
    clean_rows: list[dict[str, Any]] = []
    review_rows: list[dict[str, Any]] = []
    seen_rows: set[tuple[str | None, ...]] = set()
    id_counts: dict[str, int] = {}
    for _, source_row in frame.iterrows():
        row = {column: _text(source_row.get(column)) for column in KING_COUNTY_RAW_COLUMNS}
        date = pd.to_datetime(row["inspection_date"], errors="coerce", utc=True)
        reason = None
        if any(
            not row[key] for key in INSPECTIONS_REQUIRED_RAW_COLUMNS if key != "inspection_date"
        ):
            reason = "missing required field"
        elif pd.isna(date):
            reason = "invalid inspection_date"
        serial = row["inspection_serial_num"]
        establishment = row["business_id"]
        # The public serial number identifies an inspection event, while each
        # source row represents one violation. Only byte-for-byte duplicate
        # normalized source records should be removed from that event.
        row_key = tuple(row[column] for column in KING_COUNTY_RAW_COLUMNS)
        if not reason and row_key in seen_rows:
            reason = "duplicate inspection row"
        if reason:
            review_rows.append({**source_row.to_dict(), "review_reason": reason})
            continue
        seen_rows.add(row_key)
        base_id = f"{establishment}__{serial}"
        duplicate_number = id_counts.get(base_id, 0)
        inspection_id = f"{base_id}__{duplicate_number}"
        id_counts[base_id] = duplicate_number + 1
        try:
            score = pd.to_numeric(source_row.get("inspection_score"), errors="coerce")
            points = pd.to_numeric(source_row.get("violation_points"), errors="coerce")
            raw_score = _text(source_row.get("inspection_score"))
            raw_points = _text(source_row.get("violation_points"))
            if (raw_score is not None and pd.isna(score)) or (
                raw_points is not None and pd.isna(points)
            ):
                review_rows.append(
                    {**source_row.to_dict(), "review_reason": "invalid numeric inspection value"}
                )
                continue
            score = None if pd.isna(score) else float(score)
            points = None if pd.isna(points) else float(points)
        except (TypeError, ValueError):
            score = points = None
        clean_rows.append(
            {
                "inspection_id": inspection_id,
                "establishment_id": establishment,
                "inspection_serial_num": serial,
                "business_name": row["name"],
                "address": row["address"],
                "city": row["city"],
                "zip_code": row["zip_code"],
                "inspection_date": date.tz_convert(None).normalize(),
                "inspection_type": row["inspection_type"],
                "inspection_result": row["inspection_result"],
                "inspection_score": score,
                "grade": row["grade"],
                "inspection_closed_business": row["inspection_closed_business"],
                "violation_type": row["violation_type"],
                "violation_description": row["violation_description"],
                "violation_points": points,
                "source": INSPECTION_SOURCE,
            }
        )
    clean = pd.DataFrame(clean_rows, columns=INSPECTIONS_COLUMNS)
    for column, dtype in INSPECTIONS_DTYPES.items():
        clean[column] = clean[column].astype(dtype)
    clean["inspection_date"] = pd.to_datetime(clean["inspection_date"], errors="coerce")
    review = pd.DataFrame(review_rows)
    return clean, review
