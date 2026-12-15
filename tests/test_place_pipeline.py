"""Final Project synthetic classification, geographic scope and duplicate regressions."""

import json

import pandas as pd
import pytest

from SeattleAsianLife.data_processing import clean_places, normalize_cuisine
from SeattleAsianLife.models import DataLoadError
from SeattleAsianLife.place_pipeline import process_candidates
from SeattleAsianLife.place_snapshots import load_place_snapshot, publish_places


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


@pytest.fixture
def rule(candidate):
    return {
        candidate["source_id"]: {
            "decision": "include",
            "expected_name": candidate["name"],
            "reference_url": "https://example.invalid/synthetic",
            "reason": "Synthetic cited evidence",
        }
    }


@pytest.mark.parametrize("cuisine", [None, "italian"])
def test_curated_include_reaches_published_snapshot(tmp_path, candidate, boundary, rule, cuisine):
    candidate["cuisine"] = cuisine
    clean, review, report, audit = process_candidates([candidate], boundary, curated=rule)
    assert report["accepted_count"] == 1 and review.empty
    manifest = publish_places(tmp_path, clean, review, report, candidates=audit)
    loaded, _ = load_place_snapshot(tmp_path / "places.manifest.json")
    assert loaded["source_id"].tolist() == [candidate["source_id"]]
    if cuisine is None:
        assert pd.isna(loaded.loc[0, "cuisine"])
    else:
        assert loaded.loc[0, "cuisine"] == cuisine
    (audited,) = json.loads((tmp_path / manifest["artifacts"]["candidates"]["file"]).read_text())
    assert (audited["classification_status"], audited["classification_reason"]) == (
        "confirmed",
        "curated_include",
    )
    assert "https://example.invalid/synthetic" in json.loads(audited["classification_evidence"])


def test_curated_evidence_is_identifier_and_name_specific(candidate, boundary, rule):
    changed = {**candidate, "name": "Different synthetic venue"}
    clean, review, _, _ = process_candidates([changed], boundary, curated=rule)
    assert clean.empty and review.loc[0, "review_reason"] == "curation_name_mismatch"
    other_id = {**candidate, "source_id": "osm:node/8", "cuisine": "italian"}
    clean, review, _, _ = process_candidates([other_id], boundary, curated=rule)
    assert clean.empty and review.loc[0, "review_reason"] == "explicit_unrelated_cuisine"


@pytest.mark.parametrize("name", [None, "   ", 7])
def test_curation_requires_nonblank_expected_name(candidate, boundary, rule, name):
    entry = rule[candidate["source_id"]]
    if name is None:
        del entry["expected_name"]
    else:
        entry["expected_name"] = name
    with pytest.raises(DataLoadError, match="expected_name"):
        process_candidates([candidate], boundary, curated=rule)


@pytest.mark.parametrize(
    ("change", "reason"),
    [
        ({"latitude": 47.8}, "outside_seattle"),
        ({"price": -3}, "invalid_price"),
        ({"cuisine": False}, "invalid_cuisine"),
        ({"category": "unsupported"}, "unsupported_category"),
        ({"osm_tags": {"access": "private"}}, "restricted_access"),
        ({"osm_tags": {"disused": "yes"}}, "explicitly_inactive"),
    ],
)
def test_curated_include_still_obeys_eligibility_checks(candidate, boundary, rule, change, reason):
    clean, review, _, _ = process_candidates([{**candidate, **change}], boundary, curated=rule)
    assert clean.empty and review.loc[0, "review_reason"] == reason


def test_curated_exclude_overrides_asian_cuisine(candidate, boundary, rule):
    rule[candidate["source_id"]]["decision"] = "exclude"
    clean, review, _, audit = process_candidates([candidate], boundary, curated=rule)
    assert clean.empty and review.loc[0, "review_reason"] == "curated_exclude"
    assert audit[0]["classification_status"] == "rejected"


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


def test_cited_cuisine_preserves_existing_tokens_and_requires_address(candidate, boundary, rule):
    candidate.update(cuisine="chinese;cantonese", address="1 Example St")
    rule[candidate["source_id"]].update(add_cuisine="dim_sum", expected_address="1 Example St")
    clean, _, _, _ = process_candidates([candidate], boundary, curated=rule)
    assert clean.loc[0, "cuisine"] == "chinese;cantonese;dim_sum"
    candidate["address"] = "2 Example St"
    clean, review, _, _ = process_candidates([candidate], boundary, curated=rule)
    assert clean.empty and review.loc[0, "review_reason"] == "curation_address_mismatch"


def test_cited_address_does_not_follow_relocated_branch(candidate, boundary, rule):
    location = {"address": "1 Example St", "city": "Seattle", "zip_code": "98105"}
    rule[candidate["source_id"]].update(location=location, anchor=[47.65, -122.31])
    clean, _, _, _ = process_candidates([candidate], boundary, curated=rule)
    assert clean.loc[0, "address"] == "1 example st"
    candidate["latitude"] += 0.01
    clean, review, _, _ = process_candidates([candidate], boundary, curated=rule)
    assert clean.empty and review.loc[0, "review_reason"] == "curation_location_mismatch"


def test_cited_duplicate_requires_retained_branch(candidate, boundary, rule):
    peer = {**candidate, "source_id": "osm:node/8", "address": "1 Example St"}
    rule[candidate["source_id"]].update(
        decision="exclude", duplicate_of=peer["source_id"], retained_address=peer["address"],
    )
    clean, _, _, _ = process_candidates([candidate, peer], boundary, curated=rule)
    assert clean.source_id.tolist() == [peer["source_id"]]
    clean, _, _, _ = process_candidates([candidate], boundary, curated=rule)
    assert clean.source_id.tolist() == [candidate["source_id"]]


def test_collection_requires_dated_evidence_at_the_same_branch(candidate, boundary, rule):
    key = candidate["source_id"]
    candidate.update(category="other", address="1 Synthetic Ave", cuisine=None)
    rule[key].update(collection="books", verified_at="2026-12-13",
                     expected_address=candidate["address"], anchor=[47.65, -122.31])
    clean, _, report, _ = process_candidates([candidate], boundary, curated=rule)
    assert len(clean) == 1 and report["collections"] == {key: "books"}
    for changed in ({"latitude": 47.66}, {"address": "Another unit"}, {"name": "New operator"}):
        clean, review, report, _ = process_candidates(
            [{**candidate, **changed}], boundary, curated=rule,
        )
        assert clean.empty and len(review) == 1 and not report["collections"]
    for bad in ({"collection": []}, {"verified_at": "today"}, {"anchor": None}):
        with pytest.raises(DataLoadError):
            process_candidates([candidate], boundary, curated={key: {**rule[key], **bad}})


def test_asian_language_tags_and_scripts_auto_approve_markets_but_block_landmarks(
    candidate, boundary
):
    rows = [
        {
            **candidate,
            "source_id": "osm:node/9901",
            "name": "Hau Hau Market",
            "category": "supermarket",
            "cuisine": None,
            "osm_tags": {"name:zh": "好好市場"},
        },
        {
            **candidate,
            "source_id": "osm:node/9902",
            "name": "Ba Mien Seafood Market",
            "category": "supermarket",
            "cuisine": None,
            "osm_tags": {"name:vi": "Ba Miền"},
        },
        {
            **candidate,
            "source_id": "osm:node/9903",
            "name": "Thanh Sơn Tofu",
            "category": "deli",
            "cuisine": None,
            "osm_tags": {},
        },
        {
            **candidate,
            "source_id": "osm:node/9904",
            "name": "Space Needle",
            "category": "cultural",
            "cuisine": None,
            "osm_tags": {
                "tourism": "attraction",
                "name:zh": "太空针塔",
                "name:ko": "스페이스 니들",
                "wikidata": "Q5317",
            },
        },
        {
            **candidate,
            "source_id": "osm:node/9905",
            "name": "Starbucks",
            "category": "cafe",
            "cuisine": None,
            "osm_tags": {"brand": "Starbucks", "name:zh": "星巴克"},
        },
        {
            **candidate,
            "source_id": "osm:node/9906",
            "name": "Crêpe de France",
            "category": "cafe",
            "cuisine": None,
            "osm_tags": {},
        },
        {
            **candidate,
            "source_id": "osm:node/9907",
            "name": "Fogo de Chão",
            "category": "restaurant",
            "cuisine": "brazilian;steak_house",
            "osm_tags": {},
        },
    ]
    clean, review, _, audit = process_candidates(rows, boundary)
    assert set(clean["source_id"]) == {"osm:node/9901", "osm:node/9902", "osm:node/9903"}
    assert set(clean["category"]) == {"grocery", "restaurant"}
    rejected_or_uncertain = {r["source_id"]: r["review_reason"] for r in review.to_dict("records")}
    assert "osm:node/9904" in rejected_or_uncertain
    assert "osm:node/9905" in rejected_or_uncertain
    assert "osm:node/9906" in rejected_or_uncertain
    assert "osm:node/9907" in rejected_or_uncertain
    reasons = {a["source_id"]: a["classification_reason"] for a in audit}
    assert reasons["osm:node/9901"] == "asian_language_evidence"
    assert reasons["osm:node/9903"] == "asian_language_evidence"
