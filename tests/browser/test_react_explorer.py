"""React explorer checks against an explicitly started mock frontend."""

from __future__ import annotations

import os
import re

import pytest

pytest.importorskip("playwright.sync_api")
from playwright.sync_api import expect, sync_playwright  # noqa: E402

MOCK_URL = os.environ.get("SEATTLEASIANLIFE_MOCK_UI_URL")
pytestmark = pytest.mark.skipif(not MOCK_URL, reason="start the mock React frontend first")


@pytest.fixture(scope="module")
def browser():
    with sync_playwright() as playwright:
        with playwright.chromium.launch() as chromium:
            yield chromium


def test_keyboard_origin_and_selected_facility_layers(browser):
    with browser.new_context(viewport={"width": 1440, "height": 960}) as context:
        page = context.new_page()
        page.route("**/tile.openstreetmap.org/**", lambda route: route.abort())
        page.goto(MOCK_URL)
        expect(page.get_by_text("Places (9)", exact=True)).to_be_visible()
        explorer = page.get_by_role("region", name="Seattle discovery map")
        expect(explorer.get_by_text("Map tiles unavailable.", exact=False)).to_be_visible()

        pick = explorer.get_by_role("button", name="Choose starting point on map")
        pick.click()
        page.keyboard.press("Escape")
        expect(pick).to_be_focused()
        pick.click()
        explorer.locator(".sal-map-canvas").click(position={"x": 120, "y": 150})
        expect(explorer.get_by_text(re.compile(r"Origin \("))).to_be_visible()
        pick.click()
        explorer.get_by_role("button", name="Use map center").press("Enter")
        expect(pick).to_be_focused()

        place = explorer.get_by_role(
            "button", name=re.compile("Place on map: .*King Noodle House"),
        )
        place.press("Enter")
        expect(place).to_have_attribute("aria-pressed", "true")
        expect(place).to_be_focused()
        expect(page.get_by_role("region", name="Place detail")).to_contain_text("King Noodle House")

        candidate = explorer.get_by_role(
            "button", name=re.compile("Facility on map: .*Unclassified Parcel"),
        )
        expect(candidate).to_have_count(0)
        layer = page.get_by_label(re.compile("Unverified SDOT/OSM"))
        layer.check()
        expect(candidate).to_be_visible()
        candidate.press("Space")
        nearby = page.get_by_role("region", name="Nearby facilities")
        selected = nearby.get_by_role("button", name=re.compile("Unclassified Parcel"))
        expect(selected).to_have_attribute("aria-pressed", "true")
        layer.uncheck()
        expect(candidate).to_have_count(0)
        expect(selected).to_have_count(0)


@pytest.mark.parametrize("width", [320, 390])
def test_mobile_search_result_and_detail_panels(browser, width):
    with browser.new_context(viewport={"width": width, "height": 844}, has_touch=True) as context:
        page = context.new_page()
        page.route("**/tile.openstreetmap.org/**", lambda route: route.abort())
        page.goto(MOCK_URL)
        assert page.evaluate("document.documentElement.scrollWidth === innerWidth")
        panels = page.get_by_role("navigation", name="Explorer panels")
        search = page.get_by_role("form", name="Place search filters")
        results = page.get_by_role("region", name="Search results")
        expect(search).not_to_be_visible()
        expect(results.get_by_text("Places (9)", exact=True)).to_be_visible()
        panels.get_by_role("button", name="Filters").click()
        search.get_by_label("Search keyword").fill("King Noodle House")
        search.get_by_role("button", name="Search", exact=True).click()
        expect(results.get_by_text("Places (1)", exact=True)).to_be_visible()
        result = results.get_by_role("button", name=re.compile("King Noodle House"))
        result.click()
        details = panels.get_by_role("button", name="Details")
        expect(details).to_have_attribute("aria-pressed", "true")
        expect(page.get_by_role("region", name="Place detail")).to_contain_text("King Noodle House")
        expect(page.locator("#explorer-details")).to_be_focused()
