"""Search synthetic places and display nearby transportation for the first result."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import pandas as pd

from SeattleAsianLife.accessibility import get_destination_accessibility
from SeattleAsianLife.models import PLACE_CATEGORIES, PLACES_DTYPES
from SeattleAsianLife.search import search_places
from SeattleAsianLife.transportation_data import (
    clean_transportation_facilities,
    load_transportation_facilities,
)

_FIXTURES = Path(__file__).resolve().parents[1] / "tests" / "fixtures"


def main() -> None:
    """Run the offline workflow from normalized places to an accessibility summary."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--keyword", default="Chinese")
    parser.add_argument("--category", choices=PLACE_CATEGORIES)
    parser.add_argument("--max-price", type=float, default=20)
    parser.add_argument("--origin", nargs=2, type=float, default=(47.6578, -122.3131))
    parser.add_argument("--search-radius", type=float)
    parser.add_argument("--facility-radius", type=float, default=500)
    args = parser.parse_args()
    places = pd.read_csv(_FIXTURES / "sample_places_clean.csv", dtype=PLACES_DTYPES)
    raw, _ = load_transportation_facilities(_FIXTURES / "sample_facilities.csv", "normalized_csv")
    facilities, _ = clean_transportation_facilities(raw)
    result = search_places(
        places, keyword=args.keyword, category=args.category, max_price=args.max_price,
        origin=tuple(args.origin), max_distance_m=args.search_radius,
    )
    summary = None
    if result["places"]:
        place = result["places"][0]
        summary = get_destination_accessibility(
            place["place_id"], (place.get("latitude"), place.get("longitude")),
            facilities, radius_m=args.facility_radius,
        )
    print(json.dumps({
        "notice": "Synthetic records for offline demonstration only.",
        "search": result,
        "selected_accessibility": summary,
    }, indent=2, allow_nan=False))
    if result["status"] in ("error", "invalid_origin") or (
        summary is not None and summary["status"] in ("error", "invalid_coordinates")
    ):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
