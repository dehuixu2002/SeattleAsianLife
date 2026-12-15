"""Tests for the stdio MCP server exposing curated SeattleAsianLife datasets."""

from __future__ import annotations

import io
import json
import os
from pathlib import Path

from SeattleAsianLife.api.dependencies import InspectionReader, SnapshotStore, load_snapshots
from SeattleAsianLife.mcp_server import SeattleAsianLifeMcpServer
from SeattleAsianLife.models import INSPECTION_DISCLAIMER
from tests.test_ai_search import _make_facilities_df, _make_places_df


def _sample_store() -> SnapshotStore:
    places = _make_places_df()
    places["price"] = places["price"].astype("Float64")
    facilities = _make_facilities_df()
    inspections = InspectionReader(
        history=lambda pid: {
            "place_id": pid,
            "status": "available",
            "match_status": "confirmed",
            "source": "Public Health - Seattle & King County",
            "disclaimer": INSPECTION_DISCLAIMER,
            "latest_inspection": {
                "inspection_result": "Satisfactory",
                "inspection_date": "2026-09-01",
            },
            "inspections": [],
        },
        latest=lambda pid: {
            "place_id": pid,
            "status": "available",
            "match_status": "confirmed",
            "source": "Public Health - Seattle & King County",
            "disclaimer": INSPECTION_DISCLAIMER,
            "latest_inspection": {
                "inspection_result": "Satisfactory",
                "inspection_date": "2026-09-01",
            },
        },
    )
    return SnapshotStore(
        places=places,
        facilities=facilities,
        inspections=inspections,
        datasets={},
        source_availability={},
    )


def test_mcp_stdio_roundtrip_tools_and_resources() -> None:
    server = SeattleAsianLifeMcpServer(_sample_store())
    requests = [
        {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}},
        {"jsonrpc": "2.0", "method": "notifications/initialized"},
        {"jsonrpc": "2.0", "id": 2, "method": "tools/list"},
        {
            "jsonrpc": "2.0",
            "id": 3,
            "method": "tools/call",
            "params": {"name": "get_dataset_coverage_summary", "arguments": {}},
        },
        {
            "jsonrpc": "2.0",
            "id": 4,
            "method": "tools/call",
            "params": {
                "name": "search_seattle_places",
                "arguments": {
                    "cuisine": "点心",
                    "origin_lat": 47.5980,
                    "origin_lon": -122.3230,
                    "limit": 3,
                },
            },
        },
        {
            "jsonrpc": "2.0",
            "id": 5,
            "method": "tools/call",
            "params": {
                "name": "check_place_accessibility",
                "arguments": {"place_id": "p_dim_1", "mode": "driving"},
            },
        },
        {
            "jsonrpc": "2.0",
            "id": 6,
            "method": "tools/call",
            "params": {
                "name": "get_place_food_safety",
                "arguments": {"place_id": "p_dim_1"},
            },
        },
        {"jsonrpc": "2.0", "id": 7, "method": "resources/list"},
        {
            "jsonrpc": "2.0",
            "id": 8,
            "method": "resources/read",
            "params": {"uri": "sal://schema/taxonomy"},
        },
    ]
    stdin = io.StringIO("\n".join(json.dumps(req) for req in requests) + "\n")
    stdout = io.StringIO()

    server.serve_stdio(stdin=stdin, stdout=stdout)
    responses = [json.loads(line) for line in stdout.getvalue().strip().splitlines()]

    # Notification id=None produces no output; ids 1..8 produce 8 responses.
    assert [resp["id"] for resp in responses] == [1, 2, 3, 4, 5, 6, 7, 8]
    assert responses[0]["result"]["serverInfo"]["name"] == "seattle-asian-life"

    tool_names = [tool["name"] for tool in responses[1]["result"]["tools"]]
    assert tool_names == [
        "search_seattle_places",
        "get_place_food_safety",
        "check_place_accessibility",
        "get_dataset_coverage_summary",
    ]

    summary = responses[2]["result"]["structuredContent"]
    assert summary["places_total"] == 7
    assert summary["inspections_loaded"] is True

    search_res = responses[3]["result"]["structuredContent"]
    assert search_res["total_count"] == 4
    assert search_res["returned_count"] == 3

    acc_res = responses[4]["result"]["structuredContent"]
    # Excludes private parking lot by Parking V2 filter; keeps verified public garage
    assert [lot["name"] for lot in acc_res["car_parking"]] == ["Public Union Station Garage"]

    safety_res = responses[5]["result"]["structuredContent"]
    assert safety_res["match_status"] == "confirmed"
    assert safety_res["latest_inspection"]["inspection_result"] == "Satisfactory"

    assert responses[6]["result"]["resources"][0]["uri"] == "sal://schema/taxonomy"
    taxonomy = json.loads(responses[7]["result"]["contents"][0]["text"])
    assert "uw-red-square" in taxonomy["uw_origin_presets"]


def test_mcp_error_handling_and_unknown_tool() -> None:
    server = SeattleAsianLifeMcpServer(_sample_store())
    missing = server.handle_message(
        {
            "jsonrpc": "2.0",
            "id": 10,
            "method": "tools/call",
            "params": {"name": "get_place_food_safety", "arguments": {"place_id": "nonexistent"}},
        }
    )
    assert missing is not None
    assert missing["result"]["isError"] is True

    unknown_method = server.handle_message({"jsonrpc": "2.0", "id": 11, "method": "nope"})
    assert unknown_method is not None
    assert unknown_method["error"]["code"] == -32601


def test_mcp_against_real_local_snapshots_when_present(monkeypatch) -> None:
    manifest = Path("data/processed/places/places.manifest.json")
    live = Path("data/processed/live")
    if (live / "report.json").exists():
        monkeypatch.setenv("SEATTLEASIANLIFE_LIVE_BUNDLE", str(live))
        manifest = live / "places" / "places.manifest.json"
    if not manifest.is_file():
        return
    monkeypatch.setenv("SEATTLEASIANLIFE_PLACES_MANIFEST", str(manifest))
    monkeypatch.setenv(
        "SEATTLEASIANLIFE_FACILITIES_CSV", "data/processed/transportation/facilities_v2.csv"
    )
    monkeypatch.setenv(
        "SEATTLEASIANLIFE_INSPECTIONS_CSV", "data/processed/inspections/inspections_clean.csv"
    )
    monkeypatch.setenv("SEATTLEASIANLIFE_MATCHES_CSV", "data/processed/inspections/matches.csv")
    store = load_snapshots()
    server = SeattleAsianLifeMcpServer(store)

    summary = server.call_tool("get_dataset_coverage_summary", {})
    assert summary["places_total"] == json.loads(manifest.read_text())["accepted_count"] > 0
    assert summary["places_with_price"] == int(store.places.price.notna().sum())
    assert summary["facilities_total"] > 0

    sushi_uw = server.call_tool(
        "search_seattle_places",
        {"cuisine": "sushi", "origin_id": "uw-red-square", "max_distance_m": 1000},
    )
    assert sushi_uw["total_count"] == 2
    first_place_id = sushi_uw["places"][0]["place_id"]

    acc = server.call_tool(
        "check_place_accessibility",
        {"place_id": first_place_id, "mode": "cycling", "radius_m": 500},
    )
    assert "bicycle_parking" in acc

    safety = server.call_tool("get_place_food_safety", {"place_id": first_place_id})
    assert "match_status" in safety
    # Ensure entire payload is cleanly JSON-serializable against real CSV/Parquet dtypes.
    assert json.dumps(acc) and json.dumps(safety)
    assert os.getenv("SEATTLEASIANLIFE_PLACES_MANIFEST") == str(manifest)


def test_mcp_requires_explicit_boolean_parking_flags():
    import pytest

    store = _sample_store()
    server = SeattleAsianLifeMcpServer(store)
    for key in (
        "include_restricted_parking", "include_unverified_parking", "include_street_parking",
    ):
        with pytest.raises(ValueError, match="must be boolean"):
            server.call_tool("check_place_accessibility", {
                "place_id": store.places.iloc[0].place_id, key: "false",
            })
