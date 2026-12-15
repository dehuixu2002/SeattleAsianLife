"""Unit tests for live bundle verification and metadata report attachment."""

from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest

from SeattleAsianLife.api.dependencies import load_snapshots
from SeattleAsianLife.models import DataLoadError
from SeattleAsianLife.place_snapshots import sha256_file

FIXTURES = Path(__file__).parent / "fixtures"


def _build_bundle(tmp_path: Path, *, tamper_checksum: bool = False) -> Path:
    bundle = tmp_path / "bundle"
    places_dir = bundle / "places"
    places_dir.mkdir(parents=True)

    places_csv = places_dir / "places.csv"
    review_csv = places_dir / "review.csv"
    metadata_json = places_dir / "metadata.json"
    shutil.copy2(FIXTURES / "sample_places_clean.csv", places_csv)
    review_csv.write_text("name,category\n", encoding="utf-8")
    metadata_json.write_text("{}", encoding="utf-8")
    manifest_payload = {
        "file": "places.csv",
        "sha256": sha256_file(places_csv),
        "retrieved_at": "2026-12-10T00:00:00Z",
        "license": "ODbL",
        "attribution": "OpenStreetMap contributors",
        "artifacts": {
            "clean": {
                "file": "places.csv",
                "sha256": sha256_file(places_csv),
            },
            "review": {
                "file": "review.csv",
                "sha256": sha256_file(review_csv),
            },
            "metadata": {
                "file": "metadata.json",
                "sha256": sha256_file(metadata_json),
            },
        },
    }
    manifest_path = places_dir / "places.manifest.json"
    manifest_path.write_text(json.dumps(manifest_payload), encoding="utf-8")

    facilities = bundle / "facilities.csv"
    inspections = bundle / "inspections.csv"
    matches = bundle / "matches.csv"
    shutil.copy2(FIXTURES / "sample_facilities.csv", facilities)
    shutil.copy2(FIXTURES / "sample_inspections_clean.csv", inspections)
    shutil.copy2(FIXTURES / "sample_matches.csv", matches)

    report = {
        "sha256": {
            "facilities.csv": "deadbeef" if tamper_checksum else sha256_file(facilities),
            "inspections.csv": sha256_file(inspections),
            "matches.csv": sha256_file(matches),
            "places/places.manifest.json": sha256_file(manifest_path),
        },
        "transportation": {
            "metro_gtfs": {
                "retrieved_at": "2026-12-11T00:00:00Z",
                "license": "King County",
                "attribution": "King County Metro",
            }
        },
        "inspections": {
            "license": "Public Domain",
            "attribution": "Public Health - Seattle & King County",
            "latest_event_date": "2026-08-14",
        },
    }
    (bundle / "report.json").write_text(json.dumps(report), encoding="utf-8")
    return bundle


def test_load_snapshots_live_bundle_applies_metadata_and_verifies_sha256(tmp_path: Path) -> None:
    bundle = _build_bundle(tmp_path)
    store = load_snapshots({"SEATTLEASIANLIFE_LIVE_BUNDLE": str(bundle)})

    assert store.places is not None
    assert store.facilities is not None
    assert store.inspections is not None
    assert store.datasets["places"].license == "ODbL"
    assert store.datasets["inspections"].license == "Public Domain"
    assert "2026-08-14" in (store.datasets["inspections"].note or "")


def test_load_snapshots_live_bundle_rejects_corrupted_artifact(tmp_path: Path) -> None:
    bundle = _build_bundle(tmp_path, tamper_checksum=True)
    with pytest.raises(DataLoadError, match="checksum"):
        load_snapshots({"SEATTLEASIANLIFE_LIVE_BUNDLE": str(bundle)})
