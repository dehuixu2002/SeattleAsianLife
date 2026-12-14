"""Offline and HTTP contract tests for bilingual AI search agent."""

from __future__ import annotations

import json
import logging

import httpx
import pandas as pd
import pytest

fastapi = pytest.importorskip("fastapi", reason="install .[api,dev] for AI search API tests")
from fastapi.testclient import TestClient  # noqa: E402

from SeattleAsianLife.ai_search import (  # noqa: E402
    ModelCompletion,
    OpenAICompatibleConfig,
    OpenAICompatibleModelClient,
    canonicalize_cuisine,
    run_ai_search,
)
from SeattleAsianLife.api.app import create_app  # noqa: E402
from SeattleAsianLife.api.dependencies import SnapshotStore  # noqa: E402
from SeattleAsianLife.api.schemas import (  # noqa: E402
    AiExecutionOrigin,
    AiFilterDraftInput,
    AiOriginContext,
    AiSearchRequest,
)
from SeattleAsianLife.models import (  # noqa: E402
    FACILITIES_DTYPES,
    PARKING_V2_COLUMNS,
    PLACES_COLUMNS,
    PLACES_DTYPES,
)


class StubModelClient:
    def __init__(self, output: str | dict, model: str = "stub-model"):
        self._output = output if isinstance(output, str) else json.dumps(output, ensure_ascii=False)
        self._model = model
        self.calls: list[list[dict[str, str]]] = []

    @property
    def model_name(self) -> str:
        return self._model

    def complete(self, messages: list[dict[str, str]], timeout_s: float) -> ModelCompletion:
        self.calls.append(messages)
        return ModelCompletion(content=self._output, model=self._model)


def _make_places_df() -> pd.DataFrame:
    rows = [
        # Near UW Red Square (47.6559, -122.3095)
        {
            "place_id": "p_sushi_uw_cheap",
            "name": "UW Sushi Spot",
            "category": "restaurant",
            "cuisine": "sushi",
            "address": "4200 University Way NE",
            "city": "Seattle",
            "zip_code": "98105",
            "latitude": 47.6580,
            "longitude": -122.3120,
            "price": 18.0,
            "website": None,
            "opening_hours": None,
            "source": "osm",
            "source_id": "s1",
            "updated_at": None,
        },
        {
            "place_id": "p_sushi_uw_pricey",
            "name": "UW Omakase",
            "category": "restaurant",
            "cuisine": "sushi",
            "address": "4300 University Way NE",
            "city": "Seattle",
            "zip_code": "98105",
            "latitude": 47.6590,
            "longitude": -122.3130,
            "price": 65.0,
            "website": None,
            "opening_hours": None,
            "source": "osm",
            "source_id": "s2",
            "updated_at": None,
        },
        {
            "place_id": "p_sushi_far",
            "name": "Downtown Sushi",
            "category": "restaurant",
            "cuisine": "sushi",
            "address": "1400 2nd Ave",
            "city": "Seattle",
            "zip_code": "98101",
            "latitude": 47.6085,
            "longitude": -122.3390,
            "price": 22.0,
            "website": None,
            "opening_hours": None,
            "source": "osm",
            "source_id": "s3",
            "updated_at": None,
        },
        # 4 dim sum places near International District (47.5980, -122.3230) to verify max-3 cap
        {
            "place_id": "p_dim_1",
            "name": "Harbor Dim Sum 1",
            "category": "restaurant",
            "cuisine": "dim_sum",
            "address": "600 S King St",
            "city": "Seattle",
            "zip_code": "98104",
            "latitude": 47.5981,
            "longitude": -122.3231,
            "price": 20.0,
            "website": None,
            "opening_hours": None,
            "source": "osm",
            "source_id": "d1",
            "updated_at": None,
        },
        {
            "place_id": "p_dim_2",
            "name": "Jade Dim Sum 2",
            "category": "restaurant",
            "cuisine": "dim_sum",
            "address": "610 S King St",
            "city": "Seattle",
            "zip_code": "98104",
            "latitude": 47.5985,
            "longitude": -122.3235,
            "price": 22.0,
            "website": None,
            "opening_hours": None,
            "source": "osm",
            "source_id": "d2",
            "updated_at": None,
        },
        {
            "place_id": "p_dim_3",
            "name": "Moon Dim Sum 3",
            "category": "restaurant",
            "cuisine": "dim_sum",
            "address": "620 S King St",
            "city": "Seattle",
            "zip_code": "98104",
            "latitude": 47.6050,
            "longitude": -122.3230,
            "price": 24.0,
            "website": None,
            "opening_hours": None,
            "source": "osm",
            "source_id": "d3",
            "updated_at": None,
        },
        {
            "place_id": "p_dim_4",
            "name": "Cloud Dim Sum 4",
            "category": "restaurant",
            "cuisine": "dim_sum",
            "address": "630 S King St",
            "city": "Seattle",
            "zip_code": "98104",
            "latitude": 47.6090,
            "longitude": -122.3230,
            "price": 19.0,
            "website": None,
            "opening_hours": None,
            "source": "osm",
            "source_id": "d4",
            "updated_at": None,
        },
    ]
    df = pd.DataFrame(rows, columns=list(PLACES_COLUMNS))
    for col, dtype in PLACES_DTYPES.items():
        df[col] = df[col].astype(dtype)
    return df


def _make_facilities_df() -> pd.DataFrame:
    rows = [
        {
            "facility_id": "f_bike_dim1",
            "facility_type": "bicycle_rack",
            "name": "King St Bike Rack",
            "latitude": 47.59815,
            "longitude": -122.32315,
            "source": "sdot_bike",
            "source_id": "b1",
            "address": None,
            "capacity": 6,
            "parking_rate": None,
            "operating_hours": None,
            "restrictions": None,
            "route_ids": None,
            "updated_at": None,
            "access_status": None,
            "verification_status": None,
            "pricing_status": None,
            "source_provenance": None,
            "conflict_details": None,
        },
        {
            "facility_id": "f_park_private",
            "facility_type": "car_parking_lot",
            "name": "Private Tenants Lot",
            "latitude": 47.59812,
            "longitude": -122.32312,
            "source": "osm",
            "source_id": "pk1",
            "address": None,
            "capacity": 20,
            "parking_rate": None,
            "operating_hours": None,
            "restrictions": None,
            "route_ids": None,
            "updated_at": None,
            "access_status": "private",
            "verification_status": "source_verified",
            "pricing_status": "unknown",
            "source_provenance": None,
            "conflict_details": None,
        },
        {
            "facility_id": "f_park_public",
            "facility_type": "parking_garage",
            "name": "Public Union Station Garage",
            "latitude": 47.59820,
            "longitude": -122.32320,
            "source": "sdot_offstreet",
            "source_id": "pk2",
            "address": None,
            "capacity": 120,
            "parking_rate": "$3/hr",
            "operating_hours": None,
            "restrictions": None,
            "route_ids": None,
            "updated_at": None,
            "access_status": "public",
            "verification_status": "source_verified",
            "pricing_status": "paid",
            "source_provenance": None,
            "conflict_details": None,
        },
    ]
    df = pd.DataFrame(rows, columns=list(PARKING_V2_COLUMNS))
    for col, dtype in FACILITIES_DTYPES.items():
        if col in df.columns:
            df[col] = df[col].astype(dtype)
    for col in (
        "access_status",
        "verification_status",
        "pricing_status",
        "source_provenance",
        "conflict_details",
    ):
        df[col] = df[col].astype("string")
    return df


def _make_store(*, source_availability: dict | None = None) -> SnapshotStore:
    return SnapshotStore(
        places=_make_places_df(),
        facilities=_make_facilities_df(),
        inspections=None,
        datasets={},
        source_availability=source_availability or {},
    )


def test_main_flow_1_uw_sushi_budget_no_facility_preference(caplog) -> None:
    caplog.set_level(logging.INFO)
    store = _make_store()
    stub = StubModelClient(
        {
            "cuisine": "sushi",
            "max_price": 25,
            "max_distance_m": 1000,
            "origin_id": "UW",
            "facility_preference": None,
        }
    )
    req = AiSearchRequest(query="UW 附近 1 公里、$25 以内吃寿司")
    resp = run_ai_search(store, req, model_client=stub)

    assert resp.status == "ok"
    assert resp.parsed_filters.cuisine == "sushi"
    assert resp.parsed_filters.max_price == 25.0
    assert resp.parsed_filters.max_distance_m == 1000.0
    assert resp.parsed_filters.origin_id == "uw-red-square"
    assert resp.parsed_filters.facility_preference is None
    assert resp.search_result is not None
    assert [p.place_id for p in resp.search_result.places] == ["p_sushi_uw_cheap"]
    # Accessibility tool must NOT be called when no facility preference is given.
    assert resp.trace.tools_called == ["search_places"]
    assert resp.facility_evidence == []
    assert any("search_places" in rec.message for rec in caplog.records)


def test_main_flow_2_near_me_dim_sum_bike_parallel_top3_and_no_raw_coords_sent_to_llm() -> None:
    store = _make_store()
    stub = StubModelClient(
        {
            "cuisine": "点心",
            "origin_id": "我附近",
            "facility_preference": "自行车架",
        }
    )
    secret_lat = 47.598012
    secret_lon = -122.323045
    req = AiSearchRequest(
        query="我附近找点心，优先有自行车架",
        origin_context=AiOriginContext(
            active_origin_id="device_location",
            active_origin_label="My location (47.5980, -122.3230)",
            has_device_location=True,
        ),
        execution_origin=AiExecutionOrigin(
            device_lat=secret_lat,
            device_lon=secret_lon,
        ),
    )
    resp = run_ai_search(store, req, model_client=stub)

    # Raw coordinates must NEVER appear in the messages sent to the LLM.
    serialized_prompt = json.dumps(stub.calls[0], ensure_ascii=False)
    assert "47.5980" not in serialized_prompt
    assert "-122.3230" not in serialized_prompt
    assert "47.598012" not in serialized_prompt
    assert "-122.323045" not in serialized_prompt
    assert "device_location" in serialized_prompt

    assert resp.status == "ok"
    assert resp.parsed_filters.cuisine == "dim_sum"
    assert resp.parsed_filters.facility_preference == "cycling"
    assert resp.parsed_filters.origin_id == "device_location"
    # 4 dim sum places matched, but only top 3 accessibility checks ran.
    assert resp.search_result is not None
    assert resp.search_result.total_count == 4
    assert len(resp.facility_evidence) == 3
    assert resp.trace.tools_called[0] == "search_places"
    assert len(resp.trace.tools_called) == 4
    assert resp.facility_evidence[0].place_id == "p_dim_1"
    assert resp.facility_evidence[0].evidence_status == "confirmed"
    assert resp.facility_evidence[0].matched_count == 1
    assert resp.facility_evidence[2].place_id == "p_dim_3"
    assert resp.facility_evidence[2].evidence_status == "unknown"


def test_main_flow_2_needs_location_when_device_coords_missing() -> None:
    store = _make_store()
    stub = StubModelClient(
        {
            "cuisine": "dim_sum",
            "origin_id": "device_location",
            "facility_preference": "cycling",
        }
    )
    req = AiSearchRequest(
        query="我附近找点心，优先有自行车架",
        origin_context=AiOriginContext(has_device_location=False),
    )
    resp = run_ai_search(store, req, model_client=stub)

    assert resp.status == "needs_location"
    assert resp.missing_location_options == ["locate_me", "pick_on_map"]
    assert resp.parsed_filters.cuisine == "dim_sum"
    assert resp.parsed_filters.facility_preference == "cycling"
    assert resp.search_result is None
    assert resp.trace.tools_called == []


def test_main_flow_3_zero_results_offers_at_most_two_relaxations_with_exact_counts() -> None:
    store = _make_store()
    stub = StubModelClient(
        {
            "cuisine": "sushi",
            "max_price": 25,
            "max_distance_m": 100,
            "origin_id": "uw-red-square",
        }
    )
    req = AiSearchRequest(query="UW 附近 100 米 $25 以内寿司")
    resp = run_ai_search(store, req, model_client=stub)

    assert resp.status == "empty"
    assert resp.search_result is not None
    assert resp.search_result.total_count == 0
    # Must NOT auto-apply relaxation to parsed_filters.
    assert resp.parsed_filters.max_distance_m == 100.0
    assert 1 <= len(resp.relaxations) <= 2
    radius_opt = next(opt for opt in resp.relaxations if opt.changed_field == "max_distance_m")
    assert radius_opt.extra_count == 1
    assert radius_opt.filters.max_distance_m == 1100.0


def test_follow_up_preserves_prior_filters() -> None:
    store = _make_store()
    stub = StubModelClient(
        {
            "max_price": 30,
            "is_follow_up": True,
        }
    )
    prev = AiFilterDraftInput(
        cuisine="sushi",
        max_price=25.0,
        origin_id="uw-red-square",
        max_distance_m=1000.0,
        facility_preference="transit",
        accessibility_radius_m=500.0,
    )
    req = AiSearchRequest(query="预算改成 $30", previous_filters=prev)
    resp = run_ai_search(store, req, model_client=stub)

    assert resp.parsed_filters.max_price == 30.0
    assert resp.parsed_filters.cuisine == "sushi"
    assert resp.parsed_filters.origin_id == "uw-red-square"
    assert resp.parsed_filters.max_distance_m == 1000.0
    assert resp.parsed_filters.facility_preference == "transit"


def test_bilingual_cuisine_out_of_range_clamping_and_unverifiable_warnings() -> None:
    assert canonicalize_cuisine("点心") == "dim_sum"
    assert canonicalize_cuisine("dim sum") == "dim_sum"
    assert canonicalize_cuisine("珍珠奶茶") == "bubble_tea"
    assert canonicalize_cuisine("韩式烤肉") == "korean_bbq"

    store = _make_store()
    stub = StubModelClient(
        {
            "cuisine": "寿司",
            "max_price": -10,
            "origin_id": "uw-red-square",
            "max_distance_m": 80_000,
            "accessibility_radius_m": 9_000,
            "unverifiable_requests": ["走路 10 分钟", "保证有免费空车位"],
        }
    )
    req = AiSearchRequest(query="UW 80公里以内 -10元寿司，走路 10 分钟，保证有免费空车位")
    resp = run_ai_search(store, req, model_client=stub)

    assert resp.parsed_filters.cuisine == "sushi"
    assert resp.parsed_filters.max_price is None
    assert resp.parsed_filters.max_distance_m == 50_000.0
    assert resp.parsed_filters.accessibility_radius_m == 5_000.0
    assert len(resp.warnings) == 3
    assert len(resp.unverifiable_notices) == 2


def test_parking_v2_rules_and_facility_source_error_handling() -> None:
    # 1. Private parking excluded by Parking V2 filter; only public verified garage remains.
    store = _make_store()
    stub_car = StubModelClient(
        {
            "cuisine": "dim_sum",
            "origin_id": "device_location",
            "facility_preference": "driving",
        }
    )
    req_car = AiSearchRequest(
        query="Find dim sum near me with car parking",
        origin_context=AiOriginContext(
            has_device_location=True, active_origin_id="device_location"
        ),
        execution_origin=AiExecutionOrigin(device_lat=47.5980, device_lon=-122.3230),
    )
    resp_car = run_ai_search(store, req_car, model_client=stub_car)
    ev0 = resp_car.facility_evidence[0]
    assert ev0.evidence_status == "confirmed"
    assert ev0.facility_names == ["Public Union Station Garage"]

    # 2. Facility source not_loaded / error reports source_error instead of unknown/confirmed.
    broken_store = _make_store(
        source_availability={
            "bicycle_parking": {"status": "not_loaded", "message": "Bike feed offline"}
        }
    )
    broken_store.facilities = broken_store.facilities.loc[
        broken_store.facilities["facility_type"] != "bicycle_rack"
    ]
    stub_bike = StubModelClient(
        {
            "cuisine": "dim_sum",
            "origin_id": "device_location",
            "facility_preference": "cycling",
        }
    )
    req_bike = AiSearchRequest(
        query="Dim sum near me with bike racks",
        origin_context=AiOriginContext(
            has_device_location=True, active_origin_id="device_location"
        ),
        execution_origin=AiExecutionOrigin(device_lat=47.5980, device_lon=-122.3230),
    )
    resp_bike = run_ai_search(broken_store, req_bike, model_client=stub_bike)
    assert resp_bike.facility_evidence[0].evidence_status == "source_error"
    assert resp_bike.facility_evidence[0].category_status == "not_loaded"


def test_model_unconfigured_timeout_invalid_output_and_tool_limit(monkeypatch) -> None:
    store = _make_store()
    for var in ("SAL_AI_API_KEY", "OPENAI_API_KEY", "GEMINI_API_KEY"):
        monkeypatch.delenv(var, raising=False)

    # 1. Unconfigured model credentials
    resp_unconf = run_ai_search(store, AiSearchRequest(query="sushi near UW"), model_client=None)
    assert resp_unconf.status == "model_error"
    assert resp_unconf.trace.error_type == "model_unconfigured"

    # 2. HTTP timeout inside OpenAICompatibleModelClient
    def timeout_handler(_request: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("timed out")

    timeout_client = OpenAICompatibleModelClient(
        OpenAICompatibleConfig(
            api_key="sk-test",
            base_url="https://example.invalid/v1",
            model="test-gpt",
            timeout_s=1.0,
        ),
        transport=httpx.MockTransport(timeout_handler),
    )
    resp_timeout = run_ai_search(
        store, AiSearchRequest(query="sushi near UW"), model_client=timeout_client
    )
    assert resp_timeout.status == "model_error"
    assert resp_timeout.trace.error_type == "model_timeout"

    # 3. Output schema validation error
    bad_stub = StubModelClient({"unexpected_field": 123, "max_price": "not-a-number"})
    resp_bad = run_ai_search(store, AiSearchRequest(query="sushi near UW"), model_client=bad_stub)
    assert resp_bad.status == "validation_error"
    assert resp_bad.trace.error_type == "output_validation_error"

    # 4. Tool call budget enforcement
    bike_stub = StubModelClient(
        {"cuisine": "dim_sum", "origin_id": "device_location", "facility_preference": "cycling"}
    )
    req_budget = AiSearchRequest(
        query="Dim sum near me with bike racks",
        origin_context=AiOriginContext(
            has_device_location=True, active_origin_id="device_location"
        ),
        execution_origin=AiExecutionOrigin(device_lat=47.5980, device_lon=-122.3230),
    )
    resp_budget = run_ai_search(store, req_budget, model_client=bike_stub, max_tool_calls=2)
    assert resp_budget.trace.error_type == "tool_limit_exceeded"
    assert any("tool-call limit" in w for w in resp_budget.warnings)


def test_http_ai_search_endpoint_and_cors() -> None:
    store = _make_store()
    stub = StubModelClient(
        {"cuisine": "sushi", "max_price": 25, "max_distance_m": 1000, "origin_id": "uw-red-square"}
    )
    app = create_app(lambda: store, ai_model_client=stub)
    with TestClient(app) as http:
        cors = http.options(
            "/api/v1/ai-search",
            headers={
                "Origin": "http://127.0.0.1:5173",
                "Access-Control-Request-Method": "POST",
                "Access-Control-Request-Headers": "Content-Type",
            },
        )
        assert cors.status_code == 200
        assert "POST" in cors.headers.get("access-control-allow-methods", "")

        resp = http.post(
            "/api/v1/ai-search",
            json={"query": "UW 附近 1 公里、$25 以内吃寿司"},
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["status"] == "ok"
        assert data["parsed_filters"]["cuisine"] == "sushi"
        assert data["search_result"]["returned_count"] == 1


def test_real_snapshot_missing_price_warns_and_offers_clear_price_relaxation() -> None:
    store = _make_store()
    # Match real OSM snapshot reality: price column is all NaN
    store.places["price"] = pd.NA
    store.places["price"] = store.places["price"].astype("Float64")
    stub = StubModelClient(
        {
            "cuisine": "sushi",
            "max_price": 25,
            "max_distance_m": 1000,
            "origin_id": "uw-red-square",
        }
    )
    req = AiSearchRequest(query="UW 附近 1 公里、$25 以内吃寿司")
    resp = run_ai_search(store, req, model_client=stub)

    assert resp.status == "empty"
    assert any("0/7" in w for w in resp.warnings)
    clear_price = [opt for opt in resp.relaxations if opt.id == "clear-price"]
    assert len(clear_price) == 1
    assert clear_price[0].filters.max_price is None
    assert clear_price[0].extra_count == 2


def test_inspection_preference_fetches_latest_history_for_top_candidates() -> None:
    from SeattleAsianLife.api.dependencies import InspectionReader
    from SeattleAsianLife.models import INSPECTION_DISCLAIMER

    store = _make_store()
    store.inspections = InspectionReader(
        history=lambda pid: {
            "place_id": pid,
            "status": "available",
            "match_status": "confirmed" if pid == "p_sushi_uw_cheap" else "uncertain",
            "source": "Public Health - Seattle & King County",
            "disclaimer": INSPECTION_DISCLAIMER,
            "latest_inspection": {
                "inspection_result": "Satisfactory",
                "inspection_date": "2026-09-01",
                "inspection_score": 0.0,
            },
            "inspections": [],
        },
        latest=lambda pid: {
            "place_id": pid,
            "status": "available",
            "match_status": "confirmed" if pid == "p_sushi_uw_cheap" else "uncertain",
            "source": "Public Health - Seattle & King County",
            "disclaimer": INSPECTION_DISCLAIMER,
            "latest_inspection": {
                "inspection_result": "Satisfactory",
                "inspection_date": "2026-09-01",
                "inspection_score": 0.0,
            },
        },
    )
    stub = StubModelClient(
        {
            "cuisine": "sushi",
            "origin_id": "uw-red-square",
            "max_distance_m": 1000,
            "inspection_preference": "食检合格",
        }
    )
    req = AiSearchRequest(query="UW 附近 1 公里食检合格的寿司")
    resp = run_ai_search(store, req, model_client=stub)

    assert resp.status == "ok"
    assert resp.parsed_filters.inspection_preference == "satisfactory"
    assert len(resp.inspection_evidence) == 2
    assert resp.inspection_evidence[0].match_status == "confirmed"
    assert resp.inspection_evidence[0].latest_result == "Satisfactory"
    assert INSPECTION_DISCLAIMER in resp.explanation


def test_two_origin_meeting_candidates_rank_balanced_distances() -> None:
    store = _make_store()
    stub = StubModelClient(
        {
            "cuisine": "sushi",
            "origin_id": "u district station",
            "secondary_origin_id": "chinatown",
        }
    )
    req = AiSearchRequest(
        query="我在 U District Station，朋友在 Chinatown，找两人都方便的寿司",
    )
    resp = run_ai_search(store, req, model_client=stub)

    assert resp.status == "ok"
    assert resp.parsed_filters.origin_id == "uw-u-district-station"
    assert resp.parsed_filters.secondary_origin_id == "chinatown-id"
    assert resp.secondary_origin_label == "Chinatown / International District"
    assert len(resp.meeting_candidates) == 3
    # Downtown Sushi sits between U-District and Chinatown-ID, minimizing max distance
    assert resp.meeting_candidates[0].place_id == "p_sushi_far"
    assert resp.meeting_candidates[0].distance_a_m > 0
    assert resp.meeting_candidates[0].distance_b_m > 0


def test_meeting_ranks_before_paginating_and_requires_both_locations():
    store = _make_store()
    nearby = store.places[store.places.place_id.eq("p_sushi_uw_cheap")]
    extra = pd.concat([nearby] * 55, ignore_index=True)
    extra["place_id"] = [f"nearby-{i}" for i in range(len(extra))]
    store.places = pd.concat([store.places, extra], ignore_index=True)
    request = AiSearchRequest(query="Sushi between UD and Chinatown")
    intent = {"cuisine": "sushi", "origin_id": "ud", "secondary_origin_id": "chinatown"}
    response = run_ai_search(store, request, model_client=StubModelClient(intent))
    assert response.search_result.total_count == 58
    assert response.search_result.returned_count == 50
    assert response.meeting_candidates[0].place_id == "p_sushi_far"
    intent["secondary_origin_id"] = "map_point"
    missing = run_ai_search(store, request, model_client=StubModelClient(intent))
    assert missing.status == "needs_location"
