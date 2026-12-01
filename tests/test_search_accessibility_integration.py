"""Exercise the public search-to-accessibility example with synthetic data."""

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_search_and_accessibility_example():
    process = subprocess.run(
        [sys.executable, "examples/search_accessibility.py"],
        cwd=ROOT, check=True, capture_output=True, text=True,
    )
    output = json.loads(process.stdout)
    expected = json.loads((ROOT / "tests/fixtures/expected_outputs.json").read_text())
    expected_search = expected["search_places_chinese_under_20"]["expected_result"]
    expected_access = expected["get_destination_accessibility_available"]["expected_result"]
    assert "Synthetic" in output["notice"]
    places = output["search"]["places"]
    assert [place["place_id"] for place in places] == expected_search["place_ids"]
    assert places[0]["distance_m"] == 0.0 < places[1]["distance_m"]
    summary = output["selected_accessibility"]
    assert summary["place_id"] == places[0]["place_id"]
    assert summary["status"] == expected_access["status"]
    assert [stop["facility_id"] for stop in summary["transit_stops"]] == (
        expected_access["transit_stop_ids_sorted"]
    )
    assert summary["bicycle_parking"][0]["capacity"] == 8
    assert summary["bicycle_parking"][0]["parking_rate"] is None
    assert summary["car_parking"][0]["parking_rate"] == "$4.00/hr"
    assert "static" in summary["message"].lower()


def test_search_and_accessibility_example_handles_nan_radius_gracefully():
    process = subprocess.run(
        [sys.executable, "examples/search_accessibility.py", "--facility-radius", "nan"],
        cwd=ROOT, check=False, capture_output=True, text=True,
    )
    assert process.returncode != 0
    assert "ValueError" not in process.stderr
    output = json.loads(process.stdout)
    assert output["selected_accessibility"]["status"] == "error"
    assert output["selected_accessibility"]["radius_m"] is None
