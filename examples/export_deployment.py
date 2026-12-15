"""Export the files needed to run the guide from a verified local snapshot."""

import argparse
import json
import subprocess
from pathlib import Path
from shutil import copyfile
from tempfile import TemporaryDirectory
from zipfile import ZIP_DEFLATED, ZipFile

from SeattleAsianLife.api.dependencies import (
    FACILITY_DATASET_KEYS,
    load_snapshots,
    missing_datasets,
)
from SeattleAsianLife.models import MATCH_STATUSES, DataLoadError
from SeattleAsianLife.place_snapshots import read_manifest, sha256_file

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = "places/places.manifest.json"
TABLES = ("inspections.csv", "matches.csv", "facilities.csv")


def _runtime_report(report: dict, manifest_hash: str) -> dict:
    """Export aggregate counts and source metadata without maintainer review records."""

    def fields(section: dict, *keys: str) -> dict:
        return {key: section[key] for key in keys if type(section.get(key)) in (int, str)}

    places = report.get("places", {})
    inspections = report.get("inspections", {})
    transport = report.get("transportation", {})
    return {
        "places": {
            **fields(places, "accepted", "menu_samples", "sha256"),
            "manifest": MANIFEST,
            "missing": fields(places.get("missing", {}), "price", "address", "city", "cuisine"),
        },
        "inspections": {
            **fields(
                inspections, "accepted", "events", "latest_event_date",
                "url", "license", "attribution",
            ),
            "match_counts": fields(inspections.get("match_counts", {}), *MATCH_STATUSES),
        },
        "facilities": fields(report.get("facilities", {}), "accepted"),
        "transportation": {
            key: fields(
                transport[key], "accepted", "sha256", "retrieved_at", "snapshot_timestamp",
                "version", "url", "license", "attribution",
            )
            for key in FACILITY_DATASET_KEYS if key in transport
        },
        "sha256": {**{name: report["sha256"][name] for name in TABLES}, MANIFEST: manifest_hash},
    }


def stage_runtime(source: Path, target: Path) -> None:
    """Validate the full input, then publish just the runtime tables and provenance."""
    load_snapshots({"SEATTLEASIANLIFE_LIVE_BUNDLE": str(source)})
    original = read_manifest(source / MANIFEST)
    report = json.loads((source / "report.json").read_text(encoding="utf-8"))
    manifest = {
        k: original[k] for k in (
            "sha256", "version", "retrieved_at", "license", "attribution",
            "collections", "menu_prices", "rules_version", "accepted_count",
        ) if k in original
    }
    snapshot = original.get("source_snapshot", {})
    manifest["source_snapshot"] = {
        k: snapshot[k] for k in (
            "source_url", "sha256", "retrieved_at", "snapshot_timestamp", "license", "attribution",
        ) if k in snapshot
    }
    manifest["format"] = "sal-runtime-v1"
    manifest["file"] = "places.csv"
    manifest["artifacts"] = {"clean": {"file": "places.csv", "sha256": original["sha256"]}}
    (target / "places").mkdir(parents=True)
    copyfile(source / "places" / original["file"], target / "places/places.csv")
    for name in TABLES:
        copyfile(source / name, target / name)
    (target / MANIFEST).write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    runtime_report = _runtime_report(report, sha256_file(target / MANIFEST))
    (target / "report.json").write_text(json.dumps(runtime_report, indent=2), encoding="utf-8")


def main() -> None:
    """Create a new private deployment archive without modifying the source snapshot."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=Path("data/processed/live"))
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    revision = subprocess.check_output(
        ["git", "rev-parse", "HEAD"], cwd=ROOT, text=True,
    )
    with TemporaryDirectory() as temp:
        target = Path(temp) / "data/processed/live"
        stage_runtime(args.source, target)
        store = load_snapshots({"SEATTLEASIANLIFE_LIVE_BUNDLE": str(target)})
        if missing := missing_datasets(store):
            raise DataLoadError(f"Missing deployment sources: {missing}")
        with ZipFile(args.output, "x", ZIP_DEFLATED) as archive:
            for name in (*TABLES, MANIFEST, "places/places.csv", "report.json"):
                archive.write(target / name, "data/processed/live/" + name)
            archive.writestr("REVISION.txt", revision)
            archive.write(ROOT / "DATA_SOURCES.md", "DATA_SOURCES.md")
            archive.write(ROOT / "docs/deployment_prompt.md", "DEPLOYMENT_PROMPT.md")


if __name__ == "__main__":
    main()
