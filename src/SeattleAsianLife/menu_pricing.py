"""Structured menu-price extraction and conservative price snapshot enrichment."""

from __future__ import annotations

import ipaddress
import json
import math
import re
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from statistics import median
from typing import Any
from urllib.parse import urlsplit

MIN_MENU_PRICE_USD = 1.0
MAX_MENU_PRICE_USD = 250.0
_JSONLD_SCRIPT_RE = re.compile(
    r'<script[^>]+type=["\']application/ld\+json["\'][^>]*>(.*?)</script>',
    re.IGNORECASE | re.DOTALL,
)


@dataclass(frozen=True)
class MenuSampleItem:
    """Single extracted menu dish and proposed price sample."""

    name: str
    price: float


@dataclass(frozen=True)
class MenuPriceProposal:
    """Auditable menu-price enrichment candidate derived from a public restaurant page."""

    source_url: str
    status: str
    representative_price: float | None
    price_min: float | None
    price_max: float | None
    extraction_method: str
    sample_items: list[MenuSampleItem]
    extracted_at: str
    note: str | None = None

    def to_dict(self) -> dict[str, Any]:
        """Serialize the menu-price proposal into a JSON-compatible dictionary."""
        return asdict(self)


def validate_public_website_url(url: str) -> str:
    """Validate that a candidate restaurant website URL targets a public HTTP(S) host.

    Args:
        url: Candidate external restaurant website URL.

    Returns:
        Source label for offline parsing. No DNS lookup or request is made.

    Raises:
        ValueError: When the scheme is invalid or a literal IP is private.
    """
    cleaned = url.strip()
    parsed = urlsplit(cleaned)
    if parsed.scheme not in ("http", "https") or not parsed.netloc or not parsed.hostname:
        raise ValueError("Website URL must use http or https with a valid hostname.")
    if parsed.username is not None or any(c.isspace() for c in cleaned):
        raise ValueError("Unexpected credentials or whitespace in URL")
    host = parsed.hostname.casefold().rstrip(".")
    if host == "localhost" or host.endswith(".local"):
        raise ValueError("Localhost website URLs are disallowed.")
    try:
        addr = ipaddress.ip_address(host)
    except ValueError:
        return cleaned
    if addr.is_private or addr.is_loopback or addr.is_link_local or addr.is_reserved:
        raise ValueError("Private or loopback IP website URLs are disallowed.")
    return cleaned


def parse_price_range_estimate(price_range: str) -> float | None:
    """Convert schema.org `priceRange` numeric ranges such as `$12-$20` into USD floats.

    Args:
        price_range: Raw schema.org `priceRange` value.

    Returns:
        Estimated USD price within `[MIN_MENU_PRICE_USD, MAX_MENU_PRICE_USD]`, or None.
    """
    cleaned = price_range.strip()
    match = re.fullmatch(r"\$(\d+(?:\.\d{1,2})?)\s*[-–]\s*\$?(\d+(?:\.\d{1,2})?)", cleaned)
    if not match:
        return None
    low, high = map(float, match.groups())
    if MIN_MENU_PRICE_USD <= low <= high <= MAX_MENU_PRICE_USD:
        return round((low + high) / 2, 2)
    return None


def _walk_jsonld(node: Any, items: list[MenuSampleItem], ranges: list[float]) -> None:
    if isinstance(node, list):
        for elem in node:
            _walk_jsonld(elem, items, ranges)
        return
    if not isinstance(node, dict):
        return

    node_type = str(node.get("@type", "")).casefold()
    if isinstance(node.get("priceRange"), str):
        est = parse_price_range_estimate(node["priceRange"])
        if est is not None:
            ranges.append(est)

    if node_type == "menuitem" and isinstance(node.get("name"), str):
        title = str(node.get("name", "")).strip()
        offers = node.get("offers")
        offer_list = offers if isinstance(offers, list) else [offers]
        for offer in offer_list:
            if not isinstance(offer, dict):
                continue
            raw_price = offer.get("price")
            if offer.get("priceCurrency", "USD") != "USD" or isinstance(raw_price, bool):
                continue
            try:
                price_val = float(raw_price)
            except (TypeError, ValueError, OverflowError):
                continue
            if (
                math.isfinite(price_val)
                and MIN_MENU_PRICE_USD <= price_val <= MAX_MENU_PRICE_USD
                and title
            ):
                items.append(MenuSampleItem(name=title, price=round(price_val, 2)))

    for key, value in node.items():
        if key != "@type":
            _walk_jsonld(value, items, ranges)


def extract_menu_prices_from_html(
    html: str,
    *,
    source_url: str,
    fetched_at: str | None = None,
) -> MenuPriceProposal:
    """Extract schema.org JSON-LD dish prices or `priceRange` metadata from HTML.

    Args:
        html: Raw HTML response body from an external restaurant website.
        source_url: Public HTTP(S) page URL where the HTML originated.
        fetched_at: Optional ISO-8601 UTC timestamp string; defaults to current UTC time.

    Returns:
        MenuPriceProposal containing extracted item samples, price bounds, and status.
    """
    safe_url = validate_public_website_url(source_url)
    timestamp = fetched_at or datetime.now(timezone.utc).isoformat()
    sample_items: list[MenuSampleItem] = []
    range_estimates: list[float] = []

    for block in _JSONLD_SCRIPT_RE.findall(html):
        stripped = block.strip()
        if not stripped:
            continue
        try:
            payload = json.loads(stripped)
        except ValueError:
            continue
        _walk_jsonld(payload, sample_items, range_estimates)

    deduped: dict[tuple[str, float], MenuSampleItem] = {}
    for item in sample_items:
        deduped.setdefault((item.name, item.price), item)
    unique_items = list(deduped.values())[:5]

    if unique_items:
        prices = [item.price for item in unique_items]
        rep = round(float(median(prices)), 2)
        return MenuPriceProposal(
            source_url=safe_url,
            status="proposed",
            representative_price=rep,
            price_min=min(prices),
            price_max=max(prices),
            extraction_method="jsonld_menu_items",
            sample_items=unique_items,
            extracted_at=timestamp,
        )

    if range_estimates:
        rep = round(float(median(range_estimates)), 2)
        return MenuPriceProposal(
            source_url=safe_url,
            status="proposed",
            representative_price=rep,
            price_min=min(range_estimates),
            price_max=max(range_estimates),
            extraction_method="jsonld_price_range",
            sample_items=[],
            extracted_at=timestamp,
        )

    return MenuPriceProposal(
        source_url=safe_url,
        status="no_price_found",
        representative_price=None,
        price_min=None,
        price_max=None,
        extraction_method="none",
        sample_items=[],
        extracted_at=timestamp,
        note="No valid schema.org MenuItem price or priceRange was found.",
    )
