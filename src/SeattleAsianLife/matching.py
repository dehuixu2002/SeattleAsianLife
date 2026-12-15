"""Conservative matching between normalized places and county establishments."""

from __future__ import annotations

import re
import unicodedata
from datetime import date
from typing import Any
from urllib.parse import urlsplit

import pandas as pd

from .models import MATCHES_COLUMNS, MATCHES_DTYPES, validate_required_columns

_BRAND_STOP_WORDS = frozenset({
    "restaurant", "cafe", "coffee", "tea", "house", "kitchen", "bar", "grill",
    "bistro", "bakery", "inc", "llc", "corp", "co", "ltd", "store", "market",
    "deli", "express", "and", "the", "of",
})


def _strip_ascii_latin_accents(text: str) -> str:
    """Fold Latin combining marks (such as `â -> a`) while keeping Kana dakuten intact."""
    out: list[str] = []
    for char in unicodedata.normalize("NFKD", text):
        if (
            unicodedata.category(char).startswith("M")
            and out
            and out[-1].isascii()
            and out[-1].isalpha()
        ):
            continue
        out.append(char)
    return unicodedata.normalize("NFKC", "".join(out))


def _brand_variants(raw_name: object) -> list[tuple[set[str], str]]:
    """Extract normalized brand token sets from full names and `DBA` aliases."""
    if pd.isna(raw_name):
        return []
    raw_text = str(raw_name)
    segments = [raw_text] + re.split(r"\bdba\b", raw_text, flags=re.IGNORECASE)[1:]
    variants: list[tuple[set[str], str]] = []
    for segment in segments:
        cleaned = re.sub(r"\([^)]*\)", " ", segment)
        cleaned = re.sub(r"#\s*\d+", " ", cleaned)
        cleaned = _strip_ascii_latin_accents(_normalize(cleaned))
        tokens = [token for token in cleaned.split() if token not in _BRAND_STOP_WORDS]
        if not tokens:
            tokens = cleaned.split()
        if tokens:
            variants.append((set(tokens), " ".join(tokens)))
    return variants


def _brands_match_at_verified_address(
    place_variants: list[tuple[set[str], str]],
    business_variants: list[tuple[set[str], str]],
) -> bool:
    """Return True when two business brands match by exact text or >=2-token containment."""
    for p_tokens, p_str in place_variants:
        for b_tokens, b_str in business_variants:
            if p_str == b_str:
                return True
            if (
                len(p_tokens) >= 2
                and len(b_tokens) >= 2
                and (p_tokens <= b_tokens or b_tokens <= p_tokens)
            ):
                return True
    return False


def _normalize(value: object) -> str:
    if pd.isna(value):
        return ""
    # Compatibility normalization makes composed/decomposed spellings compare
    # equally without discarding meaningful combining marks (for example,
    # Japanese dakuten distinguishes か from が).
    text = unicodedata.normalize("NFKC", str(value)).casefold()
    text = unicodedata.normalize("NFKC", text)
    characters = []
    for character in text:
        if character.isalnum() or unicodedata.category(character).startswith("M"):
            characters.append(character)
        else:
            characters.append(" ")
    return re.sub(r"\s+", " ", "".join(characters)).strip()


def _zip_code(value: object) -> str:
    """Normalize US ZIP and ZIP+4 codes to their 5-digit primary postal prefix."""
    normalized = _normalize(value)
    match = re.match(r"^(\d{5})\s+\d{4}$", normalized)
    return match.group(1) if match else normalized


def _address(value: object) -> str:
    result = _normalize(value)
    # Common street suffix and directional abbreviations should not block exact matches.
    aliases = {
        "street": "st",
        "avenue": "ave",
        "boulevard": "blvd",
        "road": "rd",
        "drive": "dr",
        "place": "pl",
        "north": "n",
        "south": "s",
        "east": "e",
        "west": "w",
        "northeast": "ne",
        "northwest": "nw",
        "southeast": "se",
        "southwest": "sw",
    }
    unit_designators = {"unit", "suite", "ste", "apt", "rm", "room"}
    tokens = [aliases.get(word, word) for word in result.split()]
    cleaned: list[str] = []
    for index, word in enumerate(tokens):
        if word in unit_designators and index + 1 < len(tokens):
            continue
        cleaned.append(word)
    return " ".join(cleaned)


def _latest_business_observations(inspections: pd.DataFrame) -> pd.DataFrame:
    """Return latest address observations, keeping same-date conflicts ambiguous.

    County establishment IDs can span moves. Matching uses the latest dated
    inspection location, while history retains each event's own source address.
    If multiple locations are equally recent, none is considered authoritative.
    """
    establishment_ids = inspections.establishment_id.astype("string").str.strip()
    valid_ids = establishment_ids.notna() & establishment_ids.ne("")
    frame = inspections.loc[valid_ids].copy()
    if frame.empty:
        frame["_name"] = pd.Series(dtype="string")
        frame["_address"] = pd.Series(dtype="string")
        frame["_city"] = pd.Series(dtype="string")
        frame["_zip"] = pd.Series(dtype="string")
        frame["_ambiguous_location"] = pd.Series(dtype="bool")
        return frame
    # IDs are identifiers, but surrounding whitespace is a common CSV artifact.
    # Blank IDs cannot establish identity and must never be confirmable.
    frame["establishment_id"] = establishment_ids.loc[valid_ids]
    frame["_name"] = frame.business_name.map(_normalize)
    frame["_address"] = frame.address.map(_address)
    frame["_city"] = frame.get("city", pd.Series("", index=frame.index)).map(_normalize)
    frame["_zip"] = frame.get("zip_code", pd.Series("", index=frame.index)).map(_zip_code)
    identity = ["_name", "_address", "_city", "_zip"]

    if "inspection_date" in frame:
        frame["_inspection_date"] = pd.to_datetime(
            frame.inspection_date, errors="coerce", utc=True
        )
    else:
        frame["_inspection_date"] = pd.NaT

    observations: list[dict[str, Any]] = []
    for _, group in frame.groupby("establishment_id", sort=False):
        distinct = group.drop_duplicates(identity)
        ambiguous = False
        if len(distinct) == 1:
            latest = distinct
        elif group["_inspection_date"].isna().any():
            # An undated row could be newer than any dated address observation.
            latest = distinct
            ambiguous = True
        else:
            latest_date = group["_inspection_date"].max()
            latest = group[group["_inspection_date"] == latest_date].drop_duplicates(identity)
            ambiguous = len(latest) != 1

        for _, row in latest.iterrows():
            observation = row.to_dict()
            observation["_ambiguous_location"] = ambiguous
            observations.append(observation)
    return pd.DataFrame(observations)


def match_inspections(places: pd.DataFrame, inspections: pd.DataFrame) -> pd.DataFrame:
    """Match places to businesses using current, city-qualified identity evidence.

    A confirmed match requires a unique latest name, street address, and city
    observation. Known ZIP code disagreement blocks confirmation. Name-only,
    address-only, missing-city, and tied latest-location candidates stay uncertain.
    """
    validate_required_columns(places, ("place_id", "name", "address"), "places")
    validate_required_columns(
        inspections, ("establishment_id", "business_name", "address"), "inspections"
    )
    businesses = _latest_business_observations(inspections)
    business_name_tokens = (
        [
            (est_id, set(b_name.split()))
            for est_id, b_name in zip(businesses["establishment_id"], businesses["_name"])
            if pd.notna(est_id) and b_name
        ]
        if not businesses.empty
        else []
    )
    rows = []
    for place in places.to_dict("records"):
        name, address = _normalize(place.get("name")), _address(place.get("address"))
        city, zip_code = _normalize(place.get("city")), _zip_code(place.get("zip_code"))
        by_name = businesses[businesses["_name"] == name] if name else businesses.iloc[0:0]
        by_address = (
            businesses[businesses["_address"] == address] if address else businesses.iloc[0:0]
        )
        candidate_ids = set(by_name.establishment_id.dropna()) | set(
            by_address.establishment_id.dropna()
        )

        exact = businesses.iloc[0:0]
        if name and address and city:
            zip_matches = (
                True
                if not zip_code
                else businesses["_zip"].eq("") | businesses["_zip"].eq(zip_code)
            )
            exact = businesses[
                (businesses["_name"] == name)
                & (businesses["_address"] == address)
                & (businesses["_city"] == city)
                & zip_matches
            ]
        exact_ids = set(exact.establishment_id.dropna())
        confirmed_ids = set(
            exact.loc[~exact["_ambiguous_location"], "establishment_id"].dropna()
        )

        if len(exact_ids) == 1 and len(confirmed_ids) == 1:
            establishment_id = str(next(iter(confirmed_ids)))
            status, method, score = "confirmed", "exact_name_address_city", 1.0
        elif len(exact_ids) > 1 or exact_ids:
            establishment_id = None
            status, method, score = "uncertain", "ambiguous_candidates", 0.0
        elif len(candidate_ids) > 1:
            establishment_id = None
            status, method, score = "uncertain", "ambiguous_candidates", 0.0
        elif len(candidate_ids) == 1:
            establishment_id = None
            status, method, score = "uncertain", "partial_name_or_address", 0.68
        else:
            # A close name candidate with a different street number can be reviewed,
            # but it is never confirmable from the name alone.
            place_tokens = set(name.split())
            if len(place_tokens) >= 2:
                for est_id, business_tokens in business_name_tokens:
                    if len(business_tokens) >= 2 and (
                        place_tokens <= business_tokens or business_tokens <= place_tokens
                    ):
                        candidate_ids.add(est_id)
            if len(candidate_ids) == 1:
                establishment_id = None
                status, method, score = "uncertain", "partial_name_or_address", 0.68
            elif len(candidate_ids) > 1:
                establishment_id = None
                status, method, score = "uncertain", "ambiguous_candidates", 0.0
            else:
                establishment_id = None
                status, method, score = "unmatched", "none", 0.0
        rows.append(
            {
                "place_id": place["place_id"],
                "establishment_id": establishment_id,
                "match_status": status,
                "match_method": method,
                "match_score": score,
            }
        )
    result = pd.DataFrame(rows, columns=MATCHES_COLUMNS)
    for column, dtype in MATCHES_DTYPES.items():
        result[column] = result[column].astype(dtype)
    return result


def apply_reviewed_aliases(
    places: pd.DataFrame, inspections: pd.DataFrame, matches: pd.DataFrame,
    aliases: dict[str, dict[str, str]],
) -> tuple[pd.DataFrame, dict[str, str]]:
    """Confirm cited branch aliases only while both source identities remain unique."""
    result = matches.copy()
    skipped = {}
    fields = {
        "name", "business_name", "address", "city", "zip_code", "establishment_id",
        "reference_url", "verified_at",
    }
    if not isinstance(aliases, dict):
        raise ValueError("Inspection evidence must be keyed by place ID")
    addresses = places.address.map(_address)
    county_addresses = inspections.address.map(_address)
    for place_id, rule in aliases.items():
        if (
            not isinstance(rule, dict) or set(rule) != fields
            or not all(isinstance(v, str) and v.strip() for v in rule.values())
            or not rule["reference_url"].startswith("https://")
            or not urlsplit(rule["reference_url"]).hostname
            or date.fromisoformat(rule["verified_at"]).isoformat() != rule["verified_at"]
        ):
            raise ValueError(f"Invalid inspection evidence for {place_id}")
        address = _address(rule["address"])
        est_id = rule["establishment_id"]
        target = result.place_id.eq(place_id)
        branch = places.loc[addresses.eq(address)]
        if (
            not address or len(branch) != 1 or target.sum() != 1
            or str(branch.iloc[0].place_id) != place_id
            or _normalize(branch.iloc[0]["name"]) != _normalize(rule["name"])
            or _normalize(branch.iloc[0].get("city")) != _normalize(rule["city"])
            or _zip_code(branch.iloc[0].get("zip_code")) != _zip_code(rule["zip_code"])
        ):
            skipped[place_id] = "place_identity_changed_or_shared"
            continue
        if (
            str(result.loc[target, "match_status"].iloc[0]) != "uncertain"
            or result.establishment_id.eq(est_id).any()
        ):
            skipped[place_id] = "already_matched_or_ineligible"
            continue
        # Check all historical observations, including moves and shared addresses.
        records = inspections.loc[
            county_addresses.eq(address) | inspections.establishment_id.eq(est_id)
        ]
        if (
            records.empty or not records.establishment_id.eq(est_id).fillna(False).all()
            or not records.address.map(_address).eq(address).all()
            or not records["business_name"]
            .map(_normalize)
            .eq(_normalize(rule["business_name"]))
            .all()
            or not records["city"].map(_normalize).eq(_normalize(rule["city"])).all()
            or not records["zip_code"].map(_zip_code).eq(_zip_code(rule["zip_code"])).all()
        ):
            skipped[place_id] = "county_identity_changed_or_shared"
            continue
        result.loc[target, "establishment_id"] = est_id
        result.loc[target, "match_status"] = "confirmed"
        result.loc[target, "match_method"] = "reviewed_branch_alias"
        result.loc[target, "match_score"] = 1.0
    return result, skipped

def suggest_branch_aliases(
    places: pd.DataFrame, inspections: pd.DataFrame, matches: pd.DataFrame,
) -> list[dict[str, str]]:
    """Suggest uncertain branches for manual review without changing confirmed links.

    Compare normalized trade names only at unique addresses with matching city
    and ZIP. Return IDs and names for inspection against independent evidence.
    """
    addresses = places.address.map(_address)
    uncertain = matches.loc[matches.match_status.eq("uncertain"), "place_id"]
    candidates = places.loc[places.place_id.isin(uncertain) & ~addresses.duplicated(False)]
    history = inspections[
        ["establishment_id", "business_name", "address", "city", "zip_code"]
    ].drop_duplicates().dropna()
    history = history.assign(street=history.address.map(_address))
    unique = history.loc[
        ~history.street.duplicated(False) & ~history.establishment_id.duplicated(False)
        & ~history.establishment_id.isin(matches.establishment_id)
    ].set_index("street")
    proposals = []
    for place in candidates.itertuples():
        street = _address(place.address)
        if not street or street not in unique.index:
            continue
        record = unique.loc[street]
        if not all(
            _normalize(getattr(place, field))
            and _normalize(getattr(place, field)) == _normalize(record[field])
            for field in ("city", "zip_code")
        ):
            continue
        if _brands_match_at_verified_address(
            _brand_variants(place.name), _brand_variants(record.business_name),
        ):
            proposals.append({
                "place_id": place.place_id, "name": place.name,
                "establishment_id": record.establishment_id,
                "business_name": record.business_name, "address": record.address,
            })
    return proposals
