import json
from pathlib import Path

import pandas as pd
import pytest

from SeattleAsianLife.matching import match_inspections

FIXTURES = Path(__file__).parent / "fixtures"


def test_fixture_matching_is_conservative():
    places = pd.read_csv(FIXTURES / "sample_places_clean.csv", dtype="string")
    inspections = pd.read_csv(FIXTURES / "sample_inspections_clean.csv", dtype="string")
    matches = match_inspections(places, inspections).set_index("place_id")
    assert matches.loc["sal_osm_node_900001", "match_status"] == "confirmed"
    assert matches.loc["sal_osm_node_900001", "establishment_id"] == "PFE-SYN-1001"
    assert matches.loc["sal_osm_node_900006", "match_status"] == "uncertain"
    assert pd.isna(matches.loc["sal_osm_node_900006", "establishment_id"])
    assert matches.loc["sal_osm_node_900005", "match_status"] == "unmatched"


def test_ambiguous_candidates_are_not_selected():
    places = pd.DataFrame([{"place_id": "p1", "name": "Same Cafe", "address": "10 Main St"}])
    inspections = pd.DataFrame(
        [
            {"establishment_id": "e1", "business_name": "Same Cafe", "address": "10 Main St"},
            {"establishment_id": "e2", "business_name": "Same Cafe", "address": "10 Main Street"},
        ]
    )
    result = match_inspections(places, inspections).iloc[0]
    assert result.match_status == "uncertain"
    assert pd.isna(result.establishment_id)


def test_missing_identity_fields_never_confirm_a_blank_candidate():
    places = pd.DataFrame([{"place_id": "p1", "name": None, "address": None}])
    inspections = pd.DataFrame([{"establishment_id": "e1", "business_name": None, "address": None}])
    result = match_inspections(places, inspections).iloc[0]
    assert result.match_status == "unmatched"
    assert pd.isna(result.establishment_id)


def test_same_normalized_name_and_street_in_another_city_is_not_confirmed():
    places = pd.DataFrame(
        [{"place_id": "p1", "name": "Same Cafe", "address": "10 Main St", "city": "Seattle"}]
    )
    inspections = pd.DataFrame(
        [
            {
                "establishment_id": "e_tacoma",
                "business_name": "SAME CAFE",
                "address": "10 Main Street",
                "city": "Tacoma",
            }
        ]
    )

    result = match_inspections(places, inspections).iloc[0]

    assert result.match_status == "uncertain"
    assert pd.isna(result.establishment_id)


def test_latest_location_matching_is_independent_of_source_row_order():
    places = pd.DataFrame(
        [
            {
                "place_id": "current",
                "name": "Moved Cafe",
                "address": "500 Pine Avenue",
                "city": "Seattle",
                "zip_code": "98101",
            },
            {
                "place_id": "former",
                "name": "Moved Cafe",
                "address": "10 Main St",
                "city": "Seattle",
                "zip_code": "98101",
            },
        ]
    )
    inspections = pd.DataFrame(
        [
            {
                "establishment_id": "e1",
                "business_name": "Moved Cafe",
                "address": "10 Main St",
                "city": "Seattle",
                "zip_code": "98101",
                "inspection_date": "2025-01-01",
            },
            {
                "establishment_id": "e1",
                "business_name": "Moved Cafe",
                "address": "500 Pine Avenue",
                "city": "Seattle",
                "zip_code": "98101",
                "inspection_date": "2026-01-01",
            },
        ]
    )

    forward = match_inspections(places, inspections).set_index("place_id")
    reversed_rows = match_inspections(places, inspections.iloc[::-1]).set_index("place_id")

    pd.testing.assert_frame_equal(forward, reversed_rows)
    assert forward.loc["current", "match_status"] == "confirmed"
    assert forward.loc["current", "establishment_id"] == "e1"
    assert forward.loc["former", "match_status"] == "uncertain"
    assert pd.isna(forward.loc["former", "establishment_id"])


def test_equally_recent_locations_for_one_establishment_remain_uncertain():
    places = pd.DataFrame(
        [{"place_id": "p1", "name": "Moved Cafe", "address": "500 Pine Ave", "city": "Seattle"}]
    )
    inspections = pd.DataFrame(
        [
            {
                "establishment_id": "e1",
                "business_name": "Moved Cafe",
                "address": "500 Pine Ave",
                "city": "Seattle",
                "inspection_date": "2026-01-01",
            },
            {
                "establishment_id": "e1",
                "business_name": "Moved Cafe",
                "address": "500 Pine Ave",
                "city": "Tacoma",
                "inspection_date": "2026-01-01",
            },
        ]
    )

    result = match_inspections(places, inspections).iloc[0]

    assert result.match_status == "uncertain"
    assert pd.isna(result.establishment_id)


@pytest.mark.parametrize("establishment_id", [None, "", "   "])
def test_missing_or_blank_establishment_ids_cannot_be_confirmed(establishment_id):
    places = pd.DataFrame(
        [{"place_id": "p1", "name": "Shared Cafe", "address": "123 Pike St", "city": "Seattle"}]
    )
    inspections = pd.DataFrame(
        [
            {
                "establishment_id": establishment_id,
                "business_name": "Shared Cafe",
                "address": "123 Pike St",
                "city": "Seattle",
            }
        ]
    )

    result = match_inspections(places, inspections).iloc[0]

    assert result.match_status != "confirmed"
    assert pd.isna(result.establishment_id)


def test_shared_address_unit_evidence_matches_only_the_distinguishable_tenant():
    places = pd.DataFrame(
        [
            {
                "place_id": "unit-101",
                "name": "Shared Cafe",
                "address": "123 Pike St Unit 101",
                "city": "Seattle",
            },
            {
                "place_id": "no-unit",
                "name": "Shared Cafe",
                "address": "123 Pike St",
                "city": "Seattle",
            },
        ]
    )
    inspections = pd.DataFrame(
        [
            {
                "establishment_id": "tenant-101",
                "business_name": "Shared Cafe",
                "address": "123 Pike St Unit 101",
                "city": "Seattle",
            },
            {
                "establishment_id": "tenant-202",
                "business_name": "Shared Cafe",
                "address": "123 Pike St Unit 202",
                "city": "Seattle",
            },
        ]
    )

    matches = match_inspections(places, inspections).set_index("place_id")

    assert matches.loc["unit-101", "match_status"] == "confirmed"
    assert matches.loc["unit-101", "establishment_id"] == "tenant-101"
    assert matches.loc["no-unit", "match_status"] == "uncertain"
    assert pd.isna(matches.loc["no-unit", "establishment_id"])


def test_unicode_name_differences_are_not_erased_during_matching():
    places = pd.DataFrame(
        [
            {
                "place_id": "different-chinese-name",
                "name": "海棠 Cafe",
                "address": "123 Pike St",
                "city": "Seattle",
                "zip_code": "98101",
            }
        ]
    )
    inspections = pd.DataFrame(
        [
            {
                "establishment_id": "e_bamboo",
                "business_name": "青竹 Cafe",
                "address": "123 Pike St",
                "city": "Seattle",
                "zip_code": "98101",
            }
        ]
    )

    result = match_inspections(places, inspections).iloc[0]

    assert result.match_status == "uncertain"
    assert pd.isna(result.establishment_id)


def test_unicode_only_names_can_be_confirmed_when_they_match_exactly():
    places = pd.DataFrame(
        [
            {
                "place_id": "same-chinese-name",
                "name": "海棠",
                "address": "123 Pike St",
                "city": "Seattle",
            }
        ]
    )
    inspections = pd.DataFrame(
        [
            {
                "establishment_id": "e_haitang",
                "business_name": "海棠",
                "address": "123 Pike St",
                "city": "Seattle",
            }
        ]
    )

    result = match_inspections(places, inspections).iloc[0]

    assert result.match_status == "confirmed"
    assert result.establishment_id == "e_haitang"


def test_japanese_voicing_marks_distinguish_business_names():
    places = pd.DataFrame(
        [
            {
                "place_id": "place-kanko",
                "name": "かんこ Cafe",
                "address": "123 Pike St",
                "city": "Seattle",
            }
        ]
    )
    inspections = pd.DataFrame(
        [
            {
                "establishment_id": "e-ganko",
                "business_name": "がんこ Cafe",
                "address": "123 Pike St",
                "city": "Seattle",
            }
        ]
    )

    result = match_inspections(places, inspections).iloc[0]

    assert result.match_status == "uncertain"
    assert pd.isna(result.establishment_id)


def test_composed_and_decomposed_japanese_names_match():
    places = pd.DataFrame(
        [
            {
                "place_id": "place-composed",
                "name": "がんこ Cafe",
                "address": "123 Pike St",
                "city": "Seattle",
            }
        ]
    )
    inspections = pd.DataFrame(
        [
            {
                "establishment_id": "e-ganko",
                "business_name": "か\u3099んこ Cafe",
                "address": "123 Pike St",
                "city": "Seattle",
            }
        ]
    )

    result = match_inspections(places, inspections).iloc[0]

    assert result.match_status == "confirmed"
    assert result.establishment_id == "e-ganko"


@pytest.mark.parametrize("change", [
    "none", "unit", "new_operator", "move", "shared", "zip", "renamed", "second_place",
])
def test_reviewed_alias_requires_both_stable_unique_identities(change):
    from SeattleAsianLife.matching import apply_reviewed_aliases

    place = {
        "place_id": "a", "name": "Fixture Cafe", "city": "Seattle",
        "address": "101 Pine Street Unit 7", "zip_code": "98101",
    }
    record = {
        "establishment_id": "county-1", "business_name": "Fixture Cafe LLC",
        "address": "101 Pine St #7", "city": "Seattle", "zip_code": "98101",
    }
    rules = {"a": {
        **record, "name": place["name"], "verified_at": "2026-12-12",
        "reference_url": "https://example.org/branch",
    }}
    places = [place]
    records = [record.copy()]
    if change == "unit":
        place["address"] = "101 Pine St #8"
    if change == "new_operator":
        records[0]["establishment_id"] = "county-2"
    if change == "move":
        records.append({**record, "address": "102 Pine St"})
    if change == "shared":
        records.append({**record, "establishment_id": "county-2"})
    if change == "zip":
        place["zip_code"] = "98105"
    if change == "renamed":
        records[0]["business_name"] = "Another Cafe"
    if change == "second_place":
        places.append({**place, "place_id": "b"})

    frame, history = pd.DataFrame(places), pd.DataFrame(records)
    original = match_inspections(frame, history)
    reviewed, skipped = apply_reviewed_aliases(frame, history, original, rules)
    assert original.establishment_id.isna().all()
    if change == "none":
        assert reviewed.loc[0, "establishment_id"] == "county-1"
        assert reviewed.loc[0, "match_method"] == "reviewed_branch_alias"
        assert reviewed.loc[0, "match_status"] == "confirmed"
        assert not skipped
    else:
        assert "a" in skipped
        pd.testing.assert_frame_equal(original, reviewed)


def test_brand_suggestions_are_review_only_and_require_unique_locations():
    from SeattleAsianLife.matching import suggest_branch_aliases

    address = {"address": "12 Pike St", "city": "Seattle", "zip_code": "98101"}
    places = pd.DataFrame([{**address, "place_id": "a", "name": "Phở West"}])
    county = pd.DataFrame([{
        **address, "establishment_id": "b", "business_name": "Example LLC DBA Pho West Cafe",
    }])
    matches = pd.DataFrame([{
        "place_id": "a", "establishment_id": None, "match_status": "uncertain",
    }])
    assert suggest_branch_aliases(places, county, matches)[0]["establishment_id"] == "b"
    assert matches.loc[0, "match_status"] == "uncertain"
    shared = pd.concat([county, county.assign(establishment_id="c")])
    assert suggest_branch_aliases(places, shared, matches) == []


def test_zip_plus_four_matches_five_digit_county_zip():
    places = pd.DataFrame([{
        "place_id": "p-zip4", "name": "Yoka Tea",
        "address": "1101 34th Avenue", "city": "Seattle", "zip_code": "98122-5138",
    }])
    inspections = pd.DataFrame([{
        "establishment_id": "e-yoka", "business_name": "YOKA TEA",
        "address": "1101 34TH AVE", "city": "SEATTLE", "zip_code": "98122",
    }])
    result = match_inspections(places, inspections).iloc[0]
    assert result.match_status == "confirmed"
    assert result.establishment_id == "e-yoka"


def test_inspection_curation_excludes_unverified_and_conflicting_links():
    curation_path = (
        Path(__file__).resolve().parents[1] / "examples" / "curation" / "seattle_inspections.json"
    )
    entries = json.loads(curation_path.read_text(encoding="utf-8"))
    for rejected in (
        "sal_osm_node_1158402196",
        "sal_osm_node_11932313745",
        "sal_osm_node_2328579708",
        "sal_osm_node_2374421533",
        "sal_osm_way_222417743",
    ):
        assert rejected not in entries
    for place_id, record in entries.items():
        assert record["establishment_id"], f"{place_id} missing establishment_id"
        assert record["reference_url"], f"{place_id} missing reference_url"
        assert record["verified_at"], f"{place_id} missing verified_at"
