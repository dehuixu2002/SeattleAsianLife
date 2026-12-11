"""Regression tests for P0/P1 data pipeline, Parking V2, and API fixes."""

import json
from pathlib import Path

import pandas as pd
import pytest

from SeattleAsianLife.data_processing import clean_places
from SeattleAsianLife.geospatial import find_nearby_facilities
from SeattleAsianLife.guide_export import export_preview
from SeattleAsianLife.inspection_processing import clean_inspections
from SeattleAsianLife.inspections import get_inspection_history
from SeattleAsianLife.matching import match_inspections
from SeattleAsianLife.models import (
    FACILITIES_COLUMNS,
    INSPECTIONS_COLUMNS,
    KING_COUNTY_RAW_COLUMNS,
    MATCHES_COLUMNS,
    PARKING_V2_COLUMNS,
    PLACES_COLUMNS,
)
from SeattleAsianLife.parking_enrichment import _extract_lot_numbers, resolve_offstreet_parking
from SeattleAsianLife.place_classification import classify_destination
from SeattleAsianLife.transportation_data import (
    clean_transportation_facilities,
    load_transportation_facilities,
)

FIXTURES = Path(__file__).parent / "fixtures"


@pytest.mark.parametrize(
    "cuisine",
    ["bubble tea", "asian fusion", "korean bbq", "banh mi"],
)
def test_classify_destination_accepts_space_delimited_asian_cuisines(cuisine):
    result = classify_destination(
        {
            "name": "SYNTHETIC: Tea House",
            "category": "cafe",
            "cuisine": cuisine,
            "source_id": "osm:node/101",
            "osm_tags": {},
        }
    )
    assert result["status"] == "confirmed"
    assert result["reason"] == "asian_cuisine_tag"
    assert result["evidence"] == [f"cuisine={cuisine}"]


def test_classify_destination_rejects_space_delimited_unrelated_cuisine():
    result = classify_destination(
        {
            "name": "SYNTHETIC: Grill",
            "category": "restaurant",
            "cuisine": "steak house",
            "source_id": "osm:node/102",
            "osm_tags": {},
        }
    )
    assert result["status"] == "rejected"
    assert result["reason"] == "explicit_unrelated_cuisine"


def test_operator_phrase_stopwords_do_not_cause_false_parking_matches():
    sdot = pd.DataFrame(
        [
            {
                "source_id": "10",
                "name": "U-Park Garage",
                "address": "100 Pine St",
                "latitude": 47.6090,
                "longitude": -122.3390,
                "facility_type": None,
                "capacity": 30,
            },
            {
                "source_id": "11",
                "name": "SP+ Parking",
                "address": "300 Union St",
                "latitude": 47.6080,
                "longitude": -122.3380,
                "facility_type": None,
                "capacity": 25,
            },
        ]
    )
    osm = [
        {
            "source_id": "osm:way/10",
            "name": "U Park Lot",
            "address": "200 Pike St",
            "latitude": 47.6091,
            "longitude": -122.3390,
            "parking": "surface",
            "access": "yes",
        },
        {
            "source_id": "osm:way/11",
            "name": "SP Plus Garage",
            "address": "400 Seneca St",
            "latitude": 47.6081,
            "longitude": -122.3380,
            "parking": "multi-storey",
            "access": "yes",
        },
    ]
    clean, _ = resolve_offstreet_parking(sdot, osm)
    assert len(clean) == 4
    assert all(
        pd.isna(json.loads(val).get("osm_id"))
        for val in clean.loc[clean["source"] == "City of Seattle / SDOT", "source_provenance"]
    )


def test_resolve_offstreet_parking_handles_pd_na_and_strips_internal_review_keys():
    sdot = pd.DataFrame(
        [
            {
                "source_id": pd.NA,
                "OBJECTID": "201",
                "BUSLIC_ID": pd.NA,
                "name": "Nullable String Lot",
                "FAC_NAME": pd.NA,
                "address": pd.NA,
                "DEA_FACILITY_ADDRESS": "4200 Brooklyn Ave NE",
                "latitude": 47.6580,
                "longitude": -122.3140,
                "facility_type": pd.NA,
                "FAC_TYPE": pd.NA,
                "OUTOFSERV": pd.NA,
                "capacity": 20,
            }
        ]
    ).astype(
        {
            "source_id": "string",
            "OBJECTID": "string",
            "BUSLIC_ID": "string",
            "name": "string",
            "FAC_NAME": "string",
            "address": "string",
            "DEA_FACILITY_ADDRESS": "string",
            "facility_type": "string",
            "FAC_TYPE": "string",
            "OUTOFSERV": "string",
        }
    )
    osm = pd.DataFrame(
        [
            {
                "source_id": "osm:way/77",
                "name": pd.NA,
                "latitude": 47.6500,
                "longitude": -122.3100,
                "access": "private",
                "access_status": pd.NA,
                "facility_type": pd.NA,
                "pricing_status": pd.NA,
                "osm_tags": {"access": "private"},
                "_polygon": object(),
            }
        ]
    ).astype(
        {
            "source_id": "string",
            "name": "string",
            "access": "string",
            "access_status": "string",
            "facility_type": "string",
            "pricing_status": "string",
        }
    )

    clean, review = resolve_offstreet_parking(sdot, osm)
    assert len(clean) == 1
    assert clean.loc[0, "facility_type"] == "offstreet_parking_unknown"
    assert "_polygon" not in review.columns
    assert "_idx" not in review.columns
    assert review.loc[0, "review_reason"] == "excluded_private_or_prohibited"
    assert json.loads(review.loc[0, "osm_tags"]) == {"access": "private"}


def test_seattle_offstreet_preserves_buslic_id_into_parking_v2(tmp_path):
    geojson_path = tmp_path / "seattle_offstreet.geojson"
    geojson_path.write_text(
        json.dumps(
            {
                "type": "FeatureCollection",
                "features": [
                    {
                        "type": "Feature",
                        "geometry": {"type": "Point", "coordinates": [-122.3122, 47.6602]},
                        "properties": {
                            "OBJECTID": 268104,
                            "BUSLIC_ID": "BL-777",
                            "FAC_TYPE": None,
                            "DEA_FACILITY_NAME": "University Lot",
                            "DEA_FACILITY_ADDRESS": "4315 15th Ave NE",
                            "DEA_STALLS": 45,
                        },
                    }
                ],
            }
        ),
        encoding="utf-8",
    )
    raw, _ = load_transportation_facilities(geojson_path, "seattle_offstreet")
    clean, _ = resolve_offstreet_parking(raw, [])
    provenance = json.loads(clean.loc[0, "source_provenance"])
    assert provenance["sdot_buslic_id"] == "BL-777"

    v1_clean, v1_review = clean_transportation_facilities(raw)
    assert v1_clean.empty
    assert len(v1_review) == 1


def test_api_serves_parking_v2_and_handles_na_place_ids_and_cors(monkeypatch, tmp_path):
    pytest.importorskip("httpx")
    pytest.importorskip("fastapi")
    from fastapi.testclient import TestClient

    from SeattleAsianLife.api.app import create_app

    places_df = pd.read_csv(FIXTURES / "sample_places_clean.csv", dtype="string")
    places_df.loc[len(places_df)] = {col: pd.NA for col in PLACES_COLUMNS}
    places_csv = tmp_path / "places_with_na.csv"
    places_df.to_csv(places_csv, index=False)

    sdot_raw = pd.DataFrame(
        [
            {
                "source_id": "301",
                "BUSLIC_ID": "BL-301",
                "name": "Verified Garage",
                "address": "4200 Brooklyn Ave NE",
                "latitude": 47.6579,
                "longitude": -122.3131,
                "facility_type": "parking_garage",
                "capacity": 50,
            },
            {
                "source_id": "302",
                "BUSLIC_ID": "BL-302",
                "name": "Brooklyn Surface Annex",
                "address": "4210 Brooklyn Ave NE",
                "latitude": 47.6585,
                "longitude": -122.3138,
                "facility_type": None,
                "capacity": 20,
            },
        ]
    )
    osm_raw = [
        {
            "source_id": "osm:way/301",
            "name": "Verified Garage",
            "address": "4200 Brooklyn Ave NE",
            "latitude": 47.65791,
            "longitude": -122.31311,
            "parking": "multi-storey",
            "access": "yes",
            "fee": "yes",
            "capacity": 50,
        }
    ]
    v2_clean, _ = resolve_offstreet_parking(sdot_raw, osm_raw)
    transit_row = {
        col: None for col in PARKING_V2_COLUMNS
    }
    transit_row.update(
        {
            "facility_id": "metro_gtfs:1",
            "facility_type": "bus_stop",
            "name": "15th Ave Stop",
            "latitude": 47.65785,
            "longitude": -122.31315,
            "source": "King County Metro",
            "source_id": "1",
            "source_provenance": json.dumps({"gtfs_stop_id": "1"}),
        }
    )
    facilities_v2 = pd.concat(
        [v2_clean, pd.DataFrame([transit_row], columns=PARKING_V2_COLUMNS)],
        ignore_index=True,
    )
    facilities_csv = tmp_path / "facilities_v2.csv"
    facilities_v2.to_csv(facilities_csv, index=False)

    monkeypatch.delenv("SEATTLEASIANLIFE_PLACES_MANIFEST", raising=False)
    monkeypatch.setenv("SEATTLEASIANLIFE_PLACES_CSV", str(places_csv))
    monkeypatch.setenv("SEATTLEASIANLIFE_FACILITIES_CSV", str(facilities_csv))
    monkeypatch.delenv("SEATTLEASIANLIFE_INSPECTIONS_CSV", raising=False)
    monkeypatch.delenv("SEATTLEASIANLIFE_MATCHES_CSV", raising=False)

    with TestClient(create_app()) as http:
        assert http.get("/api/v1/places/not-a-place").status_code == 404

        cors = http.get("/api/v1/health", headers={"Origin": "http://127.0.0.1:4173"})
        assert cors.headers.get("access-control-allow-origin") == "http://127.0.0.1:4173"

        status = {s["source_key"]: s for s in http.get("/api/v1/data-status").json()["sources"]}
        assert status["seattle_offstreet"]["status"] == "loaded"
        assert status["seattle_offstreet"]["record_count"] == 2

        default_acc = http.get("/api/v1/places/sal_osm_node_900001/accessibility").json()
        assert default_acc["transit_stops"][0]["source_provenance"] == {"gtfs_stop_id": "1"}
        assert len(default_acc["car_parking"]) == 1
        verified = default_acc["car_parking"][0]
        assert verified["verification_status"] == "cross_source_matched"
        assert verified["access_status"] == "public"
        assert verified["source_provenance"]["sdot_buslic_id"] == "BL-301"

        all_acc = http.get(
            "/api/v1/places/sal_osm_node_900001/accessibility",
            params={"include_unverified_parking": True},
        ).json()
        assert {f["facility_type"] for f in all_acc["car_parking"]} == {
            "parking_garage",
            "offstreet_parking_unknown",
        }


def test_api_strips_stale_static_notice_when_car_parking_filtered_empty(monkeypatch, tmp_path):
    pytest.importorskip("httpx")
    pytest.importorskip("fastapi")
    from fastapi.testclient import TestClient

    from SeattleAsianLife.api.app import create_app

    facilities = pd.read_csv(FIXTURES / "sample_facilities.csv", dtype="string")
    no_bike = facilities[facilities["facility_type"] != "bicycle_rack"]
    csv_path = tmp_path / "facilities_no_bike.csv"
    no_bike.to_csv(csv_path, index=False)

    monkeypatch.delenv("SEATTLEASIANLIFE_PLACES_MANIFEST", raising=False)
    monkeypatch.setenv("SEATTLEASIANLIFE_PLACES_CSV", str(FIXTURES / "sample_places_clean.csv"))
    monkeypatch.setenv("SEATTLEASIANLIFE_FACILITIES_CSV", str(csv_path))

    with TestClient(create_app()) as http:
        res = http.get("/api/v1/places/sal_osm_node_900001/accessibility").json()
        assert res["status"] == "available"
        assert res["car_parking"] == []
        assert "Parking capacity and rates" not in (res.get("message") or "")


def test_inspections_strips_establishment_ids_and_rejects_blank_id():
    inspections = pd.DataFrame(
        [
            {
                "inspection_id": "e1__s1__0",
                "establishment_id": " e1 ",
                "inspection_serial_num": "s1",
                "business_name": "Noodle Shop",
                "address": "100 Main St",
                "city": "Seattle",
                "zip_code": "98105",
                "inspection_date": pd.Timestamp("2026-06-01"),
                "inspection_type": "Routine",
                "inspection_score": 0.0,
                "inspection_result": "Satisfactory",
                "grade": "Excellent",
                "inspection_closed_business": "No",
                "violation_type": None,
                "violation_description": None,
                "violation_points": 0.0,
                "source": "Public Health - Seattle & King County",
            }
        ],
        columns=INSPECTIONS_COLUMNS,
    )
    matches = pd.DataFrame(
        [
            {
                "place_id": "p1",
                "establishment_id": "e1",
                "match_status": "confirmed",
                "match_method": "exact_name_address_city",
                "match_score": 1.0,
            },
            {
                "place_id": "p_blank",
                "establishment_id": "   ",
                "match_status": "confirmed",
                "match_method": "exact_name_address_city",
                "match_score": 1.0,
            },
        ],
        columns=MATCHES_COLUMNS,
    )

    found = get_inspection_history("p1", inspections, matches)
    assert found["status"] == "available"
    assert len(found["inspections"]) == 1

    blank = get_inspection_history("p_blank", inspections, matches)
    assert blank["status"] == "unavailable"
    assert blank["match_status"] == "unmatched"


def test_export_preview_rejects_nan_values(tmp_path):
    with pytest.raises(ValueError):
        export_preview(
            tmp_path / "bad.html",
            places=[{"name": "Bad Place", "latitude": float("nan"), "longitude": -122.3}],
        )


def test_clean_inspections_strips_float_zip_code_suffix():
    raw = pd.DataFrame(
        [
            {
                **{col: None for col in KING_COUNTY_RAW_COLUMNS},
                "name": "Zip Cafe",
                "inspection_date": "2026-08-14",
                "address": "100 Main St",
                "city": "Seattle",
                "zip_code": 98105.0,
                "inspection_result": "Satisfactory",
                "business_id": "est-zip",
                "inspection_serial_num": "ser-zip",
            }
        ],
        columns=KING_COUNTY_RAW_COLUMNS,
    )
    clean, review = clean_inspections(raw)
    assert review.empty
    assert clean.loc[0, "zip_code"] == "98105"


def test_clean_places_detects_pairwise_coordinate_conflict_beyond_first_row():
    base = {
        "name": "Duplicate Cafe",
        "category": "cafe",
        "cuisine": "japanese",
        "source": "OpenStreetMap",
        "source_id": "osm:node/555",
    }
    raw = pd.DataFrame(
        [
            {**base, "latitude": 47.6500, "longitude": -122.3100},
            {**base, "latitude": 47.65035, "longitude": -122.3100},  # ~39m north
            {**base, "latitude": 47.64965, "longitude": -122.3100},  # ~39m south (~78m apart)
        ]
    )
    clean, review = clean_places(raw)
    assert clean.empty
    assert len(review) == 3
    assert review["review_reason"].eq("conflicting_source_records:coordinates").all()


def test_extract_lot_numbers_skips_hours_and_deduplicates_duplicate_source_ids():
    assert _extract_lot_numbers("24 Hour Lot 5") == {"5"}

    sdot = pd.DataFrame(
        [
            {
                "source_id": "dup-1",
                "name": "Lot Alpha",
                "latitude": 47.61,
                "longitude": -122.33,
                "capacity": 10,
            },
            {
                "source_id": "dup-1",
                "name": "Lot Alpha",
                "latitude": 47.61,
                "longitude": -122.33,
                "capacity": 10,
            },
        ]
    )
    osm = [
        {
            "source_id": "osm:way/dup",
            "name": "OSM Garage",
            "latitude": 47.62,
            "longitude": -122.34,
            "access": "yes",
        },
        {
            "source_id": "osm:way/dup",
            "name": "OSM Garage",
            "latitude": 47.62,
            "longitude": -122.34,
            "access": "yes",
        },
    ]
    clean, review = resolve_offstreet_parking(sdot, osm)
    assert len(clean) == 2
    assert set(review["review_reason"]) == {"duplicate_sdot_id", "duplicate_osm_id"}


def test_matching_normalizes_directional_abbreviations_and_token_candidates():
    places = pd.DataFrame(
        [
            {
                "place_id": "p_dir",
                "name": "Ave Bistro",
                "address": "4120 University Way NE",
                "city": "Seattle",
                "zip_code": "98105",
            },
            {
                "place_id": "p_tok",
                "name": "Pho House Seattle",
                "address": "999 Pine St",
                "city": "Seattle",
                "zip_code": "98101",
            },
        ]
    )
    inspections = pd.DataFrame(
        [
            {
                "establishment_id": "e_dir",
                "business_name": "Ave Bistro",
                "address": "4120 University Way Northeast",
                "city": "Seattle",
                "zip_code": "98105",
            },
            {
                "establishment_id": "e_tok",
                "business_name": "Pho House",
                "address": "100 Main St",
                "city": "Seattle",
                "zip_code": "98104",
            },
        ]
    )
    matched = match_inspections(places, inspections).set_index("place_id")
    assert matched.loc["p_dir", "match_status"] == "confirmed"
    assert matched.loc["p_dir", "establishment_id"] == "e_dir"
    assert matched.loc["p_tok", "match_status"] == "uncertain"
    assert matched.loc["p_tok", "match_method"] == "partial_name_or_address"


def test_clean_inspections_preserves_local_calendar_date_for_offset_timestamps():
    raw = pd.DataFrame(
        [
            {
                **{col: None for col in KING_COUNTY_RAW_COLUMNS},
                "name": "Evening Cafe",
                "inspection_date": "2026-08-14T18:00:00-07:00",
                "address": "100 Main St",
                "city": "Seattle",
                "inspection_result": "Satisfactory",
                "business_id": "est-tz",
                "inspection_serial_num": "ser-tz",
            }
        ],
        columns=KING_COUNTY_RAW_COLUMNS,
    )
    clean, review = clean_inspections(raw)
    assert review.empty
    assert clean.loc[0, "inspection_date"] == pd.Timestamp("2026-08-14")


def test_seattle_street_supports_multilinestring_geometry(tmp_path):
    geojson_path = tmp_path / "seattle_street.geojson"
    geojson_path.write_text(
        json.dumps(
            {
                "type": "FeatureCollection",
                "features": [
                    {
                        "type": "Feature",
                        "geometry": {
                            "type": "MultiLineString",
                            "coordinates": [
                                [[-122.3131, 47.6578], [-122.3131, 47.6580]],
                                [[-122.3140, 47.6590], [-122.3140, 47.6600]],
                            ],
                        },
                        "properties": {
                            "OBJECTID": 5001,
                            "UNITDESC": "Brooklyn Ave NE",
                            "PARKING_CATEGORY": "Paid Parking",
                        },
                    }
                ],
            }
        ),
        encoding="utf-8",
    )
    raw, _ = load_transportation_facilities(geojson_path, "seattle_street")
    clean, review = clean_transportation_facilities(raw)
    assert review.empty
    assert len(clean) == 1
    assert clean.loc[0, "facility_type"] == "street_parking"
    assert clean.loc[0, "latitude"] == pytest.approx(47.6595, abs=1e-4)


def test_sdot_address_with_city_state_zip_matches_osm_street_address():
    sdot = pd.DataFrame(
        [
            {
                "source_id": "401",
                "name": "Ave Surface Lot",
                "address": "4315 15TH AVE NE, SEATTLE, WA 98105",
                "latitude": 47.6602,
                "longitude": -122.3122,
                "facility_type": None,
                "capacity": 40,
            }
        ]
    )
    osm = [
        {
            "source_id": "osm:way/401",
            "name": "Public Lot",
            "address": "4315 15th Ave NE",
            "latitude": 47.6603,
            "longitude": -122.3123,
            "parking": "surface",
            "access": "yes",
            "capacity": 40,
        }
    ]
    clean, _ = resolve_offstreet_parking(sdot, osm)
    assert len(clean) == 1
    assert clean.loc[0, "verification_status"] == "cross_source_matched"
    assert clean.loc[0, "access_status"] == "public"


def test_matching_normalizes_unit_designators_against_comma_unit():
    places = pd.DataFrame(
        [
            {
                "place_id": "p_unit",
                "name": "Di Fiora",
                "address": "1320 University Street Unit 1",
                "city": "Seattle",
                "zip_code": "98101",
            }
        ]
    )
    inspections = pd.DataFrame(
        [
            {
                "establishment_id": "e_unit",
                "business_name": "Di Fiora",
                "address": "1320 UNIVERSITY ST, 1",
                "city": "SEATTLE",
                "zip_code": "98101",
            }
        ]
    )
    matched = match_inspections(places, inspections).set_index("place_id")
    assert matched.loc["p_unit", "match_status"] == "confirmed"
    assert matched.loc["p_unit", "establishment_id"] == "e_unit"


def test_geospatial_bbox_prefilter_preserves_hits_and_unavailable_dirty_frame():
    rows = [
        {
            "facility_id": f"far_{idx}",
            "facility_type": "bus_stop",
            "name": f"Far Stop {idx}",
            "latitude": 47.75,
            "longitude": -122.31,
            "source": "King County Metro",
            "source_id": str(idx),
        }
        for idx in range(250)
    ]
    rows.append(
        {
            "facility_id": "near_1",
            "facility_type": "bus_stop",
            "name": "Near Stop",
            "latitude": 47.6579,
            "longitude": -122.3131,
            "source": "King County Metro",
            "source_id": "near",
        }
    )
    frame = pd.DataFrame(rows, columns=FACILITIES_COLUMNS)
    res = find_nearby_facilities((47.6578, -122.3131), frame, radius_m=500.0)
    assert res["status"] == "available"
    assert [item["facility_id"] for item in res["facilities"]] == ["near_1"]

    all_dirty = frame.assign(latitude=pd.NA)
    dirty_res = find_nearby_facilities((47.6578, -122.3131), all_dirty, radius_m=500.0)
    assert dirty_res["status"] == "unavailable"
