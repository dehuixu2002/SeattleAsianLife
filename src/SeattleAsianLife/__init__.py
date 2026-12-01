"""SeattleAsianLife: Searchable guide to Asian destinations in Seattle."""

from __future__ import annotations

from importlib.metadata import PackageNotFoundError, version

from SeattleAsianLife.models import (
    FACILITIES_COLUMNS,
    FACILITIES_REQUIRED_COLUMNS,
    FACILITY_TYPES,
    INSPECTIONS_COLUMNS,
    INSPECTIONS_REQUIRED_RAW_COLUMNS,
    KING_COUNTY_RAW_COLUMNS,
    MATCH_STATUSES,
    MATCHES_COLUMNS,
    PLACE_CATEGORIES,
    PLACES_COLUMNS,
    PLACES_REQUIRED_RAW_COLUMNS,
    TRANSPORTATION_MODES,
    DataLoadError,
)

try:
    __version__ = version("seattle-asian-life")
except PackageNotFoundError:  # pragma: no cover - editable/uninstalled fallback
    __version__ = "0.0.0+unknown"

__all__ = [
    "DataLoadError",
    "FACILITIES_COLUMNS",
    "FACILITIES_REQUIRED_COLUMNS",
    "FACILITY_TYPES",
    "INSPECTIONS_COLUMNS",
    "INSPECTIONS_REQUIRED_RAW_COLUMNS",
    "KING_COUNTY_RAW_COLUMNS",
    "MATCHES_COLUMNS",
    "MATCH_STATUSES",
    "PLACES_COLUMNS",
    "PLACES_REQUIRED_RAW_COLUMNS",
    "PLACE_CATEGORIES",
    "TRANSPORTATION_MODES",
    "__version__",
]
