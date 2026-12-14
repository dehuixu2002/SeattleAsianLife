"""Integration checks for search, encrypted credentials, readiness and privacy."""

import logging
from importlib.resources import files

import pandas as pd
import pytest
from fastapi.testclient import TestClient

from SeattleAsianLife import credentials
from SeattleAsianLife.api.app import create_app
from SeattleAsianLife.api.dependencies import SnapshotStore
from SeattleAsianLife.api.privacy import RequestPolicy, StripQuery
from SeattleAsianLife.models import PLACES_DTYPES


def test_private_post_and_curated_collections():
    places = pd.read_csv(files("SeattleAsianLife").joinpath("demo/places.csv"), dtype=PLACES_DTYPES)
    places.loc[0, "cuisine"] = "chinese;bubble_tea"
    store = SnapshotStore(places=places, collections={places.source_id.iloc[1]: "garden"})
    with TestClient(create_app(lambda: store)) as client:
        assert client.get("/api/v1/ready").status_code == 503
        for collection, index in (("tea", 0), ("garden", 1), ("market", 2)):
            params = {"collection": collection, "origin_lat": 47.6, "origin_lon": -122.3}
            response = client.post("/api/v1/places/search", json=params)
            assert response.status_code == 200
            assert response.headers["cache-control"] == "no-store"
            assert response.json() == client.get("/api/v1/places", params=params).json()
            assert places.place_id.iloc[index] in [r["place_id"] for r in response.json()["places"]]
        assert client.get("/api/v1/places?collection=te").status_code == 422
        assert client.post("/api/v1/places/search", content=b"x"*8193).status_code == 413


def test_ai_budget_does_not_disable_regular_search(monkeypatch):
    monkeypatch.setenv("OPENROUTER_API_KEY", "test-only")
    monkeypatch.setattr(
        "httpx.HTTPTransport.handle_request", lambda *_: pytest.fail("unexpected external call")
    )
    # Exercise ASGI in-process. TestClient uses its own send method.
    with TestClient(create_app(SnapshotStore)) as client:
        for n in range(6):
            route, key = ("ai-search", "query") if n % 2 else ("search-suggestion", "question")
            r = client.post("/api/v1/" + route, json={key: "near 47.65990, -122.31045"})
            assert r.status_code == 422
            assert "47.65990" not in r.text
        assert client.post("/api/v1/ai-search", json={"query": "tea"}).status_code == 429
        assert client.get("/api/v1/health").is_success


def test_process_limit_and_query_redaction(monkeypatch):
    monkeypatch.setattr("SeattleAsianLife.api.privacy.monotonic", lambda: 123456)
    policy = RequestPolicy()
    assert all(policy.admit(str(n)) for n in range(100))
    assert not policy.admit("new client")
    record = logging.makeLogRecord({"args": ("ip", "GET", "/search?origin_lat=47.6", "1.1", 200)})
    assert StripQuery().filter(record)
    assert record.args[2] == "/search"


def test_private_file_and_tampering(tmp_path, monkeypatch):
    fernet = pytest.importorskip("cryptography.fernet")
    cipher = fernet.Fernet(fernet.Fernet.generate_key())
    monkeypatch.setattr(credentials, "_cipher", lambda create: cipher)
    path = tmp_path / ".env"
    token = "sk-or-v1-" + "x" * 56
    credentials.save_key(token, path)
    assert token not in path.read_text()
    assert credentials.load_key(path) == token
    path.chmod(0o644)
    with pytest.raises(ValueError):
        credentials.load_key(path)
    path.chmod(0o600)
    path.write_text(path.read_text()[:-12])
    with pytest.raises(fernet.InvalidToken):
        credentials.load_key(path)
    path.write_text("OTHER=preserve")
    with pytest.raises(ValueError):
        credentials.save_key(token, path)
