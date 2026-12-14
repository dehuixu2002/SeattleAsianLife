"""Apply dated USD menu examples to an in-memory copy of the published places."""

from datetime import date
from decimal import Decimal
from math import isfinite
from urllib.parse import urlsplit

import pandas as pd

from SeattleAsianLife.models import DataLoadError

MAX_AGE_DAYS = 90
_TEXT = {"expected_name", "expected_address", "item", "reference_url", "verified_at"}


def _verified_date(entry: dict) -> date:
    if not isinstance(entry, dict) or entry.keys() != _TEXT | {"price_usd"}:
        raise ValueError("Unexpected menu evidence fields")
    if any(not isinstance(entry[k], str) or not entry[k].strip() for k in _TEXT):
        raise ValueError("Missing menu evidence")
    url = urlsplit(entry["reference_url"])
    if url.scheme != "https" or not url.hostname or url.username is not None:
        raise ValueError("Expected an HTTPS menu URL")
    price = entry["price_usd"]
    if (
        type(price) not in (float, int) or not isfinite(price) or price <= 0
        or Decimal(str(price)).as_tuple().exponent < -2
    ):
        raise ValueError("Expected a positive price in USD with at most two decimals")
    verified = date.fromisoformat(entry["verified_at"])
    if verified.isoformat() != entry["verified_at"]:
        raise ValueError("Expected an ISO menu verification date")
    return verified


def apply_menu_prices(
    places: pd.DataFrame, evidence: dict, *, today: date | None = None,
) -> pd.DataFrame:
    """Skip stale, future, ambiguous or changed branches and preserve source prices."""
    if not isinstance(evidence, dict):
        raise DataLoadError("Expected menu evidence keyed by place ID")
    if not evidence:
        return places
    today = today or date.today()
    result = places.copy()
    samples = {}
    unique = places.loc[~places.place_id.duplicated(keep=False)].set_index("place_id")
    prices = {}
    for key, entry in evidence.items():
        try:
            verified = _verified_date(entry)
        except (ValueError, OverflowError) as exc:
            raise DataLoadError(f"Invalid menu evidence for {key}: {exc}") from exc
        if key not in unique.index or not 0 <= (today - verified).days <= MAX_AGE_DAYS:
            continue
        row = unique.loc[key]
        if (
            pd.notna(row.price) or pd.isna(row["name"]) or pd.isna(row.address)
            or row["name"] != entry["expected_name"] or row.address != entry["expected_address"]
        ):
            continue
        prices[key] = entry["price_usd"]
        samples[key] = {k: entry[k] for k in ("item", "reference_url", "verified_at")}
    if samples:
        result["price"] = places.price.astype("Float64").fillna(places.place_id.map(prices))
        result["menu_sample"] = places.place_id.map(samples.get)
    return result
