"""Build the guide's local inspection and transportation CSVs from source snapshots."""

import argparse
import json
import os
from collections import Counter
from pathlib import Path
from tempfile import NamedTemporaryFile

import pandas as pd

from SeattleAsianLife.inspection_processing import clean_inspections, load_inspections
from SeattleAsianLife.matching import match_inspections
from SeattleAsianLife.parking_enrichment import extract_osm_parking, resolve_offstreet_parking
from SeattleAsianLife.place_snapshots import load_place_snapshot, publish_places
from SeattleAsianLife.transportation_data import (
    clean_transportation_facilities,
    load_transportation_snapshot,
)

FACILITY_SOURCES = (
    "metro_gtfs", "sound_transit_gtfs", "seattle_bike", "seattle_street", "seattle_offstreet",
)


def write_csv(frame, path):
    """Publish a complete CSV and preserve structured parking fields as JSON."""
    path.parent.mkdir(parents=True, exist_ok=True)
    frame = frame.copy()
    for column in ("source_provenance", "conflict_details"):
        if column in frame:
            frame[column] = frame[column].map(
                lambda value: json.dumps(value, ensure_ascii=False) if isinstance(value, dict)
                else value
            )
    with NamedTemporaryFile(dir=path.parent, delete=False) as temporary:
        temp_path = Path(temporary.name)
    try:
        frame.to_csv(temp_path, index=False)
        os.replace(temp_path, path)
    finally:
        temp_path.unlink(missing_ok=True)


def publish_local_places(places, source_manifest, bounds_manifest, output):
    """Limit a published Seattle dataset to the UW area's recorded bounds."""
    _, scope = load_place_snapshot(bounds_manifest)
    west, south, east, north = scope["boundary_bounds"]
    local = places.loc[places.longitude.between(west, east) & places.latitude.between(south, north)]
    keys = ("source", "source_snapshot", "retrieved_at", "attribution", "license", "rules_version")
    metadata = {key: source_manifest[key] for key in keys if key in source_manifest}
    metadata.update(
        scope="UW-area bounding box",
        boundary_bounds=scope["boundary_bounds"],
        accepted_count=len(local),
        category_counts=dict(Counter(local.category)),
        source_manifest_version=source_manifest["version"],
        boundary_manifest_version=scope["version"],
    )
    output.mkdir(parents=True, exist_ok=True)
    publish_places(output, local, pd.DataFrame(columns=["source_id", "review_reason"]), metadata)
    print(f"Published {len(local)} UW places to {output}")
    return local, metadata


def prepare_facilities(raw_dir, output, places_manifest, parking_pbf):
    """Load supplied, checksum-verified transportation sources."""
    frames = []
    for kind in FACILITY_SOURCES:
        manifest = raw_dir / f"{kind}.manifest.json"
        if not manifest.is_file():
            print(f"Unavailable: {manifest}")
            continue
        raw, metadata = load_transportation_snapshot(manifest, kind)
        if metadata.get("retrieved_at"):
            print(f"{kind}: {len(raw)} source rows, retrieved {metadata['retrieved_at']}")
        if kind == "seattle_offstreet" and parking_pbf:
            from shapely.geometry import box, mapping

            bounds = places_manifest.get("boundary_bounds")
            boundary = (
                {"type": "FeatureCollection", "features": [{"geometry": mapping(box(*bounds))}]}
                if bounds else None
            )
            osm, _ = extract_osm_parking(parking_pbf, boundary=boundary)
            clean, _ = resolve_offstreet_parking(raw, osm)
            frames.append(clean)
        else:
            clean, _ = clean_transportation_facilities(raw)
            if kind == "seattle_street":
                # SDOT explicitly classifies these categories as public curb
                # spaces. Signage and time-dependent restrictions still apply.
                curb = clean["restrictions"].str.split(" | ", regex=False).str[0].str.strip()
                public = curb.isin(["Unrestricted Parking", "Time Limited Parking", "Paid Parking"])
                paid = curb.eq("Paid Parking").fillna(False)
                clean.loc[public, "access_status"] = "public"
                clean.loc[public, "verification_status"] = "source_verified"
                clean.loc[paid, "pricing_status"] = "paid"
            frames.append(clean)
    if frames:
        facilities = pd.concat(frames, ignore_index=True)
        write_csv(facilities, output)
        print(f"Published {len(facilities)} transportation records to {output}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--places-manifest", type=Path, required=True)
    parser.add_argument("--uw-bounds-manifest", type=Path)
    parser.add_argument("--raw-inspections", type=Path)
    parser.add_argument("--transportation-dir", type=Path, default=Path("data/raw/transportation"))
    parser.add_argument("--parking-pbf", type=Path)
    parser.add_argument("--output-dir", type=Path, default=Path("data/processed"))
    args = parser.parse_args()
    places, manifest = load_place_snapshot(args.places_manifest)
    if args.uw_bounds_manifest:
        places, manifest = publish_local_places(
            places, manifest, args.uw_bounds_manifest, args.output_dir / "uw-places",
        )
    if args.raw_inspections:
        raw, _ = load_inspections(args.raw_inspections)
        inspections, _ = clean_inspections(raw)
        matches = match_inspections(places, inspections)
        write_csv(inspections, args.output_dir / "inspections" / "inspections.csv")
        write_csv(matches, args.output_dir / "inspections" / "matches.csv")
        print(f"Published {len(inspections)} inspection rows and {len(matches)} place matches")
        print(matches["match_status"].value_counts().to_string())
    prepare_facilities(
        args.transportation_dir, args.output_dir / "transportation" / "facilities.csv",
        manifest, args.parking_pbf,
    )


if __name__ == "__main__":
    main()
