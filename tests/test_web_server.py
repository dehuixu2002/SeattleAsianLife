"""Offline HTTP tests for the legacy guide HTTP handler and browser opener."""

from __future__ import annotations

import json
import sys
import threading
import urllib.error
import urllib.request
from functools import partial
from http.server import ThreadingHTTPServer
from pathlib import Path

import pandas as pd
import pytest

from SeattleAsianLife.models import PLACES_COLUMNS
from SeattleAsianLife.web_server import GuideHandler, main, open_guide

FIXTURES = Path(__file__).parent / "fixtures"


def _sample_catalog() -> pd.DataFrame:
    rows = [
        {
            "place_id": "p1",
            "name": "UW Noodle Spot",
            "category": "restaurant",
            "cuisine": "noodles",
            "address": "4200 University Way NE",
            "city": "Seattle",
            "zip_code": "98105",
            "latitude": 47.6565,
            "longitude": -122.3130,
            "price": 16.0,
            "website": None,
            "opening_hours": None,
            "source": "osm",
            "source_id": "n1",
            "updated_at": None,
        }
    ]
    return pd.DataFrame(rows, columns=list(PLACES_COLUMNS))


def test_guide_handler_routes_search_and_static_files(tmp_path: Path, capsys) -> None:
    (tmp_path / "index.html").write_text("<h1>Guide</h1>", encoding="utf-8")
    handler = partial(GuideHandler, directory=str(tmp_path), catalog=_sample_catalog())
    with ThreadingHTTPServer(("127.0.0.1", 0), handler) as server:
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            base = f"http://127.0.0.1:{server.server_port}"
            with urllib.request.urlopen(f"{base}/index.html", timeout=5) as static_resp:
                assert static_resp.status == 200
                assert "<h1>Guide</h1>" in static_resp.read().decode("utf-8")

            with urllib.request.urlopen(
                f"{base}/api/search?cuisine=noodles&budget=20&radius=5000&lat=47.656&lon=-122.313",
                timeout=5,
            ) as search_resp:
                assert search_resp.status == 200
                payload = json.loads(search_resp.read().decode("utf-8"))
                assert payload["status"] == "results"
                assert payload["places"][0]["place_id"] == "p1"

            with pytest.raises(urllib.error.HTTPError) as missing_lon:
                urllib.request.urlopen(f"{base}/api/search?lat=47.65", timeout=5)
            assert missing_lon.value.code == 400

            with pytest.raises(urllib.error.HTTPError) as bad_num:
                urllib.request.urlopen(f"{base}/api/search?budget=notanumber", timeout=5)
            assert bad_num.value.code == 400
        finally:
            server.shutdown()
    assert "/api/search" not in capsys.readouterr().err


def test_open_guide_and_main_demo_smoke(monkeypatch: pytest.MonkeyPatch) -> None:
    opened: list[str] = []
    monkeypatch.setattr("SeattleAsianLife.web_server.platform.release", lambda: "6.0.0-generic")
    monkeypatch.setattr("SeattleAsianLife.web_server.webbrowser.open_new_tab", opened.append)
    open_guide("http://127.0.0.1:1234/")
    assert opened == ["http://127.0.0.1:1234/"]

    monkeypatch.setattr(
        "SeattleAsianLife.web_server.platform.release", lambda: "5.15.0-microsoft-standard"
    )
    monkeypatch.setattr(
        "SeattleAsianLife.web_server.shutil.which", lambda _cmd: "/usr/bin/rundll32"
    )
    popen_calls: list[list[str]] = []
    monkeypatch.setattr(
        "SeattleAsianLife.web_server.subprocess.Popen", lambda cmd: popen_calls.append(cmd)
    )
    open_guide("http://127.0.0.1:1234/")
    assert popen_calls and popen_calls[0][0] == "rundll32.exe"

    class FakeServer:
        server_port = 43210

        def __enter__(self):
            return self

        def __exit__(self, *_args):
            return False

        def serve_forever(self) -> None:
            raise KeyboardInterrupt

    monkeypatch.setattr(
        "SeattleAsianLife.web_server.ThreadingHTTPServer",
        lambda _addr, _handler: FakeServer(),
    )
    monkeypatch.setattr("SeattleAsianLife.web_server.open_guide", lambda _url: None)
    monkeypatch.setattr(sys, "argv", ["web_server", "--demo", "--legacy"])
    main()
