"""Public inspection history and latest-event view models."""

from __future__ import annotations

import math
from decimal import Decimal, InvalidOperation
from numbers import Real
from typing import Any

import pandas as pd

from .models import (
    INSPECTION_DISCLAIMER,
    INSPECTIONS_COLUMNS,
    MATCHES_COLUMNS,
    InspectionEvent,
    InspectionHistoryResult,
    InspectionSummary,
    validate_required_columns,
)

SOURCE = "Public Health - Seattle & King County"


def _value(value: Any) -> Any:
    if pd.isna(value):
        return None
    if isinstance(value, Real) and not math.isfinite(value):
        return None
    return value.item() if hasattr(value, "item") else value


_EVENT_FIELDS = (
    "establishment_id",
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
)


def _canonical_event_value(value: Any, field: str) -> str | None:
    if pd.isna(value):
        return None
    if field == "inspection_score":
        try:
            number = Decimal(str(value))
        except (InvalidOperation, ValueError):
            number = None
        if number is not None:
            if number.is_finite():
                return "0" if number == 0 else str(number.normalize())
            return str(number)
    if isinstance(value, str):
        normalized = " ".join(value.casefold().split())
        return normalized or None
    return str(value)


def _has_event_conflict(group: pd.DataFrame) -> bool:
    """Whether rows sharing an event key disagree on an event-level field."""
    for field in _EVENT_FIELDS:
        if field not in group:
            continue
        values = {_canonical_event_value(value, field) for value in group[field]}
        values.discard(None)
        if len(values) > 1:
            return True
    return False


def _coalesced_event_value(group: pd.DataFrame, field: str) -> Any:
    """Return the first stable, known value after event rows have been sorted."""
    for value in group[field]:
        if _canonical_event_value(value, field) is not None:
            return value
    return None


def _events(rows: pd.DataFrame) -> tuple[list[InspectionEvent], bool]:
    events: list[InspectionEvent] = []
    serials = rows.inspection_serial_num.astype("string")
    has_serial = serials.notna() & serials.str.strip().ne("")
    withheld_conflict = bool((~has_serial).any())
    rows = rows.loc[has_serial].copy()
    rows["inspection_serial_num"] = serials.loc[has_serial]
    for (establishment, serial), group in rows.groupby(
        ["establishment_id", "inspection_serial_num"], sort=False, dropna=False
    ):
        if _has_event_conflict(group):
            withheld_conflict = True
            continue

        # All event-level values agree (allowing case/whitespace differences). Sort
        # by the full row to make the representative and violation list independent
        # of input order. Row-generated IDs are excluded because cleaning assigns
        # their numeric suffixes in source order.
        ordered = group.copy()
        sort_columns = [column for column in ordered.columns if column != "inspection_id"]
        ordered["_stable_sort"] = (
            ordered[sort_columns].astype("string").fillna("").agg("\x1f".join, axis=1)
        )
        ordered = ordered.sort_values("_stable_sort", kind="stable")
        event_values = {
            field: _coalesced_event_value(ordered, field) for field in _EVENT_FIELDS
        }
        date = pd.to_datetime(event_values["inspection_date"], errors="coerce")
        source = next(
            (_value(value) for value in ordered.source if _value(value) is not None),
            None,
        )
        violations = [
            {
                "violation_type": _value(row.violation_type),
                "violation_description": _value(row.violation_description),
                "violation_points": _value(row.violation_points),
            }
            for row in ordered.itertuples()
            if (str(_value(row.violation_type) or "").strip()
                or str(_value(row.violation_description) or "").strip()
                or _value(row.violation_points) not in (None, 0))
        ]
        event: InspectionEvent = {
            # The event identity is establishment + source serial; row-level
            # generated IDs can change when violation rows are reordered.
            "inspection_id": f"{establishment}__{serial}",
            "establishment_id": str(event_values["establishment_id"]),
            "inspection_serial_num": str(serial),
            "business_name": str(event_values["business_name"] or ""),
            "inspection_date": date.strftime("%Y-%m-%d") if not pd.isna(date) else "",
            "inspection_result": str(event_values["inspection_result"] or ""),
            "violations": violations,
            "source": str(SOURCE if source is None else source),
        }
        for field in (
            "address",
            "city",
            "zip_code",
            "inspection_type",
            "inspection_score",
            "grade",
            "inspection_closed_business",
        ):
            event[field] = _value(event_values[field])
        events.append(event)
    events.sort(
        key=lambda event: (
            event["inspection_date"],
            event["establishment_id"],
            event["inspection_serial_num"],
        ),
        reverse=True,
    )
    return events, withheld_conflict


def get_inspection_history(
    place_id: str,
    inspections: pd.DataFrame,
    matches: pd.DataFrame,
) -> InspectionHistoryResult:
    """Group confirmed visits without modifying the input or querying the county.

    Args:
        place_id (str): Stable ID of the selected location.
        inspections (pd.DataFrame): Clean county rows, possibly several per visit.
        matches (pd.DataFrame): Place-to-establishment links and review states.

    Returns:
        InspectionHistoryResult: Match state, disclaimer and newest-first events.
        Unconfirmed links yield no visits. Missing details leave an empty list.
    """
    base: InspectionHistoryResult = {
        "place_id": str(place_id),
        "status": "error",
        "match_status": "unmatched",
        "source": SOURCE,
        "disclaimer": INSPECTION_DISCLAIMER,
        "inspections": [],
    }
    try:
        validate_required_columns(matches, MATCHES_COLUMNS, "matches")
        validate_required_columns(inspections, INSPECTIONS_COLUMNS, "inspections")
        matched = matches[matches.place_id.astype("string") == str(place_id)]
        if matched.empty:
            base.update(status="unavailable", message="No inspection match is available.")
            return base
        decisions = matched[["match_status", "establishment_id"]].drop_duplicates()
        if len(decisions) > 1:
            base.update(
                status="uncertain",
                match_status="uncertain",
                message="Multiple conflicting match records exist for this place.",
            )
            return base
        match = matched.iloc[0]
        status = str(match.match_status)
        base["match_status"] = status
        if status == "uncertain":
            base.update(
                status="uncertain",
                message=(
                    "Candidate establishment match is ambiguous and withheld from "
                    "confirmed inspection display."
                ),
            )
            return base
        establishment_id = (
            "" if pd.isna(match.establishment_id) else str(match.establishment_id).strip()
        )
        if status != "confirmed" or not establishment_id:
            base.update(
                status="unavailable",
                match_status="unmatched",
                message="No confirmed inspection match is available.",
            )
            return base
        base["establishment_id"] = establishment_id
        rows = inspections[
            inspections.establishment_id.astype("string").str.strip() == establishment_id
        ]
        events, withheld_conflict = _events(rows)
        base.update(status="available" if events else "unavailable", inspections=events)
        if withheld_conflict:
            base["message"] = (
                "Inspection events with missing identifiers or conflicting source details "
                "were withheld."
            )
        elif not events:
            base["message"] = "No inspection records are available for this establishment."
        return base
    except Exception as exc:
        base.update(
            status="error",
            message="Inspection history could not be validated.",
            error_detail=str(exc),
        )
        return base


def get_latest_inspection(
    place_id: str,
    inspections: pd.DataFrame,
    matches: pd.DataFrame,
) -> InspectionSummary:
    """Read the most recent confirmed event without writing to either input.

    Args:
        place_id (str): Stable ID of the selected location.
        inspections (pd.DataFrame): Normalized visit and violation records.
        matches (pd.DataFrame): Establishment links keyed by place ID.

    Returns:
        InspectionSummary: Latest available visit or None, match state and disclaimer.
    """
    history = get_inspection_history(place_id, inspections, matches)
    return {
        "place_id": history["place_id"],
        "status": history["status"],
        "match_status": history["match_status"],
        "source": history["source"],
        "disclaimer": history["disclaimer"],
        "latest_inspection": history["inspections"][0] if history["inspections"] else None,
        **(
            {"establishment_id": history["establishment_id"]}
            if "establishment_id" in history
            else {}
        ),
        **({"message": history["message"]} if "message" in history else {}),
        **({"error_detail": history["error_detail"]} if "error_detail" in history else {}),
    }
