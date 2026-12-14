"""Exercise the README example with only the installed package and synthetic data."""

from importlib.resources import files

import pandas as pd

from SeattleAsianLife.inspections import get_inspection_history
from SeattleAsianLife.search import search_places


def test_packaged_demo():
    demo = files("SeattleAsianLife").joinpath("demo")
    places = pd.read_csv(demo.joinpath("places.csv"))
    result = search_places(places, keyword="Noodle House")
    assert result["total_count"] == 1
    place = result["places"][0]
    history = get_inspection_history(
        place["place_id"],
        pd.read_csv(demo.joinpath("inspections.csv"), parse_dates=["inspection_date"]),
        pd.read_csv(demo.joinpath("matches.csv")),
    )
    assert history["match_status"] == "confirmed"
    assert history["inspections"]
