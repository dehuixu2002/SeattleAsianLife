"""DST-aware OpenStreetMap opening_hours evaluator for Seattle (`America/Los_Angeles`)."""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Literal
from zoneinfo import ZoneInfo

SEATTLE_TZ = ZoneInfo("America/Los_Angeles")
CLOSING_SOON_MINUTES = 45

_DAY_INDEX: dict[str, int] = {
    "Mo": 0,
    "Tu": 1,
    "We": 2,
    "Th": 3,
    "Fr": 4,
    "Sa": 5,
    "Su": 6,
}
_DAY_LABELS = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")
_WEEKDAY_SET = frozenset(_DAY_INDEX)
_UNSUPPORTED_TOKEN_RE = re.compile(
    r"\b(?:PH|SH|Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec|"
    r"sunrise|sunset|dawn|dusk|easter|week)\b|\+|\"|\(|\)|\[|\]",
    re.IGNORECASE,
)
_TIME_SPAN_RE = re.compile(
    r"^([01]\d|2[0-4]):([0-5]\d)\s*-\s*([01]\d|2[0-4]):([0-5]\d)$"
)
_DAY_PART_RE = re.compile(
    r"^(Mo|Tu|We|Th|Fr|Sa|Su)(?:-(Mo|Tu|We|Th|Fr|Sa|Su))?$"
)


@dataclass(frozen=True)
class OpeningHoursEvaluation:
    """Evaluated open/closed status and readable today/next opening context."""

    status: Literal["open", "closed", "unknown"]
    closing_soon: bool = False
    today_hours: str | None = None
    next_open: str | None = None


def _to_minutes(hour_str: str, minute_str: str) -> int | None:
    hour = int(hour_str)
    minute = int(minute_str)
    if hour == 24 and minute != 0:
        return None
    return hour * 60 + minute


def _format_minute_of_day(minute_of_day: int) -> str:
    minute_of_day %= 1440
    hour, minute = divmod(minute_of_day, 60)
    suffix = "AM" if hour < 12 else "PM"
    hour12 = hour % 12 or 12
    return f"{hour12}:{minute:02d} {suffix}"


def _expand_days(selector: str) -> list[int] | None:
    days: list[int] = []
    for raw_part in selector.split(","):
        part = raw_part.strip()
        match = _DAY_PART_RE.fullmatch(part)
        if not match:
            return None
        start = _DAY_INDEX[match.group(1)]
        end = _DAY_INDEX[match.group(2)] if match.group(2) else start
        idx = start
        while True:
            if idx not in days:
                days.append(idx)
            if idx == end:
                break
            idx = (idx + 1) % 7
    return days


def _parse_time_spans(expr: str) -> list[tuple[int, int]] | None:
    spans: list[tuple[int, int]] = []
    for raw_span in expr.split(","):
        span_text = raw_span.strip()
        match = _TIME_SPAN_RE.fullmatch(span_text)
        if not match:
            return None
        start = _to_minutes(match.group(1), match.group(2))
        end = _to_minutes(match.group(3), match.group(4))
        if start is None or end is None or start == end:
            return None
        spans.append((start, end))
    return spans or None


def _build_weekly_schedule(raw: str) -> dict[int, list[tuple[int, int]]] | None:
    """Parse supported OSM opening_hours rules into per-weekday minute intervals.

    Returns ``None`` whenever any clause uses unsupported holiday, seasonal,
    solar, open-ended, or ambiguous expressions so callers preserve ``unknown``.
    """
    text = raw.strip()
    if not text or _UNSUPPORTED_TOKEN_RE.search(text):
        return None

    schedule: dict[int, list[tuple[int, int]]] = {}
    for raw_clause in text.split(";"):
        clause = raw_clause.strip()
        if not clause:
            continue
        if clause.casefold() in ("off", "closed"):
            for day in range(7):
                schedule[day] = []
            continue

        # Check explicit selector prefix like "Mo-Fr ..." or "Mo,We-Su ..."
        parts = clause.split(None, 1)
        if len(parts) == 2 and parts[0][:2] in _WEEKDAY_SET and (
            parts[1].casefold() in ("off", "closed")
            or parts[1][0].isdigit()
        ):
            days = _expand_days(parts[0])
            if days is None:
                return None
            rhs = parts[1].strip()
        elif parts[0][0].isdigit():
            days = list(range(7))
            rhs = clause
        else:
            # Handle comma-spaced lists before times like "Tu-Fr 11:00-15:00" or "Sa, Su 12:00-21:30"
            match = re.match(
                r"^((?:Mo|Tu|We|Th|Fr|Sa|Su)(?:\s*[-,]\s*(?:Mo|Tu|We|Th|Fr|Sa|Su))*)\s+(.+)$",
                clause,
            )
            if not match:
                return None
            days = _expand_days(match.group(1).replace(" ", ""))
            if days is None:
                return None
            rhs = match.group(2).strip()

        if rhs.casefold() in ("off", "closed"):
            for day in days:
                schedule[day] = []
        else:
            spans = _parse_time_spans(rhs)
            if spans is None:
                return None
            for day in days:
                schedule[day] = list(spans)

    return schedule if schedule else None


def evaluate_opening_hours(
    opening_hours: object,
    *,
    now: datetime | None = None,
) -> OpeningHoursEvaluation:
    """Evaluate an OSM ``opening_hours`` string in Seattle local time (`America/Los_Angeles`).

    Handles ``24/7``, weekday/weekend ranges, multiple intervals, overnight ranges,
    closed days (``off``), and DST transitions cleanly. Missing, unsupported,
    holiday-dependent (``PH``), or ambiguous rules always yield ``status="unknown"``.

    Args:
        opening_hours: Raw OSM ``opening_hours`` field value from a place record.
        now: Optional reference timestamp (converted to ``America/Los_Angeles``).
            Defaults to the current local wall clock time in Seattle.

    Returns:
        OpeningHoursEvaluation summarizing open/closed/unknown state and labels.
    """
    if opening_hours is None or not isinstance(opening_hours, str):
        return OpeningHoursEvaluation(status="unknown")
    cleaned = opening_hours.strip()
    if not cleaned:
        return OpeningHoursEvaluation(status="unknown")
    if cleaned == "24/7":
        return OpeningHoursEvaluation(
            status="open",
            closing_soon=False,
            today_hours="Open 24 hours",
        )

    local_now = (now or datetime.now(SEATTLE_TZ)).astimezone(SEATTLE_TZ)
    schedule = _build_weekly_schedule(cleaned)
    if schedule is None:
        return OpeningHoursEvaluation(status="unknown")

    today = local_now.weekday()
    yesterday = (today - 1) % 7
    now_minute = local_now.hour * 60 + local_now.minute

    today_spans = schedule.get(today)
    yesterday_spans = schedule.get(yesterday)

    # First check active overnight spillover from yesterday's schedule.
    if yesterday_spans is not None:
        for start, end in yesterday_spans:
            if end < start and now_minute < end:
                today_label = _format_day_spans(today_spans)
                return OpeningHoursEvaluation(
                    status="open",
                    closing_soon=(end - now_minute) <= CLOSING_SOON_MINUTES,
                    today_hours=today_label,
                )

    if today_spans is None:
        return OpeningHoursEvaluation(status="unknown")

    today_label = _format_day_spans(today_spans)
    for start, end in today_spans:
        effective_end = end if end > start else end + 1440
        if start <= now_minute < effective_end:
            return OpeningHoursEvaluation(
                status="open",
                closing_soon=(effective_end - now_minute) <= CLOSING_SOON_MINUTES,
                today_hours=today_label,
            )

    next_open = _find_next_open(schedule, today, now_minute)
    return OpeningHoursEvaluation(
        status="closed",
        closing_soon=False,
        today_hours=today_label,
        next_open=next_open,
    )


def _format_day_spans(spans: list[tuple[int, int]] | None) -> str | None:
    if spans is None:
        return None
    if not spans:
        return "Closed today"
    return ", ".join(
        f"{_format_minute_of_day(start)} – {_format_minute_of_day(end)}"
        for start, end in spans
    )


def _find_next_open(
    schedule: dict[int, list[tuple[int, int]]],
    today: int,
    now_minute: int,
) -> str | None:
    for offset in range(7):
        day = (today + offset) % 7
        spans = schedule.get(day)
        if not spans:
            continue
        for start, _end in sorted(spans):
            if offset == 0 and start > now_minute:
                return f"Opens at {_format_minute_of_day(start)}"
            if offset > 0:
                prefix = "tomorrow" if offset == 1 else _DAY_LABELS[day]
                return f"Opens {prefix} {_format_minute_of_day(start)}"
    return None
