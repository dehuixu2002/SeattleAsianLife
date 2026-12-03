"""Evidence-based triage for uncurated OSM candidates; no name-based ethnicity guesses."""

import json

from .data_processing import _ASIAN_CUISINES, classify_place, normalize_cuisine, normalize_text
from .models import DataLoadError

RULES_VERSION = "asian-destinations-v2"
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

    override = (curated or {}).get(str(row.get("source_id")))
    if override:
        if not isinstance(override, dict) or override.get("decision") not in {"include", "exclude"}:
            raise DataLoadError("Curation requires an include/exclude decision")
        if not override.get("reference_url") or not override.get("reason"):
            raise DataLoadError("Curation requires a reference URL and a reason")
        if normalize_text(override.get("expected_name")) != normalize_text(row.get("name")):
            return result("uncertain", "curation_name_mismatch", [override["reference_url"]])
        return result(
            "confirmed" if override["decision"] == "include" else "rejected",
            "curated_" + override["decision"],
            [override["reason"], override["reference_url"]],
        )
    tokens = set(cuisine.split(";")) - {""}
    supported = sorted(tokens & _SPECIFIC)
    if supported:
        return result("confirmed", "asian_cuisine_tag", ["cuisine=" + value for value in supported])
    religion = normalize_text(tags.get("religion"))
    if category == "cultural" and religion in _RELIGIONS:
        return result("confirmed", "asian_cultural_tradition", ["religion=" + religion])
    brand = normalize_text(tags.get("brand"))
    if brand in _UNRELATED_BRANDS:
        return result("rejected", "unrelated_chain_without_asian_evidence", ["brand=" + brand])
    if tokens and tokens <= _UNRELATED:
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
