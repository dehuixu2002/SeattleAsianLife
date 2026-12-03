"""Final Project synthetic classification, geographic scope and duplicate regressions."""

import json

import pandas as pd
import pytest

from SeattleAsianLife.data_processing import clean_places, normalize_cuisine
from SeattleAsianLife.place_pipeline import process_candidates


@pytest.fixture
def candidate():
    return {
        "name": "SYNTHETIC venue",
        "category": "cafe",
        "cuisine": "japanese",
        "source": "OpenStreetMap",
        "source_id": "osm:node/0007",
        "latitude": 47.65,
        "longitude": -122.31,
        "osm_tags": {},
    }


@pytest.fixture
def boundary():
    return {
        "type": "FeatureCollection",
        "features": [
            {
                "type": "Feature",
                "properties": {},
                "geometry": {
                    "type": "Polygon",
                    "coordinates": [
                        [
                            [-122.4, 47.5],
                            [-122.2, 47.5],
                            [-122.2, 47.75],
                            [-122.4, 47.75],
                            [-122.4, 47.5],
                        ]
                    ],
                },
            }
        ],
    }


@pytest.mark.parametrize(
    "cuisine",
    [
        "boba",
        "cantonese",
        "matcha;tea",
        "teriyaki",
        "vietnamese;bakery",
        "asian_fusion",
        "chinese_bakery",
        "indo-chinese",
    ],
)
def test_specific_evidence_is_accepted_without_losing_secondary_tokens(
    candidate, boundary, cuisine
):
    candidate.update(cuisine=cuisine, category="bakery")
    clean, review, report, audit = process_candidates([candidate], boundary)
    assert len(clean) == report["accepted_count"] == 1
    assert review.empty
    assert clean.loc[0, "cuisine"] == cuisine
    assert audit[0]["classification_status"] == "confirmed"


@pytest.mark.parametrize(
    "cuisine", [None, "tea", "bakery", "dessert", "poke", "fusion", "tea;coffee"]
)
def test_generic_or_missing_evidence_is_reviewed_not_promoted(candidate, boundary, cuisine):
    candidate["cuisine"] = cuisine
    clean, review, report, _ = process_candidates([candidate], boundary)
    assert clean.empty and report["uncertain_count"] == 1
    assert review.loc[0, "review_status"] == "uncertain"


def test_unrelated_brand_and_explicit_cuisine_are_rejected(candidate, boundary):
    rows = [
        {**candidate, "cuisine": None, "osm_tags": {"brand": "Starbucks"}},
        {**candidate, "source_id": "osm:node/8", "cuisine": "italian"},
    ]
    clean, review, report, _ = process_candidates(rows, boundary)
    assert clean.empty and report["rejected_count"] == 2
    assert review["review_reason"].str.contains("unrelated").all()


def test_curated_evidence_is_identifier_and_name_specific(candidate, boundary):
    candidate["cuisine"] = None
    rule = {
        candidate["source_id"]: {
            "decision": "include",
            "expected_name": candidate["name"],
            "reference_url": "https://example.invalid/synthetic",
            "reason": "Synthetic cited evidence",
        }
    }
    clean, _, _, audit = process_candidates([candidate], boundary, curated=rule)
    assert len(clean) == 1 and pd.isna(clean.loc[0, "cuisine"])
    assert "example.invalid" in audit[0]["classification_evidence"]
    changed = {**candidate, "name": "Different synthetic venue"}
    clean, review, _, _ = process_candidates([changed], boundary, curated=rule)
    assert clean.empty and review.loc[0, "review_reason"] == "curation_name_mismatch"


@pytest.mark.parametrize(
    "latitude,longitude", [(0, 0), (47.65, 122.31), (47.8, -122.31), (95, -122.31), (None, -122.31)]
)
def test_production_rejects_outside_or_invalid_coordinates(
    candidate, boundary, latitude, longitude
):
    candidate.update(latitude=latitude, longitude=longitude)
    clean, review, report, _ = process_candidates([candidate], boundary)
    assert clean.empty and len(review) == 1
    assert report["outside_scope_count"] + report["invalid_coordinates_count"] == 1


def test_city_boundary_edges_are_inclusive_and_generic_cleaner_is_not_geofenced(
    candidate, boundary
):
    clean, _, _, _ = process_candidates([{**candidate, "latitude": 47.5}], boundary)
    assert len(clean) == 1
    outside = {**candidate, "latitude": 0, "longitude": 0}
    clean, _ = clean_places(pd.DataFrame([outside]))
    assert len(clean) == 1


def test_duplicate_resolution_prefers_coordinates_and_is_order_independent(candidate):
    records = [{**candidate, "latitude": None, "longitude": None}, candidate]
    first, review = clean_places(pd.DataFrame(records))
    second, _ = clean_places(pd.DataFrame(records[::-1]))
    pd.testing.assert_frame_equal(first, second)
    assert len(first) == 1 and first.loc[0, "latitude"] == 47.65
    assert "duplicate_source_id" in review.loc[0, "review_reason"]


@pytest.mark.parametrize(
    "change",
    [{"address": "different address"}, {"latitude": 47.7}, {"name": "Different synthetic name"}],
)
def test_conflicting_identity_records_are_quarantined(candidate, change):
    candidate["address"] = "123 main st"
    clean, review = clean_places(pd.DataFrame([candidate, {**candidate, **change}]))
    assert clean.empty and len(review) == 2
    assert review["review_reason"].str.startswith("conflicting_source_records").all()


def test_cuisine_normalization_uses_semicolons_and_preserves_complete_tokens(candidate):
    assert normalize_cuisine(" Ｃhinese , Noodles ;dim  sum;;chinese ") == "chinese;noodles;dim sum"
    clean, _ = clean_places(pd.DataFrame([{**candidate, "cuisine": " Japanese , Sushi ; Tea "}]))
    assert clean.loc[0, "cuisine"] == "japanese;sushi;tea"
    assert isinstance(clean.loc[0, "cuisine"], str)


def test_review_retains_source_tags_and_evidence(candidate, boundary):
    candidate.update(cuisine="poke", osm_tags={"cuisine": "poke", "addr:unit": "007"})
    _, review, report, _ = process_candidates([candidate], boundary)
    assert json.loads(review.loc[0, "osm_tags"])["addr:unit"] == "007"
    assert "cuisine=poke" in review.loc[0, "classification_evidence"]
    assert (
        report["raw_candidate_count"]
        == report["accepted_count"] + report["rejected_count"] + report["uncertain_count"]
    )


def test_partial_coordinates_are_not_combined_into_an_unobserved_pair(candidate):
    rows = [{**candidate, "latitude": None}, {**candidate, "longitude": None}]
    clean, review = clean_places(pd.DataFrame(rows))
    assert len(clean) == 1
    assert clean[["latitude", "longitude"]].isna().any(axis=1).all()
    assert review["review_reason"].str.contains("missing_coordinates").any()


def test_explicit_cultural_and_access_evidence(candidate, boundary):
    cultural = {
        **candidate,
        "category": "cultural",
        "cuisine": None,
        "osm_tags": {"religion": "buddhist"},
    }
    clean, _, _, _ = process_candidates([cultural], boundary)
    assert len(clean) == 1 and clean.loc[0, "category"] == "cultural"
    restricted = {**candidate, "osm_tags": {"access": "private"}}
    clean, review, _, _ = process_candidates([restricted], boundary)
    assert clean.empty and review.loc[0, "review_reason"] == "restricted_access"
    inactive = {**candidate, "osm_tags": {"disused": "yes"}}
    clean, review, _, _ = process_candidates([inactive], boundary)
    assert clean.empty and review.loc[0, "review_reason"] == "explicitly_inactive"
