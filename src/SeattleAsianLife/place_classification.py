"""Evidence-based triage for uncurated OSM candidates; no name-based ethnicity guesses."""

import json
from datetime import date

from .data_processing import _ASIAN_CUISINES, classify_place, normalize_cuisine, normalize_text
from .geospatial import calculate_distance
from .models import DataLoadError, validate_coordinates

RULES_VERSION = "asian-destinations-v3"
# Generic dishes, drinks and venue types are not geographic evidence by themselves.
_GENERIC = {"noodle", "noodles", "dumpling", "dessert", "tea", "bakery", "fusion", "poke"}
_SPECIFIC = _ASIAN_CUISINES - _GENERIC
_UNRELATED = {
    "italian",
    "mexican",
    "american",
    "french",
    "greek",
    "german",
    "pizza",
    "burger",
    "steak_house",
    "spanish",
    "mediterranean",
    "hawaiian",
}
_UNRELATED_BRANDS = {"starbucks", "mcdonald's", "subway", "peet's coffee", "taco bell"}
_RELIGIONS = {"buddhist", "hindu", "shinto", "taoist", "sikh", "jain"}


def validate_curation_entry(source_id: str, entry: dict) -> None:
    """Require an identity check and cited evidence for every manual decision."""
    if not isinstance(entry, dict) or entry.get("decision") not in ("include", "exclude"):
        raise DataLoadError(f"Curation for {source_id} requires an include/exclude decision")
    if "collection" in entry:
        if (not isinstance(entry["collection"], str) or entry["collection"] not in {
            "market", "books", "stationery", "homeware", "museum", "garden",
            "community", "bakery", "dessert", "tea",
        } or entry["decision"] != "include" or not entry.get("expected_address")
            or not str(entry.get("reference_url", "")).startswith("https://")
            or not isinstance(entry.get("anchor"), list) or len(entry["anchor"]) != 2
            or not validate_coordinates(*entry["anchor"])):
            raise DataLoadError(f"Invalid collection evidence for {source_id}")
        try:
            date.fromisoformat(entry["verified_at"])
        except (KeyError, TypeError, ValueError) as exc:
            raise DataLoadError(f"Invalid review date for {source_id}") from exc
    if "location" in entry:
        location = entry["location"]
        if (
            entry["decision"] != "include" or not isinstance(location, dict)
            or set(location) != {"address", "city", "zip_code"}
            or not all(isinstance(v, str) and v.strip() for v in location.values())
            or not str(entry.get("reference_url", "")).startswith("https://")
            or not isinstance(entry.get("anchor"), list) or len(entry["anchor"]) != 2
            or not validate_coordinates(*entry["anchor"])
        ):
            raise DataLoadError(f"Invalid cited location for {source_id}")
    if "add_cuisine" in entry and (
        entry["add_cuisine"] != "dim_sum" or entry["decision"] != "include"
        or not str(entry.get("reference_url", "")).startswith("https://")
        or not isinstance(entry.get("expected_address"), str)
        or not entry["expected_address"].strip()
    ):
        raise DataLoadError(f"Invalid cited cuisine addition for {source_id}")
    for field in ("expected_name", "reference_url", "reason"):
        if not isinstance(entry.get(field), str) or not entry[field].strip():
            raise DataLoadError(f"Curation for {source_id} requires a nonblank {field}")


def classify_destination(row: dict, curated: dict | None = None) -> dict:
    """Return confirmed/rejected/uncertain with auditable evidence and category.

    'Confirmed' means supported by the recorded OSM tags or cited curation, not
    an independent verification of ownership, authenticity or current operation.
    Missing/generic cuisine never establishes Asian relevance. Poke alone is
    reviewed; explicitly tagged Asian fusion and Japanese-American teriyaki are
    in scope. Regional aliases affect classification, not stored cuisine tokens.
    """
    cuisine = normalize_cuisine(row.get("cuisine"))
    tags = row.get("osm_tags", {})
    if isinstance(tags, str):
        try:
            tags = json.loads(tags)
        except ValueError as exc:
            raise DataLoadError("Invalid serialized OSM tags") from exc
    if not isinstance(tags, dict):
        raise DataLoadError("OSM tags must be an object")
    category = classify_place(row.get("category"))
    if category is None:
        return {
            "status": "rejected",
            "reason": "unsupported_category",
            "evidence": [],
            "category": None,
            "cuisine": cuisine,
        }

    def result(status, reason, evidence):
        """Construct a standardized classification outcome dictionary."""
        return {
            "status": status,
            "reason": reason,
            "evidence": evidence,
            "category": category,
            "cuisine": cuisine,
        }

    if any(normalize_text(tags.get(field)) == "yes" for field in ("disused", "abandoned")):
        return result("rejected", "explicitly_inactive", ["disused/abandoned=yes"])
    if normalize_text(tags.get("access")) in {"private", "no"}:
        return result("uncertain", "restricted_access", ["access=" + tags["access"]])

    source_id = str(row.get("source_id"))
    if curated and source_id in curated:
        override = curated[source_id]
        validate_curation_entry(source_id, override)
        if normalize_text(override["expected_name"]) != normalize_text(row.get("name")):
            return result("uncertain", "curation_name_mismatch", [override["reference_url"]])
        if "collection" in override:
            point = (row.get("latitude"), row.get("longitude"))
            if (
                normalize_text(override["expected_address"]) != normalize_text(row.get("address"))
                or not validate_coordinates(*point)
                or calculate_distance(point, tuple(override["anchor"])) > 40
            ):
                return result("uncertain", "curation_location_mismatch", [])
        if token := override.get("add_cuisine"):
            if normalize_text(override["expected_address"]) != normalize_text(row.get("address")):
                return result("uncertain", "curation_address_mismatch", [override["reference_url"]])
            cuisine = ";".join(dict.fromkeys(filter(None, [*(cuisine or "").split(";"), token])))
        return result(
            "confirmed" if override["decision"] == "include" else "rejected",
            "curated_" + override["decision"],
            [override["reason"], override["reference_url"]],
        )
    tokens = set(cuisine.split(";")) - {""}
    supported = sorted(
        token for token in tokens if token in _SPECIFIC or token.replace(" ", "_") in _SPECIFIC
    )
    if supported:
        return result("confirmed", "asian_cuisine_tag", ["cuisine=" + value for value in supported])
    religion = normalize_text(tags.get("religion"))
    if category == "cultural" and religion in _RELIGIONS:
        return result("confirmed", "asian_cultural_tradition", ["religion=" + religion])
    brand = normalize_text(tags.get("brand"))
    if brand in _UNRELATED_BRANDS:
        return result("rejected", "unrelated_chain_without_asian_evidence", ["brand=" + brand])
    if tokens and all(
        token in _UNRELATED or token.replace(" ", "_") in _UNRELATED for token in tokens
    ):
        return result(
            "rejected",
            "explicit_unrelated_cuisine",
            ["cuisine=" + value for value in sorted(tokens)],
        )
    return result(
        "uncertain",
        "missing_asian_evidence" if not tokens else "ambiguous_cuisine",
        ["cuisine=" + value for value in sorted(tokens)],
    )
