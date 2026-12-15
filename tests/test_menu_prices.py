"""Keep menu evidence scoped to a branch, a dated item and a specific budget."""

import json
from datetime import date
from pathlib import Path

import pandas as pd
import pytest

from SeattleAsianLife.menu_prices import apply_menu_prices
from SeattleAsianLife.models import PLACES_COLUMNS, DataLoadError
from SeattleAsianLife.search import search_places

DAY = date(2026, 12, 14)
SAMPLE = {
    "expected_name": "Deli", "expected_address": "1 Main St", "item": "Sandwich",
    "price_usd": 8.50, "verified_at": DAY.isoformat(), "reference_url": "https://example.org/menu",
}


def _places():
    return pd.DataFrame([
        {"place_id": key, "name": "Deli", "address": "1 Main St", "category": "restaurant",
         "source": "synthetic", "source_id": key}
        for key in ("a", "b")
    ], columns=PLACES_COLUMNS)


def test_exact_budget_and_menu_evidence():
    original = _places()
    frame = apply_menu_prices(original, {"a": SAMPLE}, today=DAY)
    assert original.price.isna().all()
    assert search_places(frame, max_price=8.49)["total_count"] == 0
    result = search_places(frame, max_price=8.50)
    assert result["total_count"] == 1
    assert result["places"][0]["menu_sample"] == {
        "item": "Sandwich", "verified_at": DAY.isoformat(),
        "reference_url": SAMPLE["reference_url"],
    }
    assert search_places(frame)["total_count"] == 2


@pytest.mark.parametrize("change", [
    {"expected_name": "New shop"}, {"expected_address": "1 Main St Unit 2"},
    {"verified_at": "2026-09-14"}, {"verified_at": "2026-12-15"},
])
def test_stale_or_other_branch(change):
    frame = apply_menu_prices(_places(), {"a": {**SAMPLE, **change}}, today=DAY)
    assert frame.price.isna().all()


def test_source_prices_and_ambiguous_ids_are_protected():
    frame = _places()
    frame.loc[0, "price"] = 15
    duplicated = pd.concat([frame, frame.iloc[[1]]])
    result = apply_menu_prices(duplicated, {"a": SAMPLE, "b": SAMPLE}, today=DAY)
    assert result.price.dropna().tolist() == [15]
    assert "menu_sample" not in result


@pytest.mark.parametrize("change", [
    {"price_usd": True}, {"price_usd": float("inf")}, {"price_usd": 0}, {"price_usd": 1.234},
    {"item": ""}, {"verified_at": "2026-02-30"}, {"reference_url": "javascript:alert(1)"},
])
def test_invalid_menu_evidence(change):
    with pytest.raises(DataLoadError):
        apply_menu_prices(_places(), {"a": {**SAMPLE, **change}}, today=DAY)


def test_menu_file_is_valid_even_for_absent_places():
    data = json.loads(Path("examples/curation/seattle_menu_prices.json").read_text())
    assert data and apply_menu_prices(_places(), data, today=DAY).price.isna().all()


def test_menu_evidence_reaches_http_search_and_detail():
    pytest.importorskip("fastapi")
    from fastapi.testclient import TestClient

    from SeattleAsianLife.api.app import create_app
    from SeattleAsianLife.api.dependencies import SnapshotStore

    places = apply_menu_prices(_places(), {"a": SAMPLE}, today=DAY)
    with TestClient(create_app(lambda: SnapshotStore(places=places))) as client:
        search = client.post("/api/v1/places/search", json={"max_price": 8.5}).json()
        assert search["total_count"] == 1
        detail = client.get("/api/v1/places/a").json()["place"]
        assert detail["price"] == 8.5
        assert detail["menu_sample"] == search["places"][0]["menu_sample"]
        assert detail["menu_sample"]["item"] == "Sandwich"
