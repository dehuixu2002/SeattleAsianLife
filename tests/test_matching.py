from pathlib import Path

import pandas as pd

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
