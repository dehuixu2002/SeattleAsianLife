"""Edge-case coverage tests for AI search env config, HTTP client, and prompt sanitization."""

from __future__ import annotations

import json

import httpx
import pytest

from SeattleAsianLife.ai_search import (
    OpenAICompatibleConfig,
    OpenAICompatibleModelClient,
    canonicalize_category,
    canonicalize_facility_preference,
    canonicalize_inspection_preference,
    canonicalize_origin,
    load_model_config_from_env,
    run_ai_search,
)
from SeattleAsianLife.api.schemas import (
    AiExecutionOrigin,
    AiFilterDraftInput,
    AiOriginContext,
    AiSearchRequest,
)
from tests.test_ai_search import StubModelClient, _make_store


def test_load_model_config_validates_explicit_env_variables(monkeypatch) -> None:
    monkeypatch.setenv("SAL_AI_API_KEY", "sk-sal-test")
    monkeypatch.setenv("SAL_AI_BASE_URL", "https://openrouter.ai/api/v1/")
    monkeypatch.setenv("SAL_AI_MODEL", "openai/gpt-4o-mini")
    monkeypatch.setenv("SAL_AI_TIMEOUT_S", "invalid")

    cfg = load_model_config_from_env()
    assert cfg is not None
    assert cfg.base_url == "https://openrouter.ai/api/v1"
    assert cfg.timeout_s == 15.0

    # Disallowed/untrusted URL must reject silently.
    monkeypatch.setenv("SAL_AI_BASE_URL", "https://untrusted.example.com/v1")
    assert load_model_config_from_env() is None

    # Empty model name rejected.
    monkeypatch.setenv("SAL_AI_BASE_URL", "https://api.openai.com/v1")
    monkeypatch.setenv("SAL_AI_MODEL", "   ")
    assert load_model_config_from_env() is None


@pytest.mark.parametrize(
    ("status_code", "body", "expected_error_type"),
    [
        (401, {"error": "unauthorized"}, "model_http_error"),
        (200, {"choices": []}, "output_validation_error"),
        (200, {"choices": [{"message": {"content": "   "}}]}, "output_validation_error"),
    ],
)
def test_openai_compatible_client_error_branches(
    status_code: int, body: dict, expected_error_type: str
) -> None:
    store = _make_store()
    client = OpenAICompatibleModelClient(
        OpenAICompatibleConfig(
            api_key="sk-test",
            base_url="https://api.openai.com/v1",
            model="gpt-4o-mini",
            timeout_s=5.0,
        ),
        transport=httpx.MockTransport(
            lambda _req: httpx.Response(status_code, json=body)
        ),
    )
    resp = run_ai_search(store, AiSearchRequest(query="sushi"), model_client=client)
    assert resp.status == "model_error"
    assert resp.trace.error_type == expected_error_type


def test_canonicalizers_markdown_fence_clear_fields_and_secondary_device_origin() -> None:
    assert canonicalize_category("  ") == (None, None)
    assert canonicalize_category("bakery") == ("cafe", None)
    cat_none, cat_warn = canonicalize_category("bowling")
    assert cat_none is None and cat_warn is not None

    assert canonicalize_origin("   ") == (None, None)
    assert canonicalize_origin("unknown place")[0] is None
    assert canonicalize_facility_preference("walking_invalid")[0] is None
    assert canonicalize_inspection_preference("食检") == ("verified", None)
    assert canonicalize_inspection_preference("unknown_val")[0] is None

    store = _make_store()
    fenced = (
        '```json\n{"cuisine": "sushi", "origin_id": "device_location", '
        '"secondary_origin_id": "map_point", "is_follow_up": true, '
        '"clear_fields": ["max_price"]}\n```'
    )
    stub = StubModelClient(fenced)
    req = AiSearchRequest(
        query="不限预算，从我这里出发和朋友地图点碰面吃寿司",
        previous_filters=AiFilterDraftInput(
            cuisine="sushi", max_price=20.0, origin_id="uw-red-square"
        ),
        origin_context=AiOriginContext(
            active_origin_id="device_location",
            has_device_location=True,
            has_map_origin=True,
        ),
        execution_origin=AiExecutionOrigin(
            device_lat=47.6580,
            device_lon=-122.3120,
            secondary_lat=47.6085,
            secondary_lon=-122.3390,
        ),
    )
    resp = run_ai_search(store, req, model_client=stub)
    assert resp.status == "ok"
    assert resp.parsed_filters.max_price is None
    assert resp.secondary_origin_label is not None
    assert "Friend point" in resp.secondary_origin_label
    assert len(resp.meeting_candidates) == 3

    # Verify prompt never leaked active_origin_label or raw coordinates
    prompt_str = json.dumps(stub.calls[0])
    assert "47.658" not in prompt_str
    assert "active_origin_label" not in prompt_str
