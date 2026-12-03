"""Conservative matching between normalized places and county establishments."""

from __future__ import annotations

import re
import unicodedata

import pandas as pd

from .models import MATCHES_COLUMNS, MATCHES_DTYPES, validate_required_columns


def _normalize(value: object) -> str:
    if pd.isna(value):
        return ""
    text = unicodedata.normalize("NFKD", str(value)).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", " ", text.casefold()).strip()


def _address(value: object) -> str:
    result = _normalize(value)
    # Common street suffix abbreviations should not prevent an otherwise exact match.
    aliases = {"street": "st", "avenue": "ave", "boulevard": "blvd", "road": "rd", "drive": "dr"}
    return " ".join(aliases.get(word, word) for word in result.split())


def match_inspections(places: pd.DataFrame, inspections: pd.DataFrame) -> pd.DataFrame:
    """Match places to businesses using exact normalized name/address evidence.

    Exact name and address uniquely identify a confirmed match. Name-only or
    address-only candidates are retained as uncertain; ties are never selected.
    """
    validate_required_columns(places, ("place_id", "name", "address"), "places")
    validate_required_columns(
        inspections, ("establishment_id", "business_name", "address"), "inspections"
    )
    businesses = inspections.drop_duplicates("establishment_id").copy()
    businesses["_name"] = businesses["business_name"].map(_normalize)
    businesses["_address"] = businesses["address"].map(_address)
    rows = []
    for place in places.to_dict("records"):
        name, address = _normalize(place.get("name")), _address(place.get("address"))
        exact = (
            businesses[(businesses["_name"] == name) & (businesses["_address"] == address)]
            if name and address
            else businesses.iloc[0:0]
        )
        by_name = businesses[businesses["_name"] == name] if name else businesses.iloc[0:0]
        by_address = (
            businesses[businesses["_address"] == address] if address else businesses.iloc[0:0]
        )
        candidate_ids = set(by_name.establishment_id.dropna()) | set(
            by_address.establishment_id.dropna()
        )
        if not candidate_ids:
            # A close business-name candidate with a different street number or
            # abbreviated storefront name is reviewable, but never confirmable.
            for _, business in businesses.iterrows():
                place_tokens = set(name.split())
                business_tokens = set(business["_name"].split())
                if min(len(place_tokens), len(business_tokens)) >= 2 and (
                    place_tokens <= business_tokens or business_tokens <= place_tokens
                ):
                    candidate_ids.add(business["establishment_id"])
        if len(exact) == 1:
            establishment_id = str(exact.iloc[0].establishment_id)
            status, method, score = "confirmed", "exact_name_address", 1.0
        elif len(exact) > 1 or len(candidate_ids) > 1:
            establishment_id = None
            status, method, score = "uncertain", "ambiguous_candidates", 0.0
        elif len(candidate_ids) == 1:
            establishment_id = None
            status, method, score = "uncertain", "partial_name_or_address", 0.68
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
