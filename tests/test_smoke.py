"""Baseline smoke and contract tests for SeattleAsianLife pre-development setup."""

from pathlib import Path

import pandas as pd
import pytest

import SeattleAsianLife
from SeattleAsianLife import (
    FACILITIES_COLUMNS,
    FACILITIES_REQUIRED_COLUMNS,
    FACILITY_TYPES,
    INSPECTIONS_REQUIRED_RAW_COLUMNS,
    KING_COUNTY_RAW_COLUMNS,
    MATCH_STATUSES,
    MATCHES_COLUMNS,
    PLACES_COLUMNS,
    PLACES_REQUIRED_RAW_COLUMNS,
    DataLoadError,
)

FIXTURES_DIR = Path(__file__).parent / "fixtures"


def test_package_exports_and_version() -> None:
    """Verify the installed package imports cleanly and exposes a version string."""
    assert isinstance(SeattleAsianLife.__version__, str)
    assert len(SeattleAsianLife.__version__) > 0
    with pytest.raises(DataLoadError, match="missing column"):
        raise DataLoadError("missing column")


def test_raw_fixtures_satisfy_required_columns() -> None:
    """Verify synthetic raw CSV fixtures match the documented source contracts."""
    raw_places = pd.read_csv(FIXTURES_DIR / "sample_places_raw.csv")
    raw_inspections = pd.read_csv(FIXTURES_DIR / "sample_inspections_raw.csv")

    assert set(PLACES_REQUIRED_RAW_COLUMNS).issubset(raw_places.columns)
    assert tuple(raw_inspections.columns) == KING_COUNTY_RAW_COLUMNS
    assert set(INSPECTIONS_REQUIRED_RAW_COLUMNS).issubset(raw_inspections.columns)

    # Confirm multi-violation rows share one inspection_serial_num.
    serial_counts = raw_inspections["inspection_serial_num"].value_counts()
    assert (serial_counts > 1).any()


def test_clean_and_match_fixtures_satisfy_contracts() -> None:
    """Verify clean place and match fixtures preserve edge cases and valid statuses."""
    places_clean = pd.read_csv(FIXTURES_DIR / "sample_places_clean.csv")
    matches = pd.read_csv(FIXTURES_DIR / "sample_matches.csv")

    assert tuple(places_clean.columns) == PLACES_COLUMNS
    assert tuple(matches.columns) == MATCHES_COLUMNS

    # Missing price and missing coordinate cases must remain explicit nulls.
    assert places_clean["price"].isna().any()
    assert places_clean["latitude"].isna().any()

    # All three match statuses must be represented for parallel component tests.
    assert set(matches["match_status"]).issubset(set(MATCH_STATUSES))
    assert set(matches["match_status"]) == set(MATCH_STATUSES)


def test_transportation_facility_fixture_satisfies_contract() -> None:
    """Verify synthetic transportation fixture covers all six facility types and optional nulls."""
    facilities = pd.read_csv(FIXTURES_DIR / "sample_facilities.csv")

    assert tuple(facilities.columns) == FACILITIES_COLUMNS
    assert not facilities[list(FACILITIES_REQUIRED_COLUMNS)].isna().any().any()
    assert set(facilities["facility_type"]) == set(FACILITY_TYPES)
    # Optional rate/capacity columns must allow missing values without coercion.
    assert facilities["parking_rate"].isna().any()
    assert facilities["capacity"].isna().any()
