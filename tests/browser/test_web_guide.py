"""Browser regressions for the standalone SAL guide."""

import json
import os
import subprocess
import sys
from pathlib import Path
from urllib.request import urlopen

import pandas as pd
import pytest

from SeattleAsianLife.guide_export import export_preview, load_places
from SeattleAsianLife.models import PLACES_COLUMNS
from SeattleAsianLife.place_snapshots import publish_places

playwright = pytest.importorskip("playwright.sync_api")
LEAFLET_URL = "https://unpkg.com/leaflet@1.9.4/dist/leaflet"


@pytest.fixture(scope="module")
def browser():
    with playwright.sync_playwright() as driver:
        instance = driver.chromium.launch(executable_path=os.getenv("SAL_CHROMIUM_EXECUTABLE"))
        yield instance
        instance.close()


@pytest.fixture(scope="module")
def leaflet():
    assets = {}
    for extension in ("js", "css"):
        if path := os.getenv(f"SAL_LEAFLET_{extension.upper()}"):
            assets[extension] = Path(path).read_bytes()
        else:
            with urlopen(f"{LEAFLET_URL}.{extension}", timeout=30) as response:
                assets[extension] = response.read()
    return assets


@pytest.fixture
def page(browser, leaflet):
    page = browser.new_page(viewport={"width": 1280, "height": 900})
    page.route("https://**/*", lambda route: route.abort())
    page.route(f"{LEAFLET_URL}.js", lambda route: route.fulfill(
        body=leaflet["js"], content_type="application/javascript",
    ))
    page.route(f"{LEAFLET_URL}.css", lambda route: route.fulfill(
        body=leaflet["css"], content_type="text/css",
    ))
    yield page
    page.close()


@pytest.fixture
def start_sal(tmp_path):
    processes = []

    def start(*args):
        command = [
            sys.executable, "-c",
            "from SeattleAsianLife import web_server; "
            "web_server.open_guide = lambda url: None; web_server.main()",
            "--legacy",
            *args,
        ]
        process = subprocess.Popen(
            command, cwd=tmp_path, stdout=subprocess.PIPE, text=True,
            env={
                **os.environ, "PYTHONUNBUFFERED": "1",
                "PYTHONPATH": os.pathsep.join(sys.path),
            },
        )
        processes.append(process)
        for _ in range(5):
            line = process.stdout.readline()
            if line.startswith("Seattle Asian Life: "):
                return line.removeprefix("Seattle Asian Life: ").strip()
            if not line:
                break
        pytest.fail("SAL did not announce a listening address")

    yield start
    for process in processes:
        process.terminate()
        process.communicate(timeout=10)


def search(page, keyword):
    field = page.get_by_role("searchbox", name="Search places")
    if not field.is_visible():
        page.get_by_role("button", name="Filters", exact=True).click()
    field.fill(keyword)


def open_results(page):
    button = page.get_by_role("button", name="View results", exact=False)
    if button.get_attribute("aria-expanded") != "true":
        button.click()


@pytest.mark.parametrize("live", [False, True], ids=["export", "SAL"])
def test_keyword_parity_and_offscreen_marker(page, tmp_path, start_sal, live):
    if live:
        url = start_sal("--demo")
    else:
        output = tmp_path / "guide.html"
        export_preview(output)
        url = output.as_uri()
    page.goto(url)
    playwright.expect(page.locator("header")).to_contain_text("Demonstration data")
    search(page, "chinese")
    playwright.expect(page.locator("#count")).to_have_text("4 places found")
    search(page, "Northgate")
    playwright.expect(page.locator("#count")).to_have_text("1 place found")
    open_results(page)
    page.get_by_role("button", name="Show results on map").click()
    marker = page.locator(".leaflet-marker-icon").first
    playwright.expect(marker).to_be_in_viewport()
    marker.click()
    playwright.expect(page.locator("#details")).to_contain_text("Northgate Pho Kitchen")


def test_search_error_clears_details_and_can_recover(page, start_sal):
    page.goto(start_sal("--demo"))
    search(page, "Noodle House")
    playwright.expect(page.locator("#count")).to_have_text("1 place found")
    open_results(page)
    page.locator("#results button").click()
    playwright.expect(page.locator("#details h2")).to_contain_text("Noodle House")
    page.route("**/api/search?**", lambda route: route.fulfill(status=503))
    search(page, "Northgate")
    playwright.expect(page.locator("#count")).to_contain_text("Search unavailable")
    playwright.expect(page.locator("#detail-panel")).to_be_hidden()
    playwright.expect(page.locator('[data-target="results-panel"]')).to_have_text("View results")
    page.unroute("**/api/search?**")
    search(page, "Noodle House")
    playwright.expect(page.locator("#count")).to_have_text("1 place found")
    open_results(page)
    page.locator("#results button").click()
    playwright.expect(page.locator("#details h2")).to_contain_text("Noodle House")


def test_default_snapshot_labels_and_tokens(page, tmp_path, start_sal):
    directory = tmp_path / "data/processed/uw-places"
    rows = pd.DataFrame([
        {
            "place_id": str(index), "name": name, "cuisine": cuisine, "category": "restaurant",
            "latitude": 47.65, "longitude": -122.31, "source": "Fixture", "source_id": str(index),
        }
        for index, (name, cuisine) in enumerate(
            [("Multi Cafe", "asian;sushi"), ("Unknown Cafe", None)], 1,
        )
    ], columns=PLACES_COLUMNS)
    publish_places(directory, rows, pd.DataFrame(), {"source": "Browser fixture"})
    page.goto(start_sal())
    playwright.expect(page.locator("header")).to_contain_text(
        "Published place snapshot · Browser fixture",
    )
    playwright.expect(page.locator("#count")).to_have_text("2 places found")
    open_results(page)
    playwright.expect(page.locator("#results")).to_contain_text("Cuisine unavailable")
    search(page, "")
    options = page.locator("#cuisine option").evaluate_all(
        "(options) => options.map(option => option.value)",
    )
    assert options == ["", "asian", "sushi"], json.dumps(options)
    page.locator("#cuisine").select_option("sushi")
    playwright.expect(page.locator("#count")).to_have_text("1 place found")
    open_results(page)
    page.locator("#results button").click()
    playwright.expect(page.locator("#details")).to_contain_text("straight-line distance")
    page.locator("#details summary").get_by_text("Getting there", exact=True).click()
    playwright.expect(page.get_by_text("Transit and parking data are not included")).to_be_visible()

def test_export_displays_conflicts_and_facility_source_failure(page, tmp_path):
    place = next(place for place in load_places() if "Noodle House" in place["name"])
    place["inspections"][0].update(result=None, conflicting=True)
    place["nearby"]["source_availability"]["transit"] = {
        "status": "error", "message": "Transit source failed validation.",
    }
    output = tmp_path / "guide.html"
    export_preview(output, places=[place])
    page.goto(output.as_uri())
    open_results(page)
    page.locator("#results button").click()
    details = page.locator("#details")
    details.get_by_text("Sample food inspection history", exact=True).click()
    withheld = details.get_by_text("Conflicting results withheld", exact=False)
    playwright.expect(withheld).to_be_visible()
    playwright.expect(withheld).to_contain_text("Public Health - Seattle & King County")
    details.get_by_text("Getting there", exact=True).click()
    playwright.expect(details.get_by_text("Transit source failed validation.")).to_be_visible()
    playwright.expect(details.get_by_text("Public access unverified", exact=False)).to_be_visible()

def test_reset_origin_keeps_matching_marker_in_view(page, start_sal):
    page.goto(start_sal("--demo"))
    search(page, "Northgate")
    playwright.expect(page.locator("#count")).to_have_text("1 place found")
    page.get_by_role("button", name="Choose your starting point").click()
    page.locator("#map").click(position={"x": 800, "y": 320})
    reset = page.get_by_role("button", name="Use UW campus")
    playwright.expect(reset).to_be_visible()
    with page.expect_response(lambda response: (
        "/api/search?" in response.url and "lat=47.6553" in response.url
    )):
        reset.click()
    playwright.expect(page.locator("#origin-status")).to_have_text("Starting point: UW campus")
    playwright.expect(page.locator(".leaflet-marker-icon").first).to_be_in_viewport()
