"""Verify the public snapshots and demonstrate the places-to-inspections join."""

import csv
import gzip
import hashlib
import json
from collections.abc import Iterator
from pathlib import Path

SNAPSHOTS = Path(__file__).resolve().parent


def read_rows(filename: str) -> Iterator[dict[str, str]]:
    """Read UTF-8 CSV records from a compressed snapshot."""
    with gzip.open(SNAPSHOTS / filename, "rt", encoding="utf-8", newline="") as snapshot:
        yield from csv.DictReader(snapshot)


def main() -> None:
    """Count confirmed matches and unique inspection events using published IDs."""
    manifest = json.loads((SNAPSHOTS / "manifest.json").read_text(encoding="utf-8"))
    for artifact in manifest["files"]:
        snapshot = SNAPSHOTS / artifact["file"]
        if hashlib.sha256(snapshot.read_bytes()).hexdigest() != artifact["sha256"]:
            raise SystemExit(f"Snapshot checksum mismatch: {snapshot.name}")

    places = {row["place_id"] for row in read_rows("osm-seattle-asian-places.csv.gz")}
    confirmed = {
        row["place_id"]: row["establishment_id"]
        for row in read_rows("place-inspection-matches.csv.gz")
        if row["match_status"] == "confirmed"
    }
    if not confirmed.keys() <= places or "" in confirmed.values():
        raise SystemExit("Confirmed links contain an invalid place or establishment ID.")

    linked_establishments = set(confirmed.values())
    events = {
        (row["establishment_id"], row["inspection_serial_num"])
        for row in read_rows("king-county-seattle-inspections.csv.gz")
        if row["establishment_id"] in linked_establishments
    }
    if {establishment_id for establishment_id, _ in events} != linked_establishments:
        raise SystemExit("Some confirmed establishments have no inspection records.")

    print(f"{len(places):,} places")
    print(f"{len(confirmed):,} places with confirmed inspection links")
    print(f"{len(events):,} distinct linked inspection events")


if __name__ == "__main__":
    main()
