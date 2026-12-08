"""Join demo listings and inspection records, then export a browser preview."""

import argparse
import csv
import json
from importlib.resources import files
from pathlib import Path

from .accessibility import get_destination_accessibility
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
        visits[row["inspection_serial_num"]] = {
            "date": row["inspection_date"], "result": row["inspection_result"]
        }

    snapshot = files(__package__).joinpath("demo", "facilities.csv")
    raw, _ = load_transportation_facilities(snapshot, "normalized_csv")
    facilities, _ = clean_transportation_facilities(raw)
    for place in places:
        for field in ("price", "latitude", "longitude"):
            place[field] = float(place[field]) if place[field] else None
        match = matches.get(place["place_id"], {})
        place["match_status"] = match.get("match_status", "unmatched")
        place["inspections"] = []
        if place["match_status"] == "confirmed":
            visits = histories.get(match["establishment_id"], {})
            place["inspections"] = sorted(visits.values(), key=lambda r: r["date"], reverse=True)
        place["nearby"] = get_destination_accessibility(
            place["place_id"], (place["latitude"], place["longitude"]), facilities, radius_m=500
        )
    return places


def export_preview(output, *, places=None, live=False):
    """Write the self-contained demo page, with online map assets loaded by the browser."""
    template_path = files(__package__).joinpath("demo", "uw_discovery_guide.html")
    template = template_path.read_text(encoding="utf-8")
    data = json.dumps(
        load_places() if places is None else places, ensure_ascii=False,
    ).replace("<", r"\u003c")
    template = template.replace("/* LIVE_SEARCH */ false", "true" if live else "false")
    Path(output).write_text(template.replace("/* PLACE_DATA */", data), encoding="utf-8")


def main():
    """Export the UW discovery prototype."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", nargs="?", default="uw-discovery.html")
    export_preview(parser.parse_args().output)


if __name__ == "__main__":
    main()
