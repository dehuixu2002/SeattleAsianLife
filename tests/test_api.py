"""Exercise v1 routes with offline, canonical Final Project fixtures."""

import json
from pathlib import Path
from shutil import copyfile

import pandas as pd
import pytest

from SeattleAsianLife.models import INSPECTION_DISCLAIMER, DataLoadError
from SeattleAsianLife.place_snapshots import publish_places, sha256_file

pytest.importorskip("httpx", reason="install .[api,dev] for HTTP contract tests")
pytest.importorskip("fastapi", reason="install .[api,dev] for HTTP contract tests")

from fastapi.testclient import TestClient  # noqa: E402

from SeattleAsianLife.api.app import create_app  # noqa: E402
from SeattleAsianLife.api.dependencies import (  # noqa: E402
    InspectionReader,
    SnapshotStore,
    load_snapshots,
)

FIXTURES = Path(__file__).parent / "fixtures"
PLACE_ID = "sal_osm_node_900001"
API = "/api/v1"


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setenv("SEATTLEASIANLIFE_PLACES_CSV", str(FIXTURES / "sample_places_clean.csv"))
    monkeypatch.setenv("SEATTLEASIANLIFE_FACILITIES_CSV", str(FIXTURES / "sample_facilities.csv"))
    monkeypatch.delenv("SEATTLEASIANLIFE_INSPECTIONS_CSV", raising=False)
    monkeypatch.delenv("SEATTLEASIANLIFE_MATCHES_CSV", raising=False)
    store = load_snapshots()
    store.source_availability = {"bicycle_parking": "not_loaded"}
    store.facilities = store.facilities.loc[store.facilities["facility_type"] != "bicycle_rack"]
    inspection = {
        "inspection_id": "PFE-SYN-1001__PFE-SER-2026-01__0",
        "establishment_id": "PFE-SYN-1001",
        "inspection_serial_num": "PFE-SER-2026-01",
        "business_name": "SYNTHETIC: U-DISTRICT NOODLE HOUSE",
        "inspection_date": "2026-08-14",
        "inspection_result": "Satisfactory",
        "violations": [{
            "violation_type": "RED", "violation_description": "Synthetic cold holding note",
            "violation_points": 5.0,
        }],
        "inspection_score": None,
        "zip_code": "98105",
        "source": "Public Health - Seattle & King County",
    }

    def fields(place_id):
        return {
            "place_id": place_id, "status": "available", "match_status": "confirmed",
            "disclaimer": INSPECTION_DISCLAIMER, "source": inspection["source"],
            "establishment_id": inspection["establishment_id"],
        }

    store.inspections = InspectionReader(
        history=lambda ident: {**fields(ident), "inspections": [inspection]},
        latest=lambda ident: {**fields(ident), "latest_inspection": inspection},
    )
    with TestClient(create_app(lambda: store)) as http:
        yield http


def test_search_detail_inspections_and_accessibility_contract(client):
    search = client.get(f"{API}/places", params={"cuisine": "chinese", "max_price": 20})
    assert search.status_code == 200
    body = search.json()
    place = body["places"][0]
    assert body["distance_unit"] == "meters"
    assert body["total_count"] == 2 and body["returned_count"] == 2
    assert body["origin"] is None and body["distance_caveat"] is None
    assert place["place_id"] == PLACE_ID
    path = f"{API}/places/{place['place_id']}"

    detail = client.get(path)
    assert detail.status_code == 200
    assert detail.json()["place"] == place
    assert detail.json()["accessibility_summary"] is None
    latest = detail.json()["inspection_summary"]["latest_inspection"]

    history = client.get(f"{path}/inspections")
    assert history.status_code == 200
    assert history.json()["inspections"] == [latest]
    assert history.json()["match_status"] == "confirmed"
    assert history.json()["disclaimer"] == INSPECTION_DISCLAIMER
    assert history.json()["latest_inspection"] == latest
    assert latest["inspection_score"] is None

    access = client.get(f"{path}/accessibility")
    assert access.status_code == 200
    assert access.json()["place_id"] == PLACE_ID
    assert access.json()["transit_stops"]
    assert access.json()["car_parking"] == []
    assert access.json()["source_availability"]["bicycle_parking"]["status"] == "not_loaded"
    assert access.json()["source_availability"]["car_parking"]["nearby_count"] == 0
    for response in (search, detail, history, access):
        json.dumps(response.json(), allow_nan=False)


def test_legacy_parking_needs_opt_in_without_fabricating_eligibility(client):
    path = f"{API}/places/{PLACE_ID}/accessibility"
    default = client.get(path, params={"mode": "driving"}).json()
    assert default["status"] == "empty" and default["car_parking"] == []
    opt_in = client.get(path, params={
        "mode": "driving", "include_unverified_parking": True, "include_restricted_parking": False,
    }).json()
    assert opt_in["status"] == "available"
    assert opt_in["source_availability"]["car_parking"]["nearby_count"] == 1
    garage, = opt_in["car_parking"]
    assert garage["distance_m"] > 0
    eligibility_fields = {
        "access_status", "verification_status", "pricing_status", "source_provenance",
    }
    assert eligibility_fields.isdisjoint(garage)


def test_pagination_keeps_total_and_returns_an_empty_page(client):
    first = client.get(f"{API}/places", params={"limit": 1, "offset": 1}).json()
    empty = client.get(f"{API}/places", params={"limit": 1, "offset": 200}).json()
    assert first["status"] == "results" and first["returned_count"] == 1
    assert empty["status"] == "empty" and empty["returned_count"] == 0
    assert first["total_count"] == empty["total_count"] == 7


@pytest.mark.parametrize(("suffix", "params"), [
    ("", {"origin_lat": 0}),
    ("", {"max_distance_m": 0}),
    ("", {"origin_lon": 181, "origin_lat": 0}),
    ("", {"max_price": "nan"}),
    ("", {"limit": 0}),
    ("", {"offset": -1}),
    (f"/{PLACE_ID}/accessibility", {"mode": "bus"}),
    (f"/{PLACE_ID}/accessibility", {"radius_m": 5001}),
    (f"/{PLACE_ID}/accessibility", {"radius_m": -1}),
    (f"/{PLACE_ID}/accessibility", {"include_unverified_parking": "sometimes"}),
])
def test_invalid_query_returns_structured_422(client, suffix, params):
    response = client.get(f"{API}/places{suffix}", params=params)
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "INVALID_QUERY_PARAMETERS"
    assert response.json()["error"]["details"]


@pytest.mark.parametrize("suffix", ["", "/inspections", "/accessibility"])
def test_unknown_place_returns_404(client, suffix):
    response = client.get(f"{API}/places/not-a-place{suffix}")
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "PLACE_NOT_FOUND"


def test_missing_places_returns_503_and_readiness_is_still_reported():
    calls = []

    def unloaded():
        calls.append(True)
        return SnapshotStore()

    with TestClient(create_app(unloaded)) as http:
        assert http.get(f"{API}/places").status_code == 503
        assert http.get(f"{API}/places/{PLACE_ID}/inspections").status_code == 503
        assert http.get(f"{API}/health").json()["status"] == "degraded"
        data = http.get(f"{API}/data-status").json()
        assert data["status"] == "unavailable" and len(data["sources"]) == 8
    assert calls == [True]


def test_missing_inspections_and_transportation_remain_unavailable(monkeypatch):
    monkeypatch.setenv("SEATTLEASIANLIFE_PLACES_CSV", str(FIXTURES / "sample_places_clean.csv"))
    for source in ("FACILITIES", "INSPECTIONS", "MATCHES"):
        monkeypatch.delenv(f"SEATTLEASIANLIFE_{source}_CSV", raising=False)
    with TestClient(create_app()) as http:
        path = f"{API}/places/{PLACE_ID}"
        history = http.get(f"{path}/inspections").json()
        assert history["status"] == "unavailable" and history["inspections"] == []
        assert history["disclaimer"] == INSPECTION_DISCLAIMER
        assert http.get(f"{path}/accessibility").json()["status"] == "unavailable"
        health = http.get(f"{API}/health").json()
        assert health["status"] == "ok" and health["api_version"] == "v1"
        data = http.get(f"{API}/data-status").json()
        assert data["status"] == "partial"
        places = next(source for source in data["sources"] if source["source_key"] == "places")
        assert places["status"] == "loaded" and places["record_count"] == 7
        assert places["retrieved_at"] is None


@pytest.mark.parametrize("missing_csv", [False, True])
def test_facility_snapshot_reports_dataset_status(monkeypatch, tmp_path, missing_csv):
    monkeypatch.delenv("SEATTLEASIANLIFE_PLACES_MANIFEST", raising=False)
    monkeypatch.setenv("SEATTLEASIANLIFE_PLACES_CSV", str(FIXTURES / "sample_places_clean.csv"))
    path = tmp_path / "missing.csv" if missing_csv else FIXTURES / "sample_facilities.csv"
    monkeypatch.setenv("SEATTLEASIANLIFE_FACILITIES_CSV", str(path))
    counts = {
        "metro_gtfs": 1, "sound_transit_gtfs": 1,
        "seattle_offstreet": 2, "seattle_street": 1,
    }
    with TestClient(create_app()) as http:
        data = http.get(f"{API}/data-status").json()
        sources = {source["source_key"]: source for source in data["sources"]}
        access = http.get(f"{API}/places/{PLACE_ID}/accessibility").json()
        if missing_csv:
            assert http.get(f"{API}/health").json()["status"] == "degraded"
            for key in (*counts, "seattle_bike", "osm_parking"):
                assert sources[key]["status"] == "error"
                assert sources[key]["record_count"] is None
            assert access["source_availability"]["transit"]["status"] == "error"
        else:
            for key, count in counts.items():
                assert sources[key]["status"] == "loaded"
                assert sources[key]["record_count"] == count
            assert sources["seattle_bike"]["status"] == "not_loaded"
            assert sources["seattle_bike"]["record_count"] is None
            assert "OpenStreetMap" in (sources["seattle_bike"]["note"] or "")
            assert sources["osm_parking"]["status"] == "not_loaded"
            assert len(access["transit_stops"]) == 2
            assert len(access["bicycle_parking"]) == 1


@pytest.mark.parametrize("include_sdot_bike", [False, True])
def test_osm_bike_racks_do_not_mark_seattle_bike_loaded(monkeypatch, tmp_path, include_sdot_bike):
    monkeypatch.delenv("SEATTLEASIANLIFE_PLACES_MANIFEST", raising=False)
    monkeypatch.setenv("SEATTLEASIANLIFE_PLACES_CSV", str(FIXTURES / "sample_places_clean.csv"))
    rows = [
        {
            "facility_id": "fac_osm_bike_901",
            "facility_type": "bicycle_rack",
            "name": "OSM Bike Rack",
            "latitude": 47.6580,
            "longitude": -122.3130,
            "address": "4125 University Way NE",
            "capacity": 8,
            "source": "OpenStreetMap",
            "source_id": "osm:901",
            "updated_at": "2026-11-20T00:00:00Z",
        }
    ]
    if include_sdot_bike:
        rows.append(
            {
                "facility_id": "fac_sea_bike_902",
                "facility_type": "bicycle_rack",
                "name": "SDOT Bike Rack",
                "latitude": 47.6581,
                "longitude": -122.3131,
                "address": "4127 University Way NE",
                "capacity": 6,
                "source": "City of Seattle / SDOT",
                "source_id": "sea:902",
                "updated_at": "2026-11-20T00:00:00Z",
            }
        )
    import pandas as pd

    from SeattleAsianLife.models import FACILITIES_COLUMNS

    facilities_csv = tmp_path / "facilities_bike.csv"
    pd.DataFrame(rows, columns=FACILITIES_COLUMNS).to_csv(facilities_csv, index=False)
    monkeypatch.setenv("SEATTLEASIANLIFE_FACILITIES_CSV", str(facilities_csv))

    with TestClient(create_app()) as http:
        data = http.get(f"{API}/data-status").json()
        sources = {source["source_key"]: source for source in data["sources"]}
        bike_status = sources["seattle_bike"]
        if include_sdot_bike:
            assert bike_status["status"] == "loaded"
            assert bike_status["record_count"] == 1
        else:
            assert bike_status["status"] == "not_loaded"
            assert bike_status["record_count"] is None
        assert "OpenStreetMap" in (bike_status["note"] or "")
        access = http.get(f"{API}/places/{PLACE_ID}/accessibility").json()
        assert len(access["bicycle_parking"]) == (2 if include_sdot_bike else 1)


def test_bundle_metadata_requires_matching_artifacts(monkeypatch, tmp_path):
    files = {
        "facilities.csv": ("FACILITIES", "sample_facilities.csv"),
        "inspections.csv": ("INSPECTIONS", "sample_inspections_clean.csv"),
        "matches.csv": ("MATCHES", "sample_matches.csv"),
    }
    hashes = {}
    for key, (variable, filename) in files.items():
        path = FIXTURES / filename
        monkeypatch.setenv(f"SEATTLEASIANLIFE_{variable}_CSV", str(path))
        hashes[key] = sha256_file(path)
    report = tmp_path / "report.json"
    monkeypatch.setenv("SEATTLEASIANLIFE_DATA_REPORT", str(report))
    metadata = {
        "sha256": hashes,
        "transportation": {"metro_gtfs": {"retrieved_at": "2026-12-01T23:03:56Z"}},
        "inspections": {"latest_event_date": "2026-08-14"},
    }
    report.write_text(json.dumps(metadata))
    assert load_snapshots().datasets["metro_gtfs"].retrieved_at == "2026-12-01T23:03:56Z"
    hashes["facilities.csv"] = "mismatched"
    report.write_text(json.dumps(metadata))
    dataset = load_snapshots().datasets["metro_gtfs"]
    assert dataset.status == "loaded" and dataset.retrieved_at is None


def test_live_bundle_pins_runtime_artifacts(monkeypatch, tmp_path):
    places = pd.read_csv(FIXTURES / "sample_places_clean.csv")
    publish_places(tmp_path / "places", places, pd.DataFrame(), {"license": "ODbL-1.0"})
    files = {
        "facilities.csv": "sample_facilities.csv",
        "inspections.csv": "sample_inspections_clean.csv",
        "matches.csv": "sample_matches.csv",
    }
    for name, fixture in files.items():
        copyfile(FIXTURES / fixture, tmp_path / name)
    report = {
        "sha256": {
            name: sha256_file(tmp_path / name)
            for name in (*files, "places/places.manifest.json")
        },
        "transportation": {"metro_gtfs": {"attribution": "Metro fixture attribution"}},
        "inspections": {
            "license": "Public Domain", "attribution": "Inspection fixture attribution",
        },
    }
    (tmp_path / "report.json").write_text(json.dumps(report))
    monkeypatch.setenv("SEATTLEASIANLIFE_LIVE_BUNDLE", str(tmp_path))
    monkeypatch.setenv("SEATTLEASIANLIFE_FACILITIES_CSV", str(tmp_path / "nonexistent.csv"))

    with TestClient(create_app()) as client:
        sources = {
            source["source_key"]: source
            for source in client.get(f"{API}/data-status").json()["sources"]
        }
        assert sources["places"]["record_count"] == len(places)
        assert sources["metro_gtfs"]["attribution"] == "Metro fixture attribution"
        assert sources["inspections"]["license"] == "Public Domain"

    original = (tmp_path / "matches.csv").read_bytes()
    (tmp_path / "matches.csv").write_bytes(original + b"\n")
    with pytest.raises(DataLoadError, match="checksum"):
        load_snapshots()

    (tmp_path / "matches.csv").write_bytes(original)
    manifest = tmp_path / "places/places.manifest.json"
    manifest.write_bytes(manifest.read_bytes() + b"\n")
    with pytest.raises(DataLoadError, match="checksum"):
        load_snapshots()


def test_api_exposes_response_schemas(client):
    paths = client.get("/openapi.json").json()["paths"]
    for suffix in ("", "/{place_id}", "/{place_id}/inspections", "/{place_id}/accessibility"):
        schema = paths[f"{API}/places{suffix}"]["get"]["responses"]["200"]
        assert "$ref" in schema["content"]["application/json"]["schema"]
    errors = paths[f"{API}/places"]["get"]["responses"]["422"]
    assert errors["content"]["application/json"]["schema"]["$ref"].endswith("/ErrorEnvelope")


def test_non_finite_inspection_data_returns_a_structured_503(client):
    store = client.app.state.snapshots
    reader = store.inspections

    def invalid_history(place_id):
        history = reader.history(place_id)
        history["inspections"] = [{**history["inspections"][0], "inspection_score": float("inf")}]
        return history

    store.inspections = InspectionReader(history=invalid_history, latest=reader.latest)
    response = client.get(f"{API}/places/{PLACE_ID}/inspections")
    assert response.status_code == 503
    assert response.json()["error"]["code"] == "INVALID_SOURCE_DATA"


def test_invalid_places_snapshot_is_reported_at_startup(monkeypatch, tmp_path):
    path = tmp_path / "bad-places.csv"
    path.write_text("place_id\none\n", encoding="utf-8")
    monkeypatch.setenv("SEATTLEASIANLIFE_PLACES_CSV", str(path))
    with TestClient(create_app()) as http:
        assert http.get(f"{API}/places").status_code == 503
        sources = http.get(f"{API}/data-status").json()["sources"]
        assert next(source for source in sources if source["source_key"] == "places")[
            "status"
        ] == "error"


def test_places_manifest_loading_populates_provenance_and_rejects_tampering(monkeypatch, tmp_path):
    import pandas as pd

    from SeattleAsianLife.data_processing import clean_places
    from SeattleAsianLife.place_snapshots import publish_places

    raw = pd.DataFrame(
        [
            {
                "name": "Manifest Noodle House",
                "category": "restaurant",
                "cuisine": "chinese;noodles",
                "source": "OpenStreetMap",
                "source_id": "osm:node/777",
                "latitude": 47.6578,
                "longitude": -122.3131,
            }
        ]
    )
    clean, review = clean_places(raw)
    manifest = publish_places(
        tmp_path,
        clean,
        review,
        {
            "retrieved_at": "2026-12-03T21:47:21+00:00",
            "license": "ODbL-1.0",
            "attribution": "© OpenStreetMap contributors",
            "source_snapshot": {"snapshot_timestamp": "2026-11-28T00:00:00Z"},
        },
    )
    pointer = tmp_path / "places.manifest.json"
    monkeypatch.delenv("SEATTLEASIANLIFE_PLACES_CSV", raising=False)
    monkeypatch.setenv("SEATTLEASIANLIFE_PLACES_MANIFEST", str(pointer))

    with TestClient(create_app()) as http:
        search = http.get(f"{API}/places", params={"cuisine": "noodles"})
        assert search.status_code == 200
        assert search.json()["total_count"] == 1
        assert search.json()["places"][0]["place_id"] == "sal_osm_node_777"

        data_sources = http.get(f"{API}/data-status").json()["sources"]
        places_src = next(s for s in data_sources if s["source_key"] == "places")
        assert places_src["status"] == "loaded"
        assert places_src["retrieved_at"] == "2026-12-03T21:47:21+00:00"
        assert places_src["last_updated"] == "2026-11-28T00:00:00Z"
        assert places_src["license"] == "ODbL-1.0"
        assert places_src["attribution"] == "© OpenStreetMap contributors"

    # Tamper published clean CSV and verify startup detects checksum mismatch.
    (tmp_path / manifest["file"]).write_text("tampered", encoding="utf-8")
    with TestClient(create_app()) as http:
        assert http.get(f"{API}/places").status_code == 503
        data_sources = http.get(f"{API}/data-status").json()["sources"]
        places_src = next(s for s in data_sources if s["source_key"] == "places")
        assert places_src["status"] == "error"


def test_accessibility_nan_radius_and_cors_headers(client):
    nan_resp = client.get(f"{API}/places/{PLACE_ID}/accessibility", params={"radius_m": "nan"})
    assert nan_resp.status_code == 422
    assert nan_resp.json()["error"]["code"] == "INVALID_QUERY_PARAMETERS"

    cors_resp = client.get(f"{API}/health", headers={"Origin": "http://127.0.0.1:5173"})
    assert cors_resp.status_code == 200
    assert cors_resp.headers.get("access-control-allow-origin") == "http://127.0.0.1:5173"


def test_real_inspections_csv_integration_with_api(monkeypatch):
    monkeypatch.delenv("SEATTLEASIANLIFE_PLACES_MANIFEST", raising=False)
    monkeypatch.setenv("SEATTLEASIANLIFE_PLACES_CSV", str(FIXTURES / "sample_places_clean.csv"))
    monkeypatch.setenv("SEATTLEASIANLIFE_FACILITIES_CSV", str(FIXTURES / "sample_facilities.csv"))
    monkeypatch.setenv(
        "SEATTLEASIANLIFE_INSPECTIONS_CSV", str(FIXTURES / "sample_inspections_clean.csv")
    )
    monkeypatch.setenv("SEATTLEASIANLIFE_MATCHES_CSV", str(FIXTURES / "sample_matches.csv"))

    with TestClient(create_app()) as http:
        sources = {s["source_key"]: s for s in http.get(f"{API}/data-status").json()["sources"]}
        assert sources["inspections"]["status"] == "loaded"
        assert sources["inspections"]["record_count"] == 6

        confirmed = http.get(f"{API}/places/{PLACE_ID}/inspections")
        assert confirmed.status_code == 200
        assert confirmed.json()["status"] == "available"
        assert confirmed.json()["match_status"] == "confirmed"
        assert len(confirmed.json()["inspections"]) >= 1

        uncertain = http.get(f"{API}/places/sal_osm_node_900006/inspections")
        assert uncertain.status_code == 200
        assert uncertain.json()["status"] == "uncertain"
        assert uncertain.json()["match_status"] == "uncertain"

@pytest.mark.parametrize("demo,mode", [(False, "snapshot"), (True, "demo")])
def test_frontend_and_api_share_an_origin(tmp_path, demo, mode):
    index = tmp_path / "index.html"
    index.write_text('<div id="root"></div>', encoding="utf-8")
    assets = tmp_path / "assets"
    assets.mkdir()
    (assets / "guide.js").write_text("export {};", encoding="utf-8")

    with TestClient(create_app(SnapshotStore, frontend_dir=tmp_path, demo=demo)) as http:
        assert f'data-sal-mode="{mode}"' in http.get("/").text
        assert http.get("/assets/guide.js").text == "export {};"
        assert http.get(f"{API}/health").json()["status"] == "degraded"


def test_street_rules_are_independent_from_unverified_lots(client):
    frame = client.app.state.snapshots.facilities
    mask = frame["facility_type"] == "car_parking_lot"
    frame.loc[mask, "facility_type"] = "street_parking"
    frame.loc[mask, "restrictions"] = "Time Limited Parking | RPZ 30"
    path = f"{API}/places/{PLACE_ID}/accessibility"

    def parking(**flags):
        return client.get(path, params=flags).json()["car_parking"]

    assert not parking()
    assert not parking(include_street_parking=False, include_unverified_parking=True)
    curb, = parking(include_street_parking=True)
    assert curb["restrictions"] == "Time Limited Parking | RPZ 30"
    assert parking(include_unverified_parking=True) == [curb]


def test_openrouter_only_sends_question_and_constrains_output(client, monkeypatch):
    import httpx

    from SeattleAsianLife.api import ai_search

    def fake_post(self, url, *, headers, json):
        assert url == "https://openrouter.ai/api/v1/chat/completions"
        assert headers["Authorization"] == "Bearer fixture"
        assert json["model"] == ai_search.DEFAULT_MODEL
        assert json["provider"]["data_collection"] == "deny"
        assert json["messages"][1] == {"role": "user", "content": "UW附近想吃越南菜"}
        return httpx.Response(200, request=httpx.Request("POST", url), json={
            "choices": [{"message": {"content": '{"intent":"vietnamese"}'}}],
        })

    monkeypatch.setattr(httpx.Client, "post", fake_post)
    monkeypatch.setenv("OPENROUTER_API_KEY", "fixture")
    monkeypatch.delenv("SAL_OPENROUTER_MODEL", raising=False)
    query = ai_search.Question(question="UW附近想吃越南菜")
    assert ai_search.suggest(query).model_dump() == {
        "intent": "vietnamese", "field": "cuisine", "near_uw": True,
    }
    for address in ("123 Example Blvd", "123 West Example Avenue", "我住在例子路123号"):
        with pytest.raises(ai_search.HTTPException) as blocked:
            ai_search.suggest(ai_search.Question(question=address))
        assert blocked.value.status_code == 422
    monkeypatch.setenv("SAL_OPENROUTER_MODEL", "paid/model")
    with pytest.raises(ai_search.HTTPException) as err:
        ai_search.suggest(query)
    assert err.value.status_code == 503


def test_suggestion_requires_configuration_and_rejects_extra_data(client, monkeypatch):
    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)
    url = f"{API}/search-suggestion"
    assert client.post(url, json={"question": "sushi"}).status_code == 503
    assert client.post(url, json={"question": "sushi", "lat": 47.6}).status_code == 422


def test_street_pages_do_not_displace_offstreet_records(client):
    store = client.app.state.snapshots
    lots = store.facilities.loc[store.facilities.facility_type == "car_parking_lot"]
    segments = [
        lots.assign(facility_id=f"street-{n}", facility_type="street_parking",
                    latitude=47.6578 + n / 10000, longitude=-122.3131)
        for n in range(3)
    ]
    store.facilities = pd.concat([store.facilities, *segments], ignore_index=True)
    path = f"{API}/places/{PLACE_ID}/accessibility"
    for offset, expected in ((0, ["street-0", "street-1"]), (2, ["street-2"]), (3, [])):
        data = client.get(path, params={
            "include_street_parking": True, "include_unverified_parking": True,
            "street_limit": 2, "street_offset": offset,
        }).json()
        assert data["street_total"] == 3
        ids = [f["facility_id"] for f in data["car_parking"]]
        assert [i for i in ids if i.startswith("street-")] == expected
        assert lots.iloc[0].facility_id in ids
    for invalid in ({"street_limit": 201}, {"street_limit": 0}, {"street_offset": -1}):
        assert client.get(path, params=invalid).status_code == 422


def test_required_facility_filters_verified_parking_and_reports_unavailable_sources(client):
    store = client.app.state.snapshots
    lots = store.facilities.loc[store.facilities.facility_type == "car_parking_lot"]
    verified_lot = lots.iloc[[0]].assign(
        facility_id="verified-public-lot",
        latitude=47.6578,
        longitude=-122.3131,
        access_status="public",
        verification_status="source_verified",
    )
    unverified_lot = lots.iloc[[0]].assign(
        facility_id="unverified-dimsum-lot",
        latitude=47.5975,
        longitude=-122.3258,
        access_status="unknown",
        verification_status="unverified",
    )
    store.facilities = pd.concat(
        [store.facilities, verified_lot, unverified_lot],
        ignore_index=True,
    )

    all_places = client.get(f"{API}/places").json()
    assert all_places["total_count"] > 1

    parked = client.post(
        f"{API}/places/search",
        json={"required_facility": "verified_parking", "facility_radius_m": 50},
    )
    assert parked.status_code == 200
    body = parked.json()
    assert body["status"] == "results"
    assert [place["place_id"] for place in body["places"]] == [PLACE_ID]

    bike_missing = client.get(f"{API}/places", params={"required_facility": "bicycle_parking"})
    assert bike_missing.status_code == 200
    bike_body = bike_missing.json()
    assert bike_body["status"] == "empty"
    assert "unavailable" in (bike_body.get("message") or "").lower()


@pytest.mark.parametrize("status", ["not_loaded", {"status": "error"}])
def test_combined_facilities_report_missing_sources_in_either_order(client, status):
    store = client.app.state.snapshots
    store.source_availability["bicycle_parking"] = status

    def search(primary, secondary, **extra):
        response = client.post(f"{API}/places/search", json={
            "required_facility": primary, "additional_facilities": [secondary],
            "facility_radius_m": 1, **extra,
        })
        assert response.status_code == 200
        body = response.json()
        assert body["status"] == "empty" and body["total_count"] == 0
        return body["message"]

    # No stop is within 1 m, but the bike source is unavailable in either order.
    warning = search("transit", "bicycle_parking")
    assert warning and "unavailable" in warning
    assert search("bicycle_parking", "transit") == warning
    assert search("transit", "bicycle_parking", keyword="no-such-place") is None
    store.source_availability["bicycle_parking"] = "loaded"
    assert search("transit", "bicycle_parking") is None


def test_free_parking_reports_missing_source_even_when_no_transit_matches(client):
    client.app.state.snapshots.source_availability["car_parking"] = "error"
    response = client.get(f"{API}/places", params={
        "required_facility": "transit", "free_parking": "true", "facility_radius_m": 1,
    })
    assert response.status_code == 200
    assert "unavailable" in (response.json()["message"] or "")


def test_required_facility_batch_filtering_handles_large_snapshot_quickly(client):
    import time

    store = client.app.state.snapshots
    base_place = store.places.iloc[[0]].copy()
    store.places = pd.concat(
        [
            base_place.assign(
                place_id=f"bench_place_{i}",
                source_id=f"osm:node/{910000 + i}",
                latitude=47.60 + (i % 50) * 0.002,
                longitude=-122.34 + (i // 50) * 0.002,
            )
            for i in range(750)
        ],
        ignore_index=True,
    )
    lots = store.facilities.loc[store.facilities.facility_type == "car_parking_lot"]
    base_lot = lots.iloc[[0]].copy()
    verified_rows = pd.concat(
        [
            base_lot.assign(
                facility_id=f"v_lot_{i}",
                source_id=f"lot_{i}",
                latitude=47.60 + (i % 50) * 0.002,
                longitude=-122.34 + (i // 50) * 0.002,
                access_status="public",
                verification_status="source_verified",
            )
            for i in range(50)
        ],
        ignore_index=True,
    )
    street_rows = pd.concat(
        [
            base_lot.assign(
                facility_id=f"street_noise_{i}",
                facility_type="street_parking",
                source_id=f"st_{i}",
                latitude=47.55 + (i % 100) * 0.001,
                longitude=-122.35 + (i // 100) * 0.001,
            )
            for i in range(8000)
        ],
        ignore_index=True,
    )
    store.facilities = pd.concat([verified_rows, street_rows], ignore_index=True)

    started = time.perf_counter()
    resp = client.get(f"{API}/places", params={"required_facility": "verified_parking"})
    elapsed_ms = (time.perf_counter() - started) * 1000.0
    assert resp.status_code == 200
    assert resp.json()["total_count"] > 0
    assert elapsed_ms < 500.0


def test_json_rejects_bad_types_and_unknown_filters_but_get_accepts_numbers(client):
    for payload in ({"max_price": True}, {"unknown_filter": True}, {"open_now": "no"}):
        assert client.post(f"{API}/places/search", json=payload).status_code == 422
    assert client.get(f"{API}/places?max_price=20").status_code == 200


def test_free_parking_and_multiple_facilities_intersect_before_pagination(client):
    store = client.app.state.snapshots
    base = store.facilities.iloc[[0]].assign(
        latitude=47.6578, longitude=-122.3131, facility_type="car_parking_lot",
        access_status="public", verification_status="source_verified",
        pricing_status="free", source_provenance="{}",
    )
    query = {"required_facility": "verified_parking", "facility_radius_m": 50}

    def ids(**extra):
        res = client.post(f"{API}/places/search", json={**query, **extra})
        assert res.status_code == 200
        return [place["place_id"] for place in res.json()["places"]]

    store.facilities = base
    assert ids(free_parking=True) == [PLACE_ID]
    assert ids(free_parking=True, additional_facilities=["transit"]) == []
    store.facilities = pd.concat([
        base, base.assign(facility_type="bus_stop", facility_id="test-stop"),
    ], ignore_index=True)
    assert ids(free_parking=True, additional_facilities=["transit"]) == [PLACE_ID]
    store.facilities = base.assign(access_status="customers")
    assert ids() == []
    assert ids(include_restricted_parking=True) == [PLACE_ID]
    for status in ("free_with_validation", "unknown", "paid"):
        store.facilities = base.assign(pricing_status=status)
        assert ids() == [PLACE_ID]
        assert ids(free_parking=True) == []
    store.facilities = base.assign(source_provenance='{"price_conditions":"weekends"}')
    assert ids(free_parking=True) == []
    store.facilities = base.assign(verification_status="unverified")
    assert ids(free_parking=True) == []
