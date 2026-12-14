"""Unit tests for safe structured menu-price extraction and verification."""

from __future__ import annotations

import json

import pytest

from SeattleAsianLife.menu_pricing import (
    extract_menu_prices_from_html,
    parse_price_range_estimate,
    validate_public_website_url,
)


def test_validate_public_website_url_blocks_loopback_and_private_hosts() -> None:
    assert validate_public_website_url("https://example.org/menu") == "https://example.org/menu"
    for bad in (
        "ftp://example.org",
        "http://localhost:8000/menu",
        "http://127.0.0.1/menu",
        "http://169.254.169.254/latest/meta-data",
        "https://10.0.0.5/internal",
    ):
        with pytest.raises(ValueError):
            validate_public_website_url(bad)


def test_parse_price_range_estimate_handles_tiers_and_bounds() -> None:
    assert parse_price_range_estimate("$$") is None
    assert parse_price_range_estimate("$14 - $22") == 18.0
    assert parse_price_range_estimate("FREE") is None
    assert parse_price_range_estimate("$9999") is None


def test_extract_menu_prices_from_html_parses_jsonld_items_and_fallback_range() -> None:
    html_items = f"""
    <html><head>
      <script type="application/ld+json">{{bad json}}</script>
      <script type="application/ld+json">
        {json.dumps({
            "@context": "https://schema.org",
            "@type": "Restaurant",
            "name": "Example Pho",
            "hasMenu": {
                "@type": "Menu",
                "hasMenuSection": {
                    "@type": "MenuSection",
                    "hasMenuItem": [
                        {"@type": "MenuItem", "name": "Pho Tai",
                         "offers": {"@type": "Offer", "price": "16.50"}},
                        {"@type": "MenuItem", "name": "Banh Mi",
                         "offers": {"@type": "Offer", "price": 11.00}},
                        {"@type": "MenuItem", "name": "Spring Rolls",
                         "offers": {"@type": "Offer", "price": 8.50}},
                        {"@type": "MenuItem", "name": "Bogus Fee",
                         "offers": {"@type": "Offer", "price": 999.0}},
                    ],
                },
            },
        })}
      </script>
    </head></html>
    """
    prop = extract_menu_prices_from_html(
        html_items,
        source_url="https://examplepho.example/menu",
        fetched_at="2026-12-14T00:00:00Z",
    )
    assert prop.status == "proposed"
    assert prop.extraction_method == "jsonld_menu_items"
    assert prop.representative_price == 11.0
    assert prop.price_min == 8.5
    assert prop.price_max == 16.5
    assert len(prop.sample_items) == 3
    assert prop.to_dict()["extracted_at"] == "2026-12-14T00:00:00Z"

    html_range = """
    <script type="application/ld+json">
      {"@type": "Restaurant", "name": "Range Sushi", "priceRange": "$40-$44"}
    </script>
    """
    prop_range = extract_menu_prices_from_html(
        html_range, source_url="https://rangesushi.example"
    )
    assert prop_range.status == "proposed"
    assert prop_range.extraction_method == "jsonld_price_range"
    assert prop_range.representative_price == 42.0

    empty_prop = extract_menu_prices_from_html(
        "<html><body>Menu PDF</body></html>", source_url="https://pdf.example"
    )
    assert empty_prop.status == "no_price_found"
    assert empty_prop.representative_price is None


def test_only_menu_items_with_plausible_usd_prices_are_proposed():
    html = """<script type="application/ld+json">[
        {"@type":"Product","name":"Shirt","offers":{"price":25}},
        {"@type":"MenuItem","name":"Coffee","offers":{"price":true}},
        {"@type":"MenuItem","name":"Tea","offers":{"price":20,"priceCurrency":"CAD"}}
    ]</script>"""
    assert extract_menu_prices_from_html(
        html, source_url="https://example.org",
    ).status == "no_price_found"
