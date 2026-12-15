"""Export the files needed to run the guide from a verified local snapshot."""

import argparse
import json
import subprocess
from pathlib import Path
from shutil import copyfile
from tempfile import TemporaryDirectory
from zipfile import ZIP_DEFLATED, ZipFile

from SeattleAsianLife.api.dependencies import load_snapshots, missing_datasets
from SeattleAsianLife.models import DataLoadError
from SeattleAsianLife.place_snapshots import read_manifest, sha256_file

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = "places/places.manifest.json"
TABLES = ("inspections.csv", "matches.csv", "facilities.csv")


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
    report["sha256"] = {
        **{name: report["sha256"][name] for name in TABLES},
        MANIFEST: sha256_file(target / MANIFEST),
    }
    (target / "report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")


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
