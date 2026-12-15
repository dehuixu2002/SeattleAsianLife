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


def test_runtime_export_omits_private_files_and_verifies_clean_data(tmp_path):
    from examples.export_deployment import stage_runtime
    from SeattleAsianLife.place_snapshots import load_place_snapshot

    source = _build_bundle(tmp_path)
    manifest = source / "places/places.manifest.json"
    data = json.loads(manifest.read_text())
    data["source_snapshot"] = {"file": "/Users/example/private.pbf", "sha256": "abc"}
    manifest.write_text(json.dumps(data))
    report_file = source / "report.json"
    report = json.loads(report_file.read_text())
    report["sha256"]["places/places.manifest.json"] = sha256_file(manifest)
    report_file.write_text(json.dumps(report))
    target = tmp_path / "runtime"
    stage_runtime(source, target)
    assert {p.name for p in (target / "places").iterdir()} == {"places.csv", manifest.name}
    exported = target / "places" / manifest.name
    assert "/Users/" not in exported.read_text()
    assert json.loads(exported.read_text())["source_snapshot"] == {"sha256": "abc"}
    settings = {"SEATTLEASIANLIFE_LIVE_BUNDLE": str(target)}
    assert load_snapshots(settings).places is not None
    with pytest.raises(DataLoadError, match="complete"):
        load_place_snapshot(exported)
    (target / "places/places.csv").write_text("changed")
    with pytest.raises(DataLoadError, match="checksum|Checksum"):
        load_snapshots(settings)


def test_runtime_report_keeps_counts_and_sources_without_review_records(tmp_path):
    from examples.export_deployment import stage_runtime

    source = _build_bundle(tmp_path)
    original = source / "report.json"
    report = json.loads(original.read_text())
    report["maintainer_notes"] = "private"
    report["places"] = {
        "accepted": 7, "menu_samples": 1, "missing": {"price": 3, "private": 1},
        "candidates": ["private"],
    }
    report["facilities"] = {"accepted": 6, "review_file": "private"}
    report["inspections"].update(
        skipped_aliases={"private-place-id": "county_identity_changed_or_shared"},
        match_counts={"confirmed": 2, "private": 1},
        reviewer="private",
    )
    report["transportation"]["metro_gtfs"]["local_path"] = "private"
    report["transportation"]["private"] = {"license": "private"}
    report["sha256"]["private.csv"] = "private"
    original.write_text(json.dumps(report))

    target = tmp_path / "runtime"
    stage_runtime(source, target)
    exported = json.loads((target / "report.json").read_text())
    assert "private" not in json.dumps(exported)
    assert "skipped_aliases" not in exported["inspections"]
    assert exported["places"]["accepted"] == 7
    assert exported["places"]["menu_samples"] == 1
    assert exported["places"]["missing"] == {"price": 3}
    assert exported["facilities"]["accepted"] == 6
    assert exported["inspections"]["match_counts"] == {"confirmed": 2}
    assert json.loads(original.read_text()) == report
    store = load_snapshots({"SEATTLEASIANLIFE_LIVE_BUNDLE": str(target)})
    assert store.datasets["metro_gtfs"].attribution == "King County Metro"
    assert store.datasets["inspections"].license == "Public Domain"
    assert "2026-08-14" in store.datasets["inspections"].note
