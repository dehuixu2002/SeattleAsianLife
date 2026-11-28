"""Join demo listings and inspection records, then export a browser preview."""

import argparse
import csv
import json
from importlib.resources import files
from pathlib import Path


def load_places():
    """Return the demo listings with inspection histories matched by name and address."""
    assets = files(__package__).joinpath("demo")
    with assets.joinpath("places.csv").open(encoding="utf-8", newline="") as source:
        places = list(csv.DictReader(source))
    with assets.joinpath("inspections.csv").open(encoding="utf-8", newline="") as source:
        inspections = sorted(csv.DictReader(source), key=lambda row: row["date"], reverse=True)

    histories = {}
    for record in inspections:
        key = (record["name"].casefold().strip(), record["address"].casefold().strip())
        histories.setdefault(key, []).append(record)

    for place in places:
        key = (place["name"].casefold().strip(), place["address"].casefold().strip())
        place["price"] = int(place["price"])
        place["lat"] = float(place["lat"])
        place["lon"] = float(place["lon"])
        place["inspections"] = histories.get(key, [])
    return places


def export_preview(output):
    """Write the self-contained demo page, with online map assets loaded by the browser."""
    template = files(__package__).joinpath("demo", "preview.html").read_text(encoding="utf-8")
    data = json.dumps(load_places(), ensure_ascii=False).replace("<", r"\u003c")
    Path(output).write_text(template.replace("/* PLACE_DATA */", data), encoding="utf-8")


def main():
    """Export the UW discovery prototype."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", nargs="?", default="uw-discovery.html")
    export_preview(parser.parse_args().output)


if __name__ == "__main__":
    main()
