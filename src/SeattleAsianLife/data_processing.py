"""Place classification, normalization, validation and offline snapshot processing."""

import argparse
import json
import math
import re
import sys
import unicodedata
from pathlib import Path
from uuid import NAMESPACE_URL, uuid5

import pandas as pd

from SeattleAsianLife.models import (
    PLACE_CATEGORIES,
    PLACES_COLUMNS,
    PLACES_DTYPES,
    PLACES_REQUIRED_RAW_COLUMNS,
    DataLoadError,
    validate_required_columns,
)

_CATEGORY_ALIASES = {
    "fast_food": "restaurant",
    "food_court": "restaurant",
    "café": "cafe",
    "coffee_shop": "cafe",
    "tea_shop": "cafe",
    "supermarket": "grocery",
    "convenience": "grocery",
    "museum": "cultural",
    "arts_centre": "cultural",
    "community_centre": "cultural",
    "bakery": "cafe",
    "confectionery": "cafe",
    "ice_cream": "cafe",
    "tea": "cafe",
    "coffee": "cafe",
    "deli": "restaurant",
}
_ASIAN_CUISINES = {
    "asian",
    "east_asian",
    "southeast_asian",
    "south_asian",
    "central_asian",
    "chinese",
    "japanese",
    "korean",
    "taiwanese",
    "thai",
    "vietnamese",
    "indian",
    "pakistani",
    "bangladeshi",
    "sri_lankan",
    "nepalese",
    "tibetan",
    "burmese",
    "lao",
    "laotian",
    "cambodian",
    "malaysian",
    "indonesian",
    "filipino",
    "singaporean",
    "mongolian",
    "afghan",
    "persian",
    "iranian",
    "turkish",
    "lebanese",
    "syrian",
    "israeli",
    "middle_eastern",
    "uzbek",
    "kazakh",
    "sushi",
    "ramen",
    "udon",
    "soba",
    "dim_sum",
    "dumpling",
    "noodle",
    "noodles",
    "pho",
    "bubble_tea",
    "hotpot",
    "boba",
    "matcha",
    "cantonese",
    "sichuan",
    "szechuan",
    "hunan",
    "fujian",
    "shanghainese",
    "taiwan",
    "teriyaki",
    "banh_mi",
    "korean_barbecue",
    "hunanese",
    "chinese_bakery",
    "dim sum",
    "hong_kong",
    "okinawan",
    "japanese_curry",
    "korean_bbq",
    "asian_fusion",
    "indo-chinese",
    "thai_fusion",
    "chinese_noodles",
    "vietnamese_sandwich",
}
# Neutral tags do not establish geographic affiliation. Curators must establish
# Asian scope for records carrying only these tags or no cuisine.
_NEUTRAL_CUISINES = {"coffee_shop", "tea", "coffee", "dessert", "cake", "ice_cream"}


def _is_missing(value: object) -> bool:
    if isinstance(value, (list, dict, tuple, set)):
        return False
    return bool(pd.isna(value))


def normalize_text(value: str | None) -> str:
    """Return NFKC, casefolded text with collapsed whitespace; missing becomes ''."""
    if _is_missing(value):
        return ""
    return " ".join(unicodedata.normalize("NFKC", str(value)).casefold().split())


def normalize_address(address: str | None) -> str:
    """Normalize text and periods/commas, preserving unit and street numbers."""
    return " ".join(re.sub(r"[,.]", " ", normalize_text(address)).split())


def classify_place(category: str | None, cuisine: str | None = None) -> str | None:
    """Classify a curated Asian snapshot into canonical destination categories.

    Canonical categories and listed OSM aliases are accepted. Explicit cuisine
    tags with no Asian or neutral tag are excluded; semicolon/comma lists may
    contain mixed cuisines. Missing/neutral cuisine requires curator-established
    scope, never a guess from a business name. Unknown categories return None.
    """
    category = normalize_text(category)
    category = _CATEGORY_ALIASES.get(category, category)
    if category not in PLACE_CATEGORIES:
        return None
    cuisines = {
        token.strip().replace(" ", "_")
        for token in re.split("[;,]", normalize_text(cuisine))
        if token.strip()
    }
    if cuisines and not cuisines & _ASIAN_CUISINES and not cuisines <= _NEUTRAL_CUISINES:
        return None
    return category


def normalize_cuisine(value: str | None) -> str:
    """Normalize every comma/semicolon-delimited token; preserve secondary tags.

    Semicolons are the canonical stored separator agreed with PR #34. Token
    spellings (including spaces, underscores and hyphens) are not transliterated.
    Empty/repeated tokens are removed in source order.
    """
    return ";".join(
        dict.fromkeys(
            token
            for part in re.split("[;,]", normalize_text(value))
            if (token := normalize_text(part))
        )
    )


def _optional_text(value: object, normalizer=None):
    if _is_missing(value) or not str(value).strip():
        return pd.NA
    text = " ".join(unicodedata.normalize("NFKC", str(value)).split())
    text = normalizer(text) if normalizer else text
    return text if text else pd.NA


def _optional_number(value: object, field: str) -> tuple[object, str | None]:
    if _is_missing(value) or not str(value).strip():
        return pd.NA, None
    try:
        number = float(value)
    except (TypeError, ValueError, OverflowError):
        return pd.NA, f"invalid_{field}"
    if (
        pd.api.types.is_bool(value)
        or not math.isfinite(number)
        or (field == "price" and number < 0)
    ):
        return pd.NA, f"invalid_{field}"
    return number, None


def _place_id(source: str, source_id: str) -> str:
    osm_id = re.fullmatch(r"osm:(node|way|relation)/(\d+)", source_id)
    if normalize_text(source) == "openstreetmap" and osm_id:
        return f"sal_osm_{osm_id[1]}_{osm_id[2]}"
    key = json.dumps([normalize_text(source), source_id], ensure_ascii=False)
    return f"sal_{uuid5(NAMESPACE_URL, key).hex}"


def clean_places(raw_places: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Return canonical places and original flagged rows with ``review_reason``.

    Missing coordinates are retained and flagged; malformed/out-of-range numeric
    values, missing required fields, unknown categories and duplicates are
    excluded and reported. Source identity is deduplicated first, then exact
    normalized name/address/category/city/postal matches with a nonempty address.
    Caller data is never modified. Existing nonblank place IDs are retained.
    """
    return _clean_places(raw_places, check_cuisine=True)


def _clean_places(
    raw_places: pd.DataFrame, *, check_cuisine: bool
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Normalize and validate rows, optionally applying the generic cuisine filter."""
    validate_required_columns(raw_places, PLACES_REQUIRED_RAW_COLUMNS, "places")
    if not raw_places.columns.is_unique or "review_reason" in raw_places.columns:
        raise DataLoadError("Place columns must be unique and must not include review_reason")

    clean_rows, review_rows, originals = [], [], []
    for raw in raw_places.to_dict("records"):
        reasons = []
        for column in PLACES_REQUIRED_RAW_COLUMNS:
            value = raw[column]
            if _is_missing(value) or not str(value).strip():
                reasons.append(f"missing_required:{column}")
            elif isinstance(value, (bool, dict, list, tuple, set)):
                reasons.append(f"invalid_required:{column}")
        for column, dtype in PLACES_DTYPES.items():
            if (
                dtype == "string"
                and column not in PLACES_REQUIRED_RAW_COLUMNS
                and pd.api.types.is_bool(raw.get(column))
            ):
                reasons.append(f"invalid_{column}")
        if reasons:
            review_rows.append({**raw, "review_reason": "; ".join(reasons)})
            continue

        name = normalize_text(raw["name"])
        category = classify_place(raw["category"], raw.get("cuisine") if check_cuisine else None)
        if category is None:
            normalized = normalize_text(raw["category"])
            reason = (
                "non_asian_cuisine"
                if _CATEGORY_ALIASES.get(normalized, normalized) in PLACE_CATEGORIES
                else "invalid_category"
            )
            reasons.append(reason)
        numbers = {}
        for field in ("latitude", "longitude", "price"):
            numbers[field], error = _optional_number(raw.get(field), field)
            if error:
                reasons.append(error)
        for field, bound in (("latitude", 90), ("longitude", 180)):
            if f"invalid_{field}" in reasons or (
                not _is_missing(numbers[field]) and not -bound <= numbers[field] <= bound
            ):
                if "invalid_coordinates" not in reasons:
                    reasons.append("invalid_coordinates")
        if reasons:
            review_rows.append({**raw, "review_reason": "; ".join(reasons)})
            continue

        row = {column: pd.NA for column in PLACES_COLUMNS}
        for column in PLACES_COLUMNS:
            if column not in numbers:
                value = raw.get(column)
                if pd.api.types.is_bool(value) or isinstance(value, (dict, list, tuple, set)):
                    reasons.append(f"invalid_{column}")
                else:
                    row[column] = _optional_text(value)
        if reasons:
            review_rows.append({**raw, "review_reason": "; ".join(reasons)})
            continue
        row.update(numbers, name=name, category=category)
        for field, normalizer in (
            ("cuisine", normalize_cuisine),
            ("city", normalize_text),
            ("address", normalize_address),
        ):
            row[field] = _optional_text(raw.get(field), normalizer)
        # Opaque source identifiers are trimmed, never casefolded or transliterated.
        row["source_id"] = str(raw["source_id"]).strip()
        if _is_missing(row["place_id"]):
            row["place_id"] = _place_id(row["source"], row["source_id"])
        clean_rows.append(row)
        originals.append(raw)

    clean_rows = _deduplicate(clean_rows, originals, review_rows)

    clean = pd.DataFrame(clean_rows, columns=PLACES_COLUMNS).astype(PLACES_DTYPES)
    review = pd.DataFrame(review_rows, columns=[*raw_places.columns, "review_reason"])
    review["review_reason"] = review["review_reason"].astype("string")
    return clean, review


def _deduplicate(rows: list[dict], originals: list[dict], review: list[dict]) -> list[dict]:
    """Prefer complete agreeing records deterministically; quarantine identity conflicts."""
    from collections import defaultdict

    from .geospatial import calculate_distance

    groups = defaultdict(list)
    for row, original in zip(rows, originals):
        groups[(normalize_text(row["source"]), row["source_id"])].append((row, original))

    def rank(item):
        """Compute deterministic completeness priority key for duplicate records."""
        row = item[0]
        located = not any(_is_missing(row[field]) for field in ("latitude", "longitude"))
        completeness = sum(not _is_missing(value) for value in row.values())
        stable = json.dumps(
            {key: None if _is_missing(value) else value for key, value in row.items()},
            sort_keys=True,
            ensure_ascii=False,
        )
        return -int(located), -completeness, stable

    candidates = []
    for identity in sorted(groups):
        group = sorted(groups[identity], key=rank)
        conflicts = []
        for field in (
            "place_id",
            "name",
            "category",
            "address",
            "city",
            "zip_code",
            "price",
            "website",
            "opening_hours",
        ):
            values = {row[field] for row, _ in group if not _is_missing(row[field])}
            if len(values) > 1:
                conflicts.append(field)
        cuisines = [
            set(str(row["cuisine"]).split(";"))
            for row, _ in group
            if not _is_missing(row["cuisine"])
        ]
        if any(not (left <= right or right <= left) for left in cuisines for right in cuisines):
            conflicts.append("cuisine")
        located = [
            row
            for row, _ in group
            if not any(_is_missing(row[field]) for field in ("latitude", "longitude"))
        ]
        if any(
            calculate_distance(
                (left["latitude"], left["longitude"]),
                (right["latitude"], right["longitude"]),
            )
            > 50
            for index, left in enumerate(located)
            for right in located[index + 1 :]
        ):
            conflicts.append("coordinates")
        if conflicts:
            for _, original in group:
                review.append(
                    {
                        **original,
                        "review_reason": "conflicting_source_records:" + ",".join(conflicts),
                    }
                )
            continue
        chosen, original = group[0]
        chosen = chosen.copy()
        for row, _ in group[1:]:
            for field in PLACES_COLUMNS:
                if (
                    field not in {"latitude", "longitude"}
                    and _is_missing(chosen[field])
                    and not _is_missing(row[field])
                ):
                    chosen[field] = row[field]
            if not _is_missing(row["cuisine"]):
                combined = ";".join(
                    str(item)
                    for item in (chosen["cuisine"], row["cuisine"])
                    if not _is_missing(item)
                )
                chosen["cuisine"] = normalize_cuisine(combined)
        for _, discarded in group[1:]:
            review.append({**discarded, "review_reason": "duplicate_source_id"})
        candidates.append((chosen, original))

    accepted, ids, addresses = [], set(), set()
    for row, original in sorted(candidates, key=rank):
        key = tuple(
            "" if _is_missing(row[field]) else row[field]
            for field in ("name", "category", "address", "city", "zip_code")
        )
        reason = None
        if row["place_id"] in ids:
            reason = "duplicate_place_id"
        elif not _is_missing(row["address"]) and key in addresses:
            reason = "duplicate_name_address"
        if reason:
            review.append({**original, "review_reason": reason})
            continue
        ids.add(row["place_id"])
        if not _is_missing(row["address"]):
            addresses.add(key)
        if _is_missing(row["latitude"]) or _is_missing(row["longitude"]):
            review.append({**original, "review_reason": "missing_coordinates"})
        accepted.append(row)
    return sorted(accepted, key=lambda row: row["place_id"])


def main(argv: list[str] | None = None) -> int:
    """Validate a local snapshot before atomically publishing a complete dataset."""
    from SeattleAsianLife.data_loader import load_places
    from SeattleAsianLife.place_snapshots import publish_places

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        raw, metadata = load_places(args.source)
        clean, review = clean_places(raw)
        report = {
            "source_metadata": metadata,
            "retrieved_at": metadata["retrieved_at"],
            "loaded_at": raw.attrs["loaded_at"],
            "input_path": str(args.source),
            "clean_record_count": len(clean),
            "flagged_record_count": len(review),
            "missing_prices": int(clean["price"].isna().sum()),
            "missing_coordinates": int(clean[["latitude", "longitude"]].isna().any(axis=1).sum()),
        }
        publish_places(args.output_dir, clean, review, report)
    except (DataLoadError, OSError) as exc:
        print(f"Place processing failed: {exc}", file=sys.stderr)
        return 1
    print(f"Validated {len(clean)} places; {len(review)} flagged rows. Outputs: {args.output_dir}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
