"""Offline place normalization, classification and validation regression tests."""

import hashlib
import json
from pathlib import Path

import pandas as pd
import pytest

from SeattleAsianLife.data_loader import load_places
from SeattleAsianLife.data_processing import (
    classify_place,
    clean_places,
    main,
    normalize_address,
    normalize_text,
)
from SeattleAsianLife.models import (
    PLACE_CATEGORIES,
    PLACES_COLUMNS,
    PLACES_DTYPES,
    PLACES_REQUIRED_RAW_COLUMNS,
    DataLoadError,
)

FIXTURES_DIR = Path(__file__).parent / "fixtures"


def test_normalize_text_trims_and_collapses_whitespace():
    assert normalize_text("  H Mart\tSeattle\n") == "h mart seattle"


def test_normalize_text_handles_none():
    assert normalize_text(None) == ""


def test_normalize_address_normalizes_case_spacing_and_punctuation():
    assert normalize_address("  123 Main St., Apt. 5 ") == "123 main st apt 5"


def test_normalize_address_handles_none():
    assert normalize_address(None) == ""


def test_clean_places_normalizes_and_flags_duplicate():
    raw_df, _ = load_places(FIXTURES_DIR / "sample_places_raw.csv")

    clean_df, review_df = clean_places(raw_df)

    assert list(clean_df.columns) == list(PLACES_COLUMNS)
    assert len(clean_df) == 7
    assert clean_df["place_id"].is_unique
    assert clean_df["category"].isin(PLACE_CATEGORIES).all()
    assert clean_df.loc[0, "name"] == "synthetic: u-district noodle house"
    assert (
        review_df["review_reason"]
        .astype("string")
        .str.contains("duplicate_source_id", na=False)
        .sum()
        == 1
    )


def test_clean_places_keeps_missing_coordinates_and_flags_them():
    raw_df, _ = load_places(FIXTURES_DIR / "sample_places_raw.csv")

    clean_df, review_df = clean_places(raw_df)

    pavilion = clean_df.loc[clean_df["source_id"] == "osm:node/900004"].iloc[0]
    assert pd.isna(pavilion["latitude"])
    assert pd.isna(pavilion["longitude"])

    pavilion_review = review_df.loc[review_df["source_id"] == "osm:node/900004"].iloc[0]
    assert "missing_coordinates" in pavilion_review["review_reason"]


def test_clean_places_flags_and_excludes_invalid_coordinates():
    raw_df, _ = load_places(FIXTURES_DIR / "sample_places_raw.csv")
    invalid_df = raw_df.iloc[[0]].astype(object).copy()
    invalid_df.loc[invalid_df.index[0], "latitude"] = 95.0

    clean_df, review_df = clean_places(invalid_df)

    assert clean_df.empty
    assert "invalid_coordinates" in review_df.iloc[0]["review_reason"]


def test_clean_places_preserves_missing_price():
    raw_df, _ = load_places(FIXTURES_DIR / "sample_places_raw.csv")

    clean_df, _ = clean_places(raw_df)

    cafe = clean_df.loc[clean_df["source_id"] == "osm:node/900002"].iloc[0]
    assert pd.isna(cafe["price"])


@pytest.fixture
def place_row():
    return {
        "name": "Synthetic Cafe",
        "category": "cafe",
        "source": "OpenStreetMap",
        "source_id": "osm:node/0007",
        "cuisine": "japanese",
        "address": "123 Main St.",
        "city": "Seattle",
        "zip_code": "00123",
        "latitude": 47.6,
        "longitude": -122.3,
    }


def test_clean_places_matches_shared_fixture_and_expected_ids():
    raw, _ = load_places(FIXTURES_DIR / "sample_places_raw.csv")
    actual, review = clean_places(raw)
    expected = pd.read_csv(FIXTURES_DIR / "sample_places_clean.csv", dtype=PLACES_DTYPES)
    for column in ("name", "cuisine", "city"):
        expected[column] = (
            expected[column]
            .map(lambda value: pd.NA if pd.isna(value) else normalize_text(value))
            .astype("string")
        )
    expected["address"] = expected["address"].map(normalize_address).astype("string")
    pd.testing.assert_frame_equal(actual, expected)
    assert len(review) == 2
    assert actual["price"].isna().sum() == 3
    selected = json.loads((FIXTURES_DIR / "expected_outputs.json").read_text())
    eligible = actual.loc[(actual["cuisine"] == "chinese") & (actual["price"] <= 20)]
    assert (
        list(eligible["place_id"])
        == selected["search_places_chinese_under_20"]["expected_result"]["place_ids"]
    )


@pytest.mark.parametrize("value", [None, pd.NA, float("nan"), pd.NaT, " \n\t"])
def test_normalizers_handle_all_missing_scalars(value):
    assert normalize_text(value) == ""
    assert normalize_address(value) == ""


def test_normalizers_handle_unicode_and_keep_unit_distinctions():
    assert normalize_text("  ＣＡＦÉ\u00a0Straße  ") == "café strasse"
    assert normalize_address(" １２３ Main St., Unit #０５ ") == "123 main st unit #05"
    assert normalize_address("123 Main St., Unit 5") != normalize_address("123 Main St., Unit 6")


@pytest.mark.parametrize(
    "category,cuisine,expected",
    [
        (" Restaurant ", "CHINESE", "restaurant"),
        ("fast_food", "korean", "restaurant"),
        ("CAFÉ", "japanese", "cafe"),
        ("coffee_shop", "bubble_tea", "cafe"),
        ("supermarket", "asian", "grocery"),
        ("convenience", None, "grocery"),
        ("museum", None, "cultural"),
        ("arts_centre", None, "cultural"),
        ("other", "indian", "other"),
        ("restaurant", "italian; japanese", "restaurant"),
        ("restaurant", "italian", None),
        ("restaurant", "italian;coffee", None),
        ("cafe", "coffee_shop", "cafe"),
        ("retail", "asian", None),
        (None, None, None),
    ],
)
def test_destination_classification(category, cuisine, expected):
    assert classify_place(category, cuisine) == expected


@pytest.mark.parametrize(
    "category,cuisine,reason",
    [
        ("retail", "asian", "invalid_category"),
        ("restaurant", "italian", "non_asian_cuisine"),
    ],
)
def test_clean_places_reports_out_of_scope_rows(place_row, category, cuisine, reason):
    raw = pd.DataFrame([{**place_row, "category": category, "cuisine": cuisine}])
    clean, review = clean_places(raw)
    assert clean.empty
    assert reason in review.iloc[0]["review_reason"]


@pytest.mark.parametrize("column", PLACES_REQUIRED_RAW_COLUMNS)
@pytest.mark.parametrize("value", [None, pd.NA, "", " \t "])
def test_missing_required_values_are_reported(place_row, column, value):
    raw = pd.DataFrame([{**place_row, column: value}])
    clean, review = clean_places(raw)
    assert clean.empty
    assert f"missing_required:{column}" in review.iloc[0]["review_reason"]


@pytest.mark.parametrize(
    "column,value,reason",
    [
        ("latitude", 90.1, "invalid_coordinates"),
        ("longitude", -180.1, "invalid_coordinates"),
        ("latitude", "bad", "invalid_latitude"),
        ("longitude", float("inf"), "invalid_longitude"),
        ("latitude", True, "invalid_latitude"),
        ("price", False, "invalid_price"),
        ("price", -0.1, "invalid_price"),
        ("price", "free?", "invalid_price"),
        ("price", "NaN", "invalid_price"),
        ("price", float("inf"), "invalid_price"),
        ("price", "1e999", "invalid_price"),
    ],
)
def test_numeric_validation_reports_original_rows(place_row, column, value, reason):
    raw = pd.DataFrame([{**place_row, column: value}])
    before = raw.copy(deep=True)
    clean, review = clean_places(raw)
    assert clean.empty
    assert reason in review.iloc[0]["review_reason"]
    pd.testing.assert_frame_equal(review.drop(columns="review_reason"), before, check_dtype=False)
    pd.testing.assert_frame_equal(raw, before)


def test_invalid_coordinate_is_rejected_even_when_other_coordinate_missing(place_row):
    raw = pd.DataFrame([{**place_row, "latitude": 95, "longitude": None}])
    clean, review = clean_places(raw)
    assert clean.empty
    assert "invalid_coordinates" in review.iloc[0]["review_reason"]


@pytest.mark.parametrize("latitude,longitude", [(-90, 180), (90, -180), (0, 0)])
def test_coordinate_boundaries_and_zero_price_are_valid(place_row, latitude, longitude):
    raw = pd.DataFrame([{**place_row, "latitude": latitude, "longitude": longitude, "price": 0}])
    clean, review = clean_places(raw)
    assert len(clean) == 1 and review.empty
    assert clean.loc[0, "price"] == 0


@pytest.mark.parametrize("missing_field", ["latitude", "longitude", "price", "cuisine", "website"])
def test_optional_missing_values_are_never_fabricated(place_row, missing_field):
    place_row.pop(missing_field, None)
    clean, review = clean_places(pd.DataFrame([place_row]))
    assert len(clean) == 1
    assert pd.isna(clean.loc[0, missing_field])
    if missing_field in {"latitude", "longitude"}:
        assert "missing_coordinates" in review.iloc[0]["review_reason"]


def test_minimal_empty_and_all_invalid_tables_have_canonical_dtypes(place_row):
    inputs = [
        pd.DataFrame(columns=PLACES_REQUIRED_RAW_COLUMNS),
        pd.DataFrame([{**place_row, "category": "invalid"}]),
        pd.DataFrame([{key: place_row[key] for key in PLACES_REQUIRED_RAW_COLUMNS}]),
    ]
    for raw in inputs:
        clean, review = clean_places(raw)
        assert tuple(clean.columns) == PLACES_COLUMNS
        assert {column: str(dtype) for column, dtype in clean.dtypes.items()} == PLACES_DTYPES
        assert tuple(review.columns) == (*raw.columns, "review_reason")


def test_stable_ids_leading_zeros_and_input_preservation(place_row):
    raw = pd.DataFrame(
        [place_row, {**place_row, "source_id": "custom-0008", "address": "456 Main"}]
    )
    before = raw.copy(deep=True)
    clean, _ = clean_places(raw)
    reordered, _ = clean_places(raw.iloc[::-1])
    assert clean.loc[0, "place_id"] == "sal_osm_node_0007"
    assert clean.loc[0, "source_id"] == "osm:node/0007"
    assert clean.loc[0, "zip_code"] == "00123"
    pd.testing.assert_frame_equal(
        clean.sort_values("source_id").reset_index(drop=True),
        reordered.sort_values("source_id").reset_index(drop=True),
    )
    pd.testing.assert_frame_equal(raw, before)
    repeated, _ = clean_places(clean)
    pd.testing.assert_frame_equal(clean, repeated)


def test_duplicate_name_address_is_flagged_across_source_ids(place_row):
    raw = pd.DataFrame(
        [
            place_row,
            {
                **place_row,
                "source_id": "osm:way/0008",
                "name": " SYNTHETIC CAFE ",
                "address": "123 MAIN ST",
            },
        ]
    )
    clean, review = clean_places(raw)
    assert len(clean) == 1
    assert "duplicate_name_address" in review.iloc[0]["review_reason"]
    assert review.iloc[0]["source_id"] == "osm:way/0008"


def test_missing_addresses_and_different_units_are_not_deduplicated(place_row):
    rows = [
        {**place_row, "source_id": "A", "address": None},
        {**place_row, "source_id": "a", "address": None},
        {**place_row, "source_id": "B", "address": "123 Main Unit 5"},
        {**place_row, "source_id": "C", "address": "123 Main Unit 6"},
    ]
    clean, review = clean_places(pd.DataFrame(rows))
    assert len(clean) == 4 and review.empty


def test_existing_ids_are_preserved_and_conflicts_reported(place_row):
    raw = pd.DataFrame(
        [
            {**place_row, "place_id": "existing-0001"},
            {**place_row, "place_id": "existing-0001", "source_id": "other", "address": "456 Main"},
        ]
    )
    clean, review = clean_places(raw)
    assert clean.loc[0, "place_id"] == "existing-0001"
    assert len(clean) == 1 and "duplicate_place_id" in review.iloc[0]["review_reason"]


def test_invalid_first_duplicate_does_not_displace_valid_record(place_row):
    raw = pd.DataFrame([{**place_row, "latitude": "bad"}, place_row])
    clean, review = clean_places(raw)
    assert len(clean) == len(review) == 1
    assert clean.loc[0, "latitude"] == 47.6


def test_schema_failure_does_not_mutate_input(place_row):
    raw = pd.DataFrame([place_row]).drop(columns="name")
    before = raw.copy(deep=True)
    with pytest.raises(DataLoadError, match="name"):
        clean_places(raw)
    pd.testing.assert_frame_equal(raw, before)


@pytest.mark.parametrize("column,value", [("name", []), ("website", {}), ("name", False)])
def test_invalid_text_values_are_flagged(place_row, column, value):
    clean, review = clean_places(pd.DataFrame([{**place_row, column: value}]))
    assert clean.empty and len(review) == 1
    assert (
        f"invalid_{'required:' if column == 'name' else ''}{column}"
        in review.iloc[0]["review_reason"]
    )


def test_offline_cli_publishes_clean_review_and_validation_metadata(tmp_path):
    output = tmp_path / "processed"
    assert main([str(FIXTURES_DIR / "sample_places_raw.csv"), "--output-dir", str(output)]) == 0
    clean = pd.read_csv(output / "places_clean.csv", dtype=PLACES_DTYPES)
    review = pd.read_csv(output / "places_review.csv")
    report = json.loads((output / "places_metadata.json").read_text())
    assert len(clean) == report["clean_record_count"] == 7
    assert len(review) == report["flagged_record_count"] == 2
    assert report["source_metadata"]["record_count"] == 8
    assert report["missing_prices"] == 3
    assert report["missing_coordinates"] == 1


@pytest.mark.parametrize("failure", ["missing", "malformed", "schema", "invalid", "empty"])
def test_failed_import_preserves_all_validated_outputs(tmp_path, failure, capsys):
    output = tmp_path / "processed"
    fixture = FIXTURES_DIR / "sample_places_raw.csv"
    assert main([str(fixture), "--output-dir", str(output)]) == 0
    before = {path.name: path.read_bytes() for path in output.iterdir()}
    fixture_before = fixture.read_bytes()
    broken = tmp_path / "broken.csv"
    if failure == "malformed":
        broken.write_text('name,category\n"unfinished')
    elif failure == "schema":
        broken.write_text("name\nSynthetic\n")
    elif failure == "invalid":
        broken.write_text("name,category,source,source_id\nSynthetic,invalid,test,1\n")
    elif failure == "empty":
        broken.write_text(",".join(PLACES_REQUIRED_RAW_COLUMNS) + "\n")
    assert main([str(broken), "--output-dir", str(output)]) == 1
    assert "failed" in capsys.readouterr().err
    assert {path.name: path.read_bytes() for path in output.iterdir()} == before
    assert fixture.read_bytes() == fixture_before


def test_real_snapshot_provenance_bounds_and_reproducible_outputs():
    root = FIXTURES_DIR.parents[1]
    snapshot = root / "data/raw/places_seattle.json"
    manifest = json.loads((root / "data/raw/places_seattle.metadata.json").read_text())
    assert manifest["synthetic"] is False
    assert manifest["license"] == "ODbL-1.0"
    assert manifest["attribution"] == "© OpenStreetMap contributors"
    assert hashlib.sha256(snapshot.read_bytes()).hexdigest() == manifest["sha256"]
    raw, metadata = load_places(snapshot)
    assert len(raw) == metadata["record_count"] == manifest["record_count"] == 4
    assert sum(request["record_count"] for request in manifest["requests"]) == len(raw)
    assert len(manifest["requests"]) == 4
    assert manifest["requests"][-1]["record_count"] == 0
    west, south, east, north = manifest["bbox_west_south_east_north"]
    assert raw["latitude"].astype(float).between(south, north).all()
    assert raw["longitude"].astype(float).between(west, east).all()
    clean, review = clean_places(raw)
    expected_clean = pd.read_csv(root / "data/processed/places_clean.csv", dtype=PLACES_DTYPES)
    expected_review = pd.read_csv(root / "data/processed/places_review.csv", dtype="string")
    pd.testing.assert_frame_equal(clean, expected_clean)
    pd.testing.assert_frame_equal(review.astype("string"), expected_review)
    assert len(clean) == 3 and clean["price"].isna().all()
    assert len(review) == 1 and review.iloc[0]["review_reason"] == "invalid_category"
    assert not clean["name"].str.contains("synthetic", case=False).any()


def test_duplicate_columns_are_explicit_schema_errors(place_row):
    raw = pd.DataFrame([place_row])
    duplicated = pd.concat([raw, raw[["name"]]], axis=1)
    with pytest.raises(DataLoadError, match="unique"):
        clean_places(duplicated)
    with pytest.raises(DataLoadError, match="review_reason"):
        clean_places(raw.assign(review_reason="old reason"))
