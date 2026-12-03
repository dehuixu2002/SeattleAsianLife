"""Public inspection history and latest-event view models."""

from __future__ import annotations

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
    return None if pd.isna(value) else value.item() if hasattr(value, "item") else value


def _events(rows: pd.DataFrame) -> list[InspectionEvent]:
    events: list[InspectionEvent] = []
    for serial, group in rows.groupby("inspection_serial_num", sort=False, dropna=False):
        first = group.iloc[0]
        date = pd.to_datetime(first.inspection_date, errors="coerce")
        violations = [
            {
                "violation_type": _value(row.violation_type),
                "violation_description": _value(row.violation_description),
                "violation_points": _value(row.violation_points),
            }
            for row in group.itertuples()
        ]
        event: InspectionEvent = {
            "inspection_id": str(first.inspection_id),
            "establishment_id": str(first.establishment_id),
            "inspection_serial_num": str(serial),
            "business_name": str(first.business_name),
            "inspection_date": date.strftime("%Y-%m-%d") if not pd.isna(date) else "",
            "inspection_result": str(first.inspection_result),
            "violations": violations,
            "source": str(first.source or SOURCE),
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
            event[field] = _value(getattr(first, field))
        events.append(event)
    return sorted(events, key=lambda event: event["inspection_date"], reverse=True)


def get_inspection_history(
    place_id: str,
    inspections: pd.DataFrame,
    matches: pd.DataFrame,
) -> InspectionHistoryResult:
    """Return grouped, newest-first inspection history for a confirmed match."""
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
        if status != "confirmed" or pd.isna(match.establishment_id):
            base.update(
                status="unavailable",
                match_status="unmatched",
                message="No confirmed inspection match is available.",
            )
            return base
        establishment_id = str(match.establishment_id)
        base["establishment_id"] = establishment_id
        rows = inspections[inspections.establishment_id.astype("string") == establishment_id]
        events = _events(rows)
        base.update(status="available" if events else "unavailable", inspections=events)
        if not events:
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
    """Return the newest confirmed inspection while retaining missing-state semantics."""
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
