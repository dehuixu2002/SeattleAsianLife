"""Filter normalized places and return records ready for presentation."""

from __future__ import annotations

from typing import cast

import pandas as pd

from .geospatial import _coordinate_pair, _nonnegative_number, calculate_distance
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


def search_places(
    places: pd.DataFrame,
    keyword: str | None = None,
    category: PlaceCategory | None = None,
    cuisine: str | None = None,
    max_price: float | None = None,
    origin: tuple[float, float] | None = None,
    max_distance_m: float | None = None,
) -> SearchResult:
    """Combine literal keyword, exact category/cuisine, budget and proximity filters.

    A radius requires an origin. With an origin alone, unlocated places sort last.
    Unknown prices are kept as None and excluded when max_price is supplied.
    Without an origin, input order is preserved.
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
    if (max_price is not None and not _nonnegative_number(max_price)) or (
        max_distance_m is not None and (center is None or not _nonnegative_number(max_distance_m))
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
        selected = selected[match]
    for field, value in (("category", category_key), ("cuisine", cuisine)):
        if value is not None:
            actual = selected[field].astype("string").str.strip().str.casefold()
            selected = selected[actual == value.strip().casefold()]
    if max_price is not None:
        prices = pd.to_numeric(selected["price"], errors="coerce")
        selected = selected[prices.notna() & (prices >= 0) & (prices <= max_price)]

    records = result["places"]
    if center is not None:
        result.update(origin=center, distance_caveat=DISTANCE_CAVEAT)
    for row in selected.loc[:, list(PLACES_COLUMNS)].to_dict("records"):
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
        record = {key: None if pd.isna(value) else value for key, value in row.items()}
        record["latitude"], record["longitude"] = coords if coords is not None else (None, None)
        if center is not None:
            record["distance_m"] = distance
        records.append(cast(PlaceSearchRecord, record))
    if center is not None:
        records.sort(key=_distance_key)
    if records:
        result.update(status="results", total_count=len(records))
    return result


def _distance_key(place: PlaceSearchRecord) -> float:
    distance = place.get("distance_m")
    return distance if distance is not None else float("inf")
