"""Build an offline live-data bundle from local Seattle snapshots."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from tempfile import TemporaryDirectory

import pandas as pd

from SeattleAsianLife.inspection_processing import clean_inspections, load_inspections
from SeattleAsianLife.matching import match_inspections
from SeattleAsianLife.models import DataLoadError
from SeattleAsianLife.place_snapshots import load_place_snapshot, sha256_file
from SeattleAsianLife.transportation_data import (
    clean_transportation_facilities,
    load_transportation_facilities,
    load_transportation_snapshot,
)

_LEGACY_SOURCES = ("metro_gtfs", "sound_transit_gtfs", "seattle_bike", "seattle_street")


def build_bundle(args: argparse.Namespace, stage: Path) -> dict:
    places, place_metadata = load_place_snapshot(args.places_manifest)
    raw, _ = load_inspections(args.inspection_csv)
    inspections, inspection_review = clean_inspections(raw)
    matches = match_inspections(places, inspections)
    inspections.to_csv(stage / "inspections.csv", index=False)
    inspection_review.to_csv(stage / "inspection_review.csv", index=False)
    matches.to_csv(stage / "matches.csv", index=False)

    facilities = []
    transport = {}
    for source in _LEGACY_SOURCES:
        rows, manifest = load_transportation_snapshot(
            args.transport_dir / f"{source}.manifest.json", source,
        )
        clean, review = clean_transportation_facilities(rows)
        facilities.append(clean)
        transport[source] = {
            "raw": len(rows), "accepted": len(clean), "review": len(review),
            "sha256": manifest["sha256"], "retrieved_at": manifest.get("retrieved_at"),
        }
        review.to_csv(stage / f"{source}_review.csv", index=False)

    parking, _ = load_transportation_facilities(args.parking_csv, "normalized_csv")
    # Off-street V2 supersedes legacy off-street. Street, bike and transit stay independent.
    combined, facility_review = clean_transportation_facilities(
        pd.concat([*facilities, parking], ignore_index=True), include_parking_v2=True,
    )
    combined.to_csv(stage / "facilities.csv", index=False)
    facility_review.to_csv(stage / "facility_review.csv", index=False)
    latest_event = inspections["inspection_date"].max()
    return {
        "places": {
            "manifest": str(args.places_manifest.resolve()),
            "accepted": len(places),
            "missing": places[["price", "address", "city", "cuisine"]].isna().sum().to_dict(),
            "sha256": place_metadata["sha256"],
        },
        "inspections": {
            "raw": len(raw), "accepted": len(inspections), "review": len(inspection_review),
            "events": inspections["inspection_serial_num"].nunique(),
            "latest_event_date": (
                latest_event.date().isoformat() if pd.notna(latest_event) else None
            ),
            "match_counts": matches["match_status"].value_counts().to_dict(),
            "raw_sha256": sha256_file(args.inspection_csv),
        },
        "transportation": transport,
        "parking_v2": {"input": len(parking), "sha256": sha256_file(args.parking_csv)},
        "facilities": {"accepted": len(combined), "review": len(facility_review)},
        "sha256": {
            name: sha256_file(stage / name)
            for name in ("inspections.csv", "matches.csv", "facilities.csv")
        },
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--places-manifest", required=True, type=Path)
    parser.add_argument("--inspection-csv", required=True, type=Path)
    parser.add_argument("--transport-dir", required=True, type=Path)
    parser.add_argument("--parking-csv", required=True, type=Path)
    parser.add_argument("--output-dir", required=True, type=Path)
    args = parser.parse_args()

    if args.output_dir.exists():
        parser.exit(1, "Choose a new output directory to preserve the current bundle.\n")
    try:
        args.output_dir.parent.mkdir(parents=True, exist_ok=True)
        with TemporaryDirectory(dir=args.output_dir.parent) as temporary:
            stage = Path(temporary) / "bundle"
            stage.mkdir()
            report = build_bundle(args, stage)
            content = json.dumps(report, indent=2, allow_nan=False) + "\n"
            (stage / "report.json").write_text(content, encoding="utf-8")
            stage.rename(args.output_dir)
        print(content, end="")
    except (DataLoadError, OSError, ValueError) as exc:
        parser.exit(1, f"Could not prepare live snapshots: {exc}\n")


if __name__ == "__main__":
    main()
