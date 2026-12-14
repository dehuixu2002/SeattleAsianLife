"""Offline unit tests for Parking V2 contracts and conservative SDOT-OSM resolution."""

import builtins
import json

import pandas as pd
import pytest

from SeattleAsianLife import (
    PARKING_V2_COLUMNS,
    PARKING_V2_FACILITY_TYPES,
    DataLoadError,
)
from SeattleAsianLife.parking_enrichment import (
    extract_osm_parking,
    filter_recommended_parking,
    load_parking_curation,
    map_osm_access_status,
    map_osm_parking_type,
    map_osm_pricing_status,
    resolve_offstreet_parking,
)
from SeattleAsianLife.transportation_data import clean_transportation_facilities


def test_parking_v2_contracts_and_non_inference_defaults():
    assert "offstreet_parking_unknown" in PARKING_V2_FACILITY_TYPES
    assert map_osm_parking_type(None) == "offstreet_parking_unknown"
    assert map_osm_parking_type("street_side") == "offstreet_parking_unknown"
    assert map_osm_parking_type("multi-storey") == "parking_garage"
    assert map_osm_parking_type("surface") == "car_parking_lot"
    assert map_osm_access_status(None) == "unknown"
    assert map_osm_access_status("private") == "private"
    assert map_osm_access_status("no") == "prohibited"
    assert map_osm_pricing_status(None) == "unknown"
    assert map_osm_pricing_status("no") == "free"
    assert map_osm_pricing_status("yes") == "paid"

    sdot_unknown = pd.DataFrame(
        [
            {
                "source_id": "268104",
                "BUSLIC_ID": "BL-1",
                "name": "University Book Store Parking",
                "address": "4315 15th Ave NE",
                "latitude": 47.6602,
                "longitude": -122.3122,
                "facility_type": None,
                "capacity": 95,
            }
        ]
    )
    clean, review = resolve_offstreet_parking(sdot_unknown, [])
    assert review.empty
    assert tuple(clean.columns) == PARKING_V2_COLUMNS
    assert clean.loc[0, "facility_type"] == "offstreet_parking_unknown"
    assert clean.loc[0, "access_status"] == "unknown"
    assert clean.loc[0, "verification_status"] == "unverified"
    assert clean.loc[0, "pricing_status"] == "unknown"


def test_address_match_enriches_unknown_sdot_and_preserves_provenance():
    sdot = pd.DataFrame(
        [
            {
                "source_id": "1001",
                "BUSLIC_ID": "BL-43",
                "name": "U Park 43",
                "address": "4259 Roosevelt Way NE",
                "latitude": 47.6594,
                "longitude": -122.3176,
                "facility_type": None,
                "capacity": 40,
            }
        ]
    )
    osm = [
        {
            "source_id": "osm:way/1289748774",
            "name": "U-Park Lot 43",
            "address": "4259 Roosevelt Way Northeast",
            "latitude": 47.65941,
            "longitude": -122.31761,
            "parking": "surface",
            "access": "yes",
            "fee": "yes",
            "capacity": 40,
            "updated_at": "2026-11-28T00:00:00Z",
        }
    ]
    clean, review = resolve_offstreet_parking(sdot, osm)
    assert review.empty
    assert len(clean) == 1
    row = clean.iloc[0]
    assert row["facility_type"] == "car_parking_lot"
    assert row["access_status"] == "public"
    assert row["verification_status"] == "cross_source_matched"
    assert row["pricing_status"] == "paid"
    provenance = json.loads(row["source_provenance"])
    assert provenance["sdot_object_id"] == "1001"
    assert provenance["sdot_buslic_id"] == "BL-43"
    assert provenance["osm_id"] == "osm:way/1289748774"


@pytest.mark.parametrize("matched", [False, True])
def test_conditional_access_is_opt_in_and_fee_is_not_a_rate(matched):
    location = {
        "name": "Example Garage", "address": "4259 Roosevelt Way NE",
        "latitude": 47.6594, "longitude": -122.3176, "facility_type": "parking_garage",
    }
    osm = [{
        **location,
        "source_id": "osm:way/1",
        "parking_rate": "yes",
        "osm_tags": {
            "access": "yes",
            "motorcar:conditional": "permit @ (Mo-Fr 06:00-21:00)",
            "fee": "yes",
            "fee:conditional": "no @ (Su)",
        },
    }]
    city = pd.DataFrame([{**location, "source_id": "1"}]) if matched else pd.DataFrame()
    clean, _ = resolve_offstreet_parking(city, osm)
    row = clean.iloc[0]
    assert row["access_status"] == "unknown"
    assert row["verification_status"] == "unverified"
    assert row["pricing_status"] == "unknown"
    assert pd.isna(row["parking_rate"])
    provenance = json.loads(row["source_provenance"])
    assert "permit @" in provenance["access_conditions"]
    assert "no @ (Su)" in provenance["price_conditions"]
    assert filter_recommended_parking(clean).empty
    assert len(filter_recommended_parking(clean, include_unverified=True)) == 1


def test_operator_evidence_requires_matching_identity_and_preserves_source_restrictions(tmp_path):
    osm = {
        "source_id": "osm:way/1", "name": "Example Garage", "parking": "underground",
        "latitude": 47.6594, "longitude": -122.3176,
    }
    evidence = {
        "expected_name": "Example Garage", "access_status": "public", "pricing_status": "paid",
        "address": "1 Example Ave", "parking_rate": "$5/hour",
        "restrictions": "Visitors use level 2.",
        "verification_url": "https://example.org/garage", "verified_at": "2026-12-12",
    }
    path = tmp_path / "curation.json"
    path.write_text(json.dumps({"osm_parking:osm:way/1": evidence}))
    curation = load_parking_curation(path)

    clean, review = resolve_offstreet_parking(pd.DataFrame(), [osm], curation=curation)
    assert review.empty
    assert clean.iloc[0]["verification_status"] == "manually_verified"
    assert clean.iloc[0]["parking_rate"] == "$5/hour"
    provenance = json.loads(clean.iloc[0]["source_provenance"])
    assert provenance["osm_id"] == "osm:way/1"
    assert provenance["verification_url"] == evidence["verification_url"]
    assert len(filter_recommended_parking(clean)) == 1

    clean, review = resolve_offstreet_parking(
        pd.DataFrame(), [{**osm, "name": "A Different Garage"}], curation=curation,
    )
    assert review["review_reason"].tolist() == ["curation_identity_mismatch"]
    assert filter_recommended_parking(clean).empty

    limited = {**osm, "access": "yes", "access:conditional": "permit @ (Mo-Fr)"}
    clean, review = resolve_offstreet_parking(pd.DataFrame(), [limited], curation=curation)
    assert review["review_reason"].tolist() == ["curation_source_conflict"]
    assert filter_recommended_parking(clean).empty

@pytest.mark.parametrize("raw_shape", ["flat", "extracted"])
@pytest.mark.parametrize("restriction", ["motorcar", "motor_vehicle", "vehicle"])
def test_motorcar_restriction_excludes_matched_public_parking(raw_shape, restriction):
    location = {
        "name": "University Garage", "address": "4259 Roosevelt Way NE",
        "latitude": 47.6594, "longitude": -122.3176,
        "facility_type": "parking_garage",
    }
    tags = {"access": "yes", restriction: "no"}
    osm = {**location, "source_id": "osm:way/123"}
    if raw_shape == "flat":
        osm.update(tags)
    else:
        osm.update(access_status="public", osm_tags=tags)

    clean, review = resolve_offstreet_parking(
        pd.DataFrame([{**location, "source_id": "42"}]), [osm],
    )
    assert clean.empty
    assert review.loc[0, "access_status"] == "prohibited"
    assert review.loc[0, "review_reason"] == "excluded_private_or_prohibited"
    assert map_osm_access_status("yes", "no") == "prohibited"
    assert map_osm_access_status("yes", "destination") == "unknown"
    assert map_osm_access_status("private", "yes", motor_vehicle_tag="no") == "public"


@pytest.mark.parametrize("unknown_first", [True, False])
def test_sdot_location_deduplication_retains_classified_parking(unknown_first):
    location = {
        "name": "University Garage", "address": "4259 Roosevelt Way NE",
        "latitude": 47.6594, "longitude": -122.3176,
    }
    unknown = {**location, "source_id": "41"}
    garage = {**location, "source_id": "42", "facility_type": "parking_garage"}
    records = [unknown, garage] if unknown_first else [garage, unknown]
    clean, review = resolve_offstreet_parking(pd.DataFrame(records), [])
    assert clean["facility_type"].tolist() == ["parking_garage"]
    assert review["source_id"].tolist() == ["41"]
    assert review["review_reason"].tolist() == ["duplicate_sdot_location"]


def test_unknown_v2_statuses_cannot_turn_into_public_parking():
    raw = pd.DataFrame([{
        "facility_id": "test:1", "source_id": "1", "source": "OpenStreetMap",
        "name": "Garage", "facility_type": "parking_garage",
        "latitude": 47.6594, "longitude": -122.3176,
        "access_status": "publc", "verification_status": "unverifed", "pricing_status": "no",
    }])
    clean, review = clean_transportation_facilities(raw, include_parking_v2=True)
    assert clean.loc[0, "access_status"] == "unknown"
    assert clean.loc[0, "verification_status"] == "unverified"
    assert clean.loc[0, "pricing_status"] == "unknown"
    assert filter_recommended_parking(clean).empty
    assert review.loc[0, "review_reason"].startswith("invalid parking status")


def test_operator_only_similarity_is_rejected():
    sdot = pd.DataFrame(
        [
            {
                "source_id": "58",
                "name": "IMPARK 58",
                "address": "100 Pike St",
                "latitude": 47.6090,
                "longitude": -122.3390,
                "facility_type": None,
                "capacity": 30,
            }
        ]
    )
    osm = [
        {
            "source_id": "osm:way/999",
            "name": "Impark Midtown Parking Lot 61",
            "address": "200 Pine St",
            "latitude": 47.6091,
            "longitude": -122.3390,
            "parking": "surface",
            "access": "yes",
            "fee": "yes",
        }
    ]
    clean, _ = resolve_offstreet_parking(sdot, osm)
    assert len(clean) == 2
    assert set(clean["verification_status"]) == {"unverified", "source_verified"}
    sdot_row = clean[clean["source_id"] == "58"].iloc[0]
    assert sdot_row["facility_type"] == "offstreet_parking_unknown"
    assert pd.isna(json.loads(sdot_row["source_provenance"]).get("osm_id"))


def test_capacity_conflict_and_collisions_are_quarantined():
    sdot = pd.DataFrame(
        [
            {
                "source_id": "53",
                "name": "U Park 53",
                "address": "425 S Washington St",
                "latitude": 47.5999,
                "longitude": -122.3282,
                "facility_type": None,
                "capacity": 539,
            },
            {
                "source_id": "70",
                "name": "Shared Lot A",
                "address": "500 Main St",
                "latitude": 47.6005,
                "longitude": -122.3280,
                "facility_type": None,
                "capacity": 20,
            },
            {
                "source_id": "71",
                "name": "Shared Lot B",
                "address": "500 Main St",
                "latitude": 47.60051,
                "longitude": -122.32801,
                "facility_type": None,
                "capacity": 20,
            },
        ]
    )
    osm = [
        {
            "source_id": "osm:way/27183156",
            "name": "U-Park System #53",
            "address": "425 S Washington St",
            "latitude": 47.59991,
            "longitude": -122.32821,
            "parking": "surface",
            "access": "yes",
            "fee": "yes",
            "capacity": 75,
        },
        {
            "source_id": "osm:way/500",
            "name": "Main St Parking",
            "address": "500 Main St",
            "latitude": 47.60052,
            "longitude": -122.32802,
            "parking": "surface",
            "access": "yes",
        },
    ]
    clean, review = resolve_offstreet_parking(sdot, osm)
    assert "conflict_flagged" in set(review["review_reason"])
    u_park = clean[clean["source_id"] == "53"].iloc[0]
    assert u_park["verification_status"] == "conflict_flagged"
    assert json.loads(u_park["conflict_details"])["capacity"] == {"sdot": 539, "osm": 75}
    lot_a = clean[clean["source_id"] == "70"].iloc[0]
    assert lot_a["verification_status"] == "conflict_flagged"
    assert json.loads(lot_a["conflict_details"])["collision"]["type"] == "N:1"


def test_private_prohibited_exclusion_and_visibility_filter():
    sdot = pd.DataFrame(
        [
            {
                "source_id": "1",
                "name": "Diamond WX33",
                "address": "4000 Brooklyn Ave NE",
                "latitude": 47.6560,
                "longitude": -122.3140,
                "facility_type": None,
                "capacity": 25,
            }
        ]
    )
    osm = [
        {
            "source_id": "osm:way/10",
            "name": "Private Lot",
            "address": "4000 Brooklyn Ave NE",
            "latitude": 47.65601,
            "longitude": -122.31401,
            "parking": "surface",
            "access": "private",
        },
        {
            "source_id": "osm:way/11",
            "name": "Merchants Customer Lot",
            "address": "616 6th Ave S",
            "latitude": 47.5968,
            "longitude": -122.3264,
            "parking": "surface",
            "access": "customers",
            "fee": "yes",
        },
        {
            "source_id": "osm:way/12",
            "name": "Public Lot",
            "address": "611 S Lane St",
            "latitude": 47.5964,
            "longitude": -122.3260,
            "parking": "surface",
            "access": "yes",
            "fee": "yes",
        },
    ]
    clean, review = resolve_offstreet_parking(sdot, osm)
    assert "excluded_private_or_prohibited" in set(review["review_reason"])
    assert set(clean["source_id"]) == {"osm:way/11", "osm:way/12"}
    public_only = filter_recommended_parking(
        clean, include_restricted=False, include_unverified=False
    )
    assert public_only["source_id"].tolist() == ["osm:way/12"]
    with_customers = filter_recommended_parking(
        clean, include_restricted=True, include_unverified=False
    )
    assert set(with_customers["source_id"]) == {"osm:way/11", "osm:way/12"}


def test_extract_osm_parking_missing_optional_deps_raises_data_load_error(tmp_path, monkeypatch):
    real_import = builtins.__import__

    def fake_import(name, *args, **kwargs):
        if name == "osmium" or name.startswith("shapely"):
            raise ImportError("missing optional osm extra")
        return real_import(name, *args, **kwargs)

    monkeypatch.setattr(builtins, "__import__", fake_import)
    with pytest.raises(DataLoadError, match="optional 'osm' extra"):
        extract_osm_parking(tmp_path / "absent.osm.pbf")


def test_one_to_many_collision_and_empty_inputs():
    empty_clean, empty_review = resolve_offstreet_parking(pd.DataFrame(), [])
    assert empty_clean.empty and empty_review.empty
    assert tuple(empty_clean.columns) == PARKING_V2_COLUMNS

    sdot = pd.DataFrame(
        [
            {
                "source_id": "90",
                "name": "Convention Center Lot",
                "address": "705 Pike St",
                "latitude": 47.6115,
                "longitude": -122.3325,
                "facility_type": None,
                "capacity": 100,
            }
        ]
    )
    osm = [
        {
            "source_id": "osm:way/901",
            "name": "Convention Center West",
            "address": "705 Pike St",
            "latitude": 47.61151,
            "longitude": -122.33251,
            "parking": "underground",
            "access": "yes",
        },
        {
            "source_id": "osm:way/902",
            "name": "Convention Center East",
            "address": "705 Pike St",
            "latitude": 47.61152,
            "longitude": -122.33252,
            "parking": "underground",
            "access": "yes",
        },
    ]
    clean, review = resolve_offstreet_parking(sdot, osm)
    assert len(clean) == 1
    assert clean.loc[0, "verification_status"] == "conflict_flagged"
    collision = json.loads(clean.loc[0, "conflict_details"])["collision"]
    assert collision["type"] == "1:N"
    assert set(collision["osm_ids"]) == {"osm:way/901", "osm:way/902"}
    assert "conflict_flagged" in set(review["review_reason"])


@pytest.mark.parametrize("offset,expected", [(0.00015, 1), (0.01, 2)])
def test_operator_duplicate_requires_close_identity_and_quarantines_capacity(offset, expected):
    city = pd.DataFrame([{
        "source_id": "21", "name": "Public Market Garage", "address": "1 Western AV, Seattle, WA",
        "latitude": 47.61 + offset, "longitude": -122.34,
        "facility_type": "parking_garage", "capacity": 540,
    }])
    osm = {
        "source_id": "osm:way/2", "name": "Pike Place Market Parking",
        "address": "1 Western Avenue",
        "parking": "multi-storey", "latitude": 47.61, "longitude": -122.34, "capacity": 575,
    }
    rule = {
        "expected_name": osm["name"], "access_status": "public", "pricing_status": "paid",
        "address": osm["address"], "parking_rate": "$8/hour", "restrictions": "Check hours",
        "verification_url": "https://example.org/garage", "verified_at": "2026-12-12",
        "duplicate_id": "seattle_offstreet:21", "duplicate_name": "Public Market Garage",
        "duplicate_address": "1 Western AV, Seattle, WA",
    }
    clean, review = resolve_offstreet_parking(
        city, [osm], curation={"osm_parking:osm:way/2": rule},
    )
    assert len(clean) == expected
    if expected == 1:
        assert clean.capacity.isna().all()
        assert "operator_confirmed_duplicate" in review.review_reason.tolist()
    else:
        assert "duplicate_identity_mismatch" in review.review_reason.tolist()


@pytest.mark.parametrize("address,kind,expected", [
    ("1 Example Ave", None, True),
    ("2 Example Ave", None, False),
    ("1 Example Ave", "car_parking_lot", False),
])
def test_city_operator_evidence_requires_address_and_compatible_type(
    tmp_path, address, kind, expected,
):
    city = pd.DataFrame([{
        "source_id": "1", "name": "Operator 1", "address": address,
        "latitude": 47.61, "longitude": -122.34, "facility_type": kind, "capacity": 20,
    }])
    rule = {
        "expected_name": "Operator 1", "expected_address": "1 Example Ave",
        "display_name": "Reviewed Garage", "facility_type": "parking_garage",
        "access_status": "public", "pricing_status": "unknown", "address": "1 Example Ave",
        "parking_rate": "Check signs.", "restrictions": "Check opening hours.",
        "verification_url": "https://example.org/garage", "verified_at": "2026-12-12",
    }
    path = tmp_path / "review.json"
    path.write_text(json.dumps({"seattle_offstreet:1": rule}))
    clean, review = resolve_offstreet_parking(city, [], curation=load_parking_curation(path))
    if expected:
        assert clean.loc[0, "name"] == "Reviewed Garage"
        assert clean.loc[0, "facility_type"] == "parking_garage"
        assert len(filter_recommended_parking(clean)) == 1
        assert review.empty
    else:
        assert filter_recommended_parking(clean).empty
        assert "curation_identity_mismatch" in review.review_reason.tolist()


@pytest.mark.parametrize(
    "tag", ["street_side", "lane", "on_kerb", "half_on_kerb", "shoulder", "no"],
)
def test_street_tags_never_supply_garage_access(tag):
    base = {"name": "Garage 1", "address": "10 Main St", "latitude": 47.6, "longitude": -122.3}
    city = pd.DataFrame([{**base, "source_id": "1", "facility_type": "parking_garage"}])
    osm = [{**base, "source_id": "osm:way/9", "osm_tags": {"parking": tag, "access": "yes"}}]
    clean, review = resolve_offstreet_parking(city, osm)
    assert clean.source_id.tolist() == ["1"]
    assert clean.access_status.tolist() == ["unknown"]
    assert review.source_id.tolist() == ["osm:way/9"]
    assert review.review_reason.tolist() == [
        "explicit_no_parking" if tag == "no" else "street_parking_out_of_scope"
    ]


def test_venue_evidence_does_not_follow_a_relocated_garage(tmp_path):
    evidence = {"osm_parking:osm:way/1": {
        "expected_name": "Garage", "expected_point": "47.6,-122.3",
        "verification_url": "https://example.org", "verified_at": "2026-12-14",
        "access_status": "customers", "pricing_status": "paid", "parking_rate": "Posted",
        "restrictions": "Visitors", "address": "10 Main St",
    }}
    path = tmp_path / "evidence.json"
    path.write_text(json.dumps(evidence))
    osm = [{"name": "Garage", "source_id": "osm:way/1", "parking": "multi-storey",
            "latitude": 47.61, "longitude": -122.3}]
    rules = load_parking_curation(path)
    clean, review = resolve_offstreet_parking(pd.DataFrame(), osm, curation=rules)
    assert clean.access_status.tolist() == ["unknown"]
    assert review.review_reason.tolist() == ["curation_identity_mismatch"]
    osm[0]["latitude"] = 47.6
    clean, _ = resolve_offstreet_parking(pd.DataFrame(), osm, curation=rules)
    assert clean.access_status.tolist() == ["customers"]
