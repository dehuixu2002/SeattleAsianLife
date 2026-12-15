"""Filter normalized places and return records ready for presentation."""

from __future__ import annotations

import re
import unicodedata
from datetime import datetime
from typing import cast

import pandas as pd

from .geospatial import _coordinate_pair, _json_scalar, _nonnegative_number, calculate_distance
from .models import (
    DISTANCE_CAVEAT,
    DISTANCE_UNIT,
    PLACE_CATEGORIES,
    PLACES_COLUMNS,
    DataLoadError,
    PlaceCategory,
    PlaceSearchRecord,
    SearchResult,
    validate_required_columns,
)
from .opening_hours import evaluate_opening_hours


def search_places(
    places: pd.DataFrame,
    keyword: str | None = None,
    category: PlaceCategory | None = None,
    cuisine: str | None = None,
    max_price: float | None = None,
    origin: tuple[float, float] | None = None,
    max_distance_m: float | None = None,
    open_now: bool = False,
    now: datetime | None = None,
) -> SearchResult:
    """Combine literal keyword, exact category/token cuisine, budget and proximity filters.

    Multi-valued ``cuisine`` strings separated by semicolons match when any normalized
    token equals the single normalized ``cuisine`` query token. A radius requires an
    origin. With an origin alone, unlocated places sort last. Unknown prices are kept
    as None and excluded when max_price is supplied. Without an origin, input order is
    preserved. This function reads the frame without modifying it or performing I/O.

    Args:
        places (pd.DataFrame): Rows with the canonical place columns.
        keyword (str | None): Literal text in a searchable place field.
        category (PlaceCategory | None): One normalized category.
        cuisine (str | None): One complete cuisine token.
        max_price (float | None): Inclusive upper bound on listed prices.
        origin (tuple[float, float] | None): Latitude and longitude in degrees.
        max_distance_m (float | None): Inclusive straight-line radius in meters.
        open_now (bool): Keep only places whose hours explicitly indicate open.
        now (datetime | None): Time for evaluating hours; defaults to the current time.

    Returns:
        SearchResult: Status, count, matching records and optional distance metadata.
    """
    result: SearchResult = {
        "status": "empty", "total_count": 0, "places": [], "distance_unit": DISTANCE_UNIT,
    }
    center = _coordinate_pair(origin)
    if origin is not None and center is None:
        result.update(status="invalid_origin", message="Origin coordinates are invalid.")
        return result
    if any(value is not None and not isinstance(value, str) for value in (
        keyword, category, cuisine,
    )):
        result.update(status="error", message="Keyword, category and cuisine must be strings.")
        return result
    category_key = category.strip().casefold() if category is not None else None
    if category_key is not None and category_key not in PLACE_CATEGORIES:
        result.update(status="error", message="Unknown place category.")
        return result
    if (
        not isinstance(open_now, bool)
        or (max_price is not None and not _nonnegative_number(max_price))
        or (
            max_distance_m is not None
            and (center is None or not _nonnegative_number(max_distance_m))
        )
    ):
        result.update(
            status="error",
            message="Price and radius must be nonnegative. A radius needs an origin.",
        )
        return result
    try:
        validate_required_columns(places, PLACES_COLUMNS, "places")
    except (DataLoadError, AttributeError) as exc:
        result.update(status="error", message=str(exc))
        return result

    selected = places
    if keyword is not None and (query := keyword.strip().casefold()):
        match = pd.Series(False, index=places.index)
        for field in ("name", "cuisine", "category", "address"):
            match |= places[field].astype("string").str.casefold().str.contains(
                query, regex=False, na=False,
            )
        compact_query = _compact_name_for_search(query)
        if len(compact_query) >= 2:
            match |= places["name"].map(_compact_name_for_search).str.contains(
                compact_query, regex=False, na=False,
            )
        selected = selected[match]
    if category_key is not None:
        actual = selected["category"].astype("string").str.strip().str.casefold()
        selected = selected[actual == category_key]
    if cuisine is not None:
        cuisine_key = _normalize_cuisine_token(cuisine)
        if not cuisine_key:
            selected = selected.iloc[0:0]
        else:
            match = selected["cuisine"].map(lambda value: cuisine_key in _cuisine_tokens(value))
            selected = selected[match.to_numpy(dtype=bool, na_value=False)]
    if max_price is not None:
        prices = pd.to_numeric(selected["price"], errors="coerce")
        selected = selected[prices.notna() & (prices >= 0) & (prices <= max_price)]
    if open_now:
        is_open = selected["opening_hours"].map(
            lambda value: evaluate_opening_hours(value, now=now).status == "open"
        )
        selected = selected[is_open.to_numpy(dtype=bool, na_value=False)]

    records = result["places"]
    if center is not None:
        result.update(origin=center, distance_caveat=DISTANCE_CAVEAT)
    columns = list(PLACES_COLUMNS)
    if "menu_sample" in selected:
        columns.append("menu_sample")
    for row in selected.loc[:, columns].to_dict("records"):
        if any(pd.isna(row[key]) or not str(row[key]).strip() for key in (
            "place_id", "name", "category", "source", "source_id",
        )):
            result.update(status="error", message="A matching place lacks required identity data.")
            records.clear()
            return result
        coords = _coordinate_pair((row["latitude"], row["longitude"]))
        distance = calculate_distance(center, coords) if center and coords else None
        if max_distance_m is not None and (distance is None or distance > max_distance_m):
            continue
        record = {key: _json_scalar(value) for key, value in row.items()}
        record["latitude"], record["longitude"] = coords if coords is not None else (None, None)
        if center is not None:
            record["distance_m"] = distance
        records.append(cast(PlaceSearchRecord, record))
    if center is not None:
        records.sort(key=_distance_key)
    if records:
        result.update(status="results", total_count=len(records))
    return result


def _normalize_cuisine_token(value: str) -> str:
    """Normalize a cuisine token with NFKC, casefolding, and collapsed whitespace."""
    return " ".join(unicodedata.normalize("NFKC", value).casefold().split())


_SEARCH_COLLAPSE_RE = re.compile(r"[\s'’`\-&]+")


def _compact_name_for_search(value: object) -> str:
    """Fold accents and remove spaces/apostrophes so `lams` or `hauhau` match names."""
    if value is None or (pd.api.types.is_scalar(value) and pd.isna(value)):
        return ""
    folded = unicodedata.normalize("NFKD", str(value)).replace("đ", "d").replace("Đ", "D")
    stripped = "".join(ch for ch in folded if unicodedata.category(ch) != "Mn").casefold()
    return _SEARCH_COLLAPSE_RE.sub("", stripped)


def _cuisine_tokens(value: object) -> frozenset[str]:
    """Extract non-empty normalized tokens from a semicolon-delimited cuisine value."""
    if value is None or (pd.api.types.is_scalar(value) and pd.isna(value)):
        return frozenset()
    text = value if isinstance(value, str) else str(value)
    return frozenset(
        token
        for part in text.split(";")
        if (token := _normalize_cuisine_token(part))
    )


def _distance_key(place: PlaceSearchRecord) -> float:
    distance = place.get("distance_m")
    return distance if distance is not None else float("inf")
