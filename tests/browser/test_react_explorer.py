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
        expect(page.get_by_text("Sample data for demonstration only.")).to_be_visible()
        expect(page.get_by_text("Inactive/error datasets", exact=False)).to_have_count(0)
        expect(page.get_by_label("Cuisine", exact=True)).not_to_be_visible()
        explorer = page.get_by_role("region", name="Seattle discovery map")
        expect(explorer.get_by_text("Map tiles unavailable.", exact=False)).to_be_visible()

        pick = explorer.get_by_role("button", name="Set starting point")
        pick.click()
        page.keyboard.press("Escape")
        expect(pick).to_be_focused()
        pick.click()
        explorer.locator(".sal-map-canvas").click(position={"x": 120, "y": 150})
        expect(explorer.get_by_role("button", name="Starting point", exact=True)).to_be_visible()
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
        expect(explorer.get_by_role("button", name=re.compile("Facility on map:"))).to_have_count(0)

        explorer.get_by_role("button", name="Getting there").click()
        metro_credit = explorer.get_by_role("link", name=re.compile("provided by permission"))
        expect(metro_credit).to_have_count(0)
        explorer.get_by_text("Map options", exact=True).click()
        candidate = explorer.get_by_role(
            "button", name=re.compile("Facility on map: .*Unclassified Parcel"),
        )
        expect(candidate).to_have_count(0)
        layer = explorer.get_by_label("Parking that needs verification")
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
        panels = page.get_by_role("navigation", name="Browse places")
        search = page.get_by_role("form", name="Place search filters")
        keyword = search.get_by_label("Search places")
        results = page.get_by_role("region", name="Search results")
        expect(keyword).to_be_in_viewport()
        expect(search.get_by_label("Cuisine", exact=True)).not_to_be_visible()
        details = panels.get_by_role("button", name="Place details")
        expect(details).to_be_disabled()
        expect(results.get_by_text("Places (9)", exact=True)).to_be_visible()
        keyword.fill("King Noodle House")
        search.get_by_role("button", name="Search", exact=True).click()
        expect(results.get_by_text("Places (1)", exact=True)).to_be_visible()
        result = results.get_by_role("button", name=re.compile("King Noodle House"))
        result.click()
        expect(details).to_have_attribute("aria-pressed", "true")
        expect(page.get_by_role("region", name="Place detail")).to_contain_text("King Noodle House")
        expect(page.locator("#explorer-details")).to_be_focused()


def test_location_permission_cancel_reset_and_late_callback(browser):
    with browser.new_context() as context:
        page = context.new_page()
        page.route("**/tile.openstreetmap.org/**", lambda route: route.abort())
        page.add_init_script("""
          window.geoRequests = [];
          navigator.geolocation.getCurrentPosition = (success, failure) => {
            window.geoRequests.push({success, failure});
          };
        """)
        page.goto(MOCK_URL)
        expect(page.get_by_text("Places (9)", exact=True)).to_be_visible()
        assert page.evaluate("window.geoRequests.length") == 0
        locate = page.get_by_role("button", name="Use my location")
        pin = page.get_by_role("button", name="Starting point", exact=True)
        coords = "{coords:{latitude:47.65,longitude:-122.31}}"
        locate.click()
        page.evaluate("window.geoRequests[0].failure()")
        expect(page.get_by_text("Location unavailable.", exact=False)).to_be_visible()
        expect(pin).to_have_count(0)
        locate.click()
        page.get_by_role("button", name="Cancel location").click()
        page.evaluate(f"window.geoRequests[1].success({coords})")
        expect(pin).to_have_count(0)
        locate.click()
        page.evaluate(f"window.geoRequests[2].success({coords})")
        expect(pin).to_be_visible()
        page.get_by_text("More filters", exact=False).click()
        clear = page.get_by_role("button", name="Clear filters")
        clear.click()
        expect(pin).to_have_count(0)
        locate.click()
        clear.click()
        expect(locate).to_be_visible()
        page.evaluate(f"window.geoRequests[3].success({coords})")
        page.get_by_label("Search places", exact=True).fill("King Noodle House")
        page.get_by_role("button", name="Search", exact=True).click()
        expect(page.get_by_text("Places (1)", exact=True)).to_be_visible()
        expect(pin).to_have_count(0)
