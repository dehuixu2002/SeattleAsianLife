"""Place classification, normalization, validation and offline snapshot processing."""

import argparse
import json
import math
import re
import sys
import unicodedata
from pathlib import Path
from tempfile import TemporaryDirectory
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
    validate_required_columns(raw_places, PLACES_REQUIRED_RAW_COLUMNS, "places")
    if not raw_places.columns.is_unique or "review_reason" in raw_places.columns:
        raise DataLoadError("Place columns must be unique and must not include review_reason")

    clean_rows, review_rows = [], []
    seen_sources, seen_places, seen_addresses = set(), set(), set()
    for raw in raw_places.to_dict("records"):
        reasons = []
        for column in PLACES_REQUIRED_RAW_COLUMNS:
            value = raw[column]
            if _is_missing(value) or not str(value).strip():
                reasons.append(f"missing_required:{column}")
            elif isinstance(value, (bool, dict, list, tuple, set)):
                reasons.append(f"invalid_required:{column}")
        if reasons:
            review_rows.append({**raw, "review_reason": "; ".join(reasons)})
            continue

        name = normalize_text(raw["name"])
        category = classify_place(raw["category"], raw.get("cuisine"))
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
                if isinstance(value, (dict, list, tuple, set)):
                    reasons.append(f"invalid_{column}")
                else:
                    row[column] = _optional_text(value)
        if reasons:
            review_rows.append({**raw, "review_reason": "; ".join(reasons)})
            continue
        row.update(numbers, name=name, category=category)
        for field, normalizer in (
            ("cuisine", normalize_text),
            ("city", normalize_text),
            ("address", normalize_address),
        ):
            row[field] = _optional_text(raw.get(field), normalizer)
        # Opaque source identifiers are trimmed, never casefolded or transliterated.
        row["source_id"] = str(raw["source_id"]).strip()
        if _is_missing(row["place_id"]):
            row["place_id"] = _place_id(row["source"], row["source_id"])
        identity = (normalize_text(row["source"]), row["source_id"])
        address_key = tuple(
            "" if _is_missing(row[field]) else row[field]
            for field in ("name", "category", "address", "city", "zip_code")
        )
        if identity in seen_sources:
            reasons.append("duplicate_source_id")
        if row["place_id"] in seen_places:
            reasons.append("duplicate_place_id")
        if not _is_missing(row["address"]) and address_key in seen_addresses:
            reasons.append("duplicate_name_address")
        duplicate = bool(reasons)
        if _is_missing(row["latitude"]) or _is_missing(row["longitude"]):
            reasons.append("missing_coordinates")
        if reasons:
            review_rows.append({**raw, "review_reason": "; ".join(reasons)})
        if duplicate:
            continue
        seen_sources.add(identity)
        seen_places.add(row["place_id"])
        if not _is_missing(row["address"]):
            seen_addresses.add(address_key)
        clean_rows.append(row)

    clean = pd.DataFrame(clean_rows, columns=PLACES_COLUMNS).astype(PLACES_DTYPES)
    review = pd.DataFrame(review_rows, columns=[*raw_places.columns, "review_reason"])
    review["review_reason"] = review["review_reason"].astype("string")
    return clean, review


def main(argv: list[str] | None = None) -> int:
    """Validate a local snapshot fully before replacing any processed output."""
    from SeattleAsianLife.data_loader import load_places

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        raw, metadata = load_places(args.source)
        clean, review = clean_places(raw)
        if clean.empty:
            raise DataLoadError("No valid places; existing processed outputs were preserved")
        report = {
            "source_metadata": metadata,
            "input_path": str(args.source),
            "clean_record_count": len(clean),
            "flagged_record_count": len(review),
            "missing_prices": int(clean["price"].isna().sum()),
            "missing_coordinates": int(clean[["latitude", "longitude"]].isna().any(axis=1).sum()),
        }
        args.output_dir.mkdir(parents=True, exist_ok=True)
        with TemporaryDirectory(dir=args.output_dir) as staging:
            staged = Path(staging)
            clean.to_csv(staged / "places_clean.csv", index=False)
            review.to_csv(staged / "places_review.csv", index=False)
            (staged / "places_metadata.json").write_text(
                json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
            )
            for path in sorted(staged.iterdir()):
                path.replace(args.output_dir / path.name)
    except (DataLoadError, OSError) as exc:
        print(f"Place processing failed: {exc}", file=sys.stderr)
        return 1
    print(f"Validated {len(clean)} places; {len(review)} flagged rows. Outputs: {args.output_dir}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
