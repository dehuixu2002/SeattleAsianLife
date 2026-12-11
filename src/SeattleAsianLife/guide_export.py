"""Join demo listings and inspection records, then export a browser preview."""

import argparse
import csv
import json
import math
from html import escape
from importlib.resources import files
from pathlib import Path

from .accessibility import get_destination_accessibility
from .models import INSPECTION_DISCLAIMER, DataLoadError
from .transportation_data import clean_transportation_facilities, load_transportation_facilities


def read_sample(filename):
    """Read a packaged team fixture as CSV records."""
    with files(__package__).joinpath("demo", filename).open(encoding="utf-8", newline="") as source:
        return list(csv.DictReader(source))


def load_places():
    """Load team place records and attach confirmed inspections and nearby facilities."""
    places = read_sample("places.csv")
    matches = {row["place_id"]: row for row in read_sample("matches.csv")}
    histories = {}
    for row in read_sample("inspections.csv"):
        visits = histories.setdefault(row["establishment_id"], {})
        visits.setdefault(row["inspection_serial_num"], []).append(row)

    snapshot = files(__package__).joinpath("demo", "facilities.csv")
    try:
        raw, _ = load_transportation_facilities(snapshot, "normalized_csv")
        facilities, _ = clean_transportation_facilities(raw)
        source_statuses = None
    except DataLoadError:
        facilities = None
        source_statuses = dict.fromkeys(("transit", "bicycle_parking", "car_parking"), "error")
    for place in places:
        for field in ("price", "latitude", "longitude"):
            value = float(place[field]) if place[field] else None
            place[field] = value if value is not None and math.isfinite(value) else None
        match = matches.get(place["place_id"], {})
        place["match_status"] = match.get("match_status", "unmatched")
        place["inspections"] = []
        if place["match_status"] == "confirmed":
            visits = histories.get(match["establishment_id"], {})
            for rows in visits.values():
                outcomes = {
                    row["inspection_result"].strip().casefold(): row["inspection_result"].strip()
                    for row in sorted(rows, key=lambda row: row["inspection_result"])
                    if row["inspection_result"].strip()
                }
                place["inspections"].append({
                    "date": max(row["inspection_date"] for row in rows),
                    "result": next(iter(outcomes.values())) if len(outcomes) == 1 else None,
                    "conflicting": len(outcomes) > 1,
                    "sources": sorted({row["source"] for row in rows if row["source"]}),
                })
            place["inspections"].sort(
                key=lambda row: (row["date"], row["result"] or ""), reverse=True,
            )
        place["nearby"] = get_destination_accessibility(
            place["place_id"], (place["latitude"], place["longitude"]), facilities, radius_m=500,
            source_statuses=source_statuses,
        )
    return places


def export_preview(output, *, places=None, live=False, manifest=None):
    """Write the self-contained demo page, with online map assets loaded by the browser."""
    template_path = files(__package__).joinpath("demo", "uw_discovery_guide.html")
    template = template_path.read_text(encoding="utf-8")
    data = json.dumps(
        load_places() if places is None else places, ensure_ascii=False, allow_nan=False,
    ).replace("<", r"\u003c")
    template = template.replace("/* LIVE_SEARCH */ false", "true" if live else "false")
    label = "Demonstration data"
    if manifest is not None:
        source = manifest.get("source") or manifest.get("source_snapshot", {}).get("source_url")
        identifier = source or manifest.get("version")
        label = "Published place snapshot"
        if identifier:
            label += f" · {identifier}"
    template = template.replace("<!-- CATALOG_LABEL -->", escape(label))
    # JavaScript lowercasing alone does not match Python's full Unicode casefold.
    casefold_overrides = {
        char: char.casefold() for char in map(chr, range(0x110000))
        if char.casefold() != char.lower()
    }
    template = template.replace(
        "/* CASEFOLD_OVERRIDES */ {}", json.dumps(casefold_overrides),
    )
    template = template.replace("<!-- INSPECTION_DISCLAIMER -->", escape(INSPECTION_DISCLAIMER))
    Path(output).write_text(template.replace("/* PLACE_DATA */", data), encoding="utf-8")


def main():
    """Export the UW discovery prototype."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", nargs="?", default="uw-discovery.html")
    export_preview(parser.parse_args().output)


if __name__ == "__main__":
    main()
