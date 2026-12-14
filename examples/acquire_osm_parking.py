"""Acquire BBBike Seattle OSM PBF parking features offline and resolve against SDOT."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from SeattleAsianLife.models import DataLoadError
from SeattleAsianLife.osm_places import DEFAULT_PBF
from SeattleAsianLife.parking_enrichment import (
    extract_osm_parking,
    load_parking_curation,
    resolve_offstreet_parking,
)
from SeattleAsianLife.place_snapshots import sha256_file
from SeattleAsianLife.transportation_data import load_transportation_snapshot


def main() -> None:
    """Extract Seattle OSM parking offline and optionally resolve against an SDOT snapshot."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pbf", type=Path, default=DEFAULT_PBF)
    parser.add_argument("--download", action="store_true")
    parser.add_argument("--expected-sha256")
    parser.add_argument("--sdot-manifest", type=Path)
    parser.add_argument(
        "--curation", type=Path,
        default=Path(__file__).with_name("curation") / "seattle_parking.json",
    )
    parser.add_argument("--output-dir", type=Path, default=Path("data/processed/parking"))
    args = parser.parse_args()

    try:
        osm_records, source_meta = extract_osm_parking(
            args.pbf,
            download=args.download,
            expected_sha256=args.expected_sha256,
        )
        args.output_dir.mkdir(parents=True, exist_ok=True)
        serializable = [
            {key: value for key, value in row.items() if key != "_polygon"}
            for row in osm_records
        ]
        (args.output_dir / "osm_parking_raw.json").write_text(
            json.dumps(serializable, indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )
        summary = {
            "osm_record_count": len(osm_records),
            "source_manifest": source_meta,
        }
        if args.sdot_manifest is not None:
            sdot_raw, sdot = load_transportation_snapshot(args.sdot_manifest, "seattle_offstreet")
            curation = load_parking_curation(args.curation)
            clean_df, review_df = resolve_offstreet_parking(
                sdot_raw, osm_records, curation=curation,
            )
            clean_df.to_csv(args.output_dir / "offstreet_parking_v2.csv", index=False)
            review_df.to_csv(args.output_dir / "offstreet_parking_review.csv", index=False)
            summary["resolved_clean_count"] = len(clean_df)
            summary["resolved_review_count"] = len(review_df)
            summary["curation_sha256"] = sha256_file(args.curation)
            summary["manually_verified_count"] = int(
                clean_df["verification_status"].eq("manually_verified").sum()
            )
            csv = args.output_dir / "offstreet_parking_v2.csv"
            provenance = {
                "sha256": sha256_file(csv), "curation_sha256": summary["curation_sha256"],
                "sources": {"seattle_offstreet": sdot, "osm_parking": source_meta},
            }
            csv.with_suffix(".manifest.json").write_text(
                json.dumps(provenance, indent=2) + "\n", encoding="utf-8",
            )
        print(json.dumps(summary, indent=2))
    except DataLoadError as exc:
        parser.exit(1, str(exc) + "\n")


if __name__ == "__main__":
    main()
