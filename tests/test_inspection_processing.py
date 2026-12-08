import csv
import json
import os
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
import pytest

from SeattleAsianLife.inspection_processing import clean_inspections, load_inspections
from SeattleAsianLife.models import (
    INSPECTIONS_COLUMNS,
    KING_COUNTY_RAW_COLUMNS,
    DataLoadError,
)

FIXTURES = Path(__file__).parent / "fixtures"


def test_load_and_clean_fixture_preserves_identifiers_and_groups_contract():
    raw, metadata = load_inspections(FIXTURES / "sample_inspections_raw.csv")
    clean, review = clean_inspections(raw)
    assert metadata["record_count"] == 6 and metadata["format"] == "csv"
    assert list(clean.columns) == list(INSPECTIONS_COLUMNS)
    assert clean.iloc[0].establishment_id == "PFE-SYN-1001"
    assert clean.iloc[0].zip_code == "98105"
    assert clean.iloc[0].inspection_date == pd.Timestamp("2026-08-14")
    assert review.empty


def test_json_loading_and_bad_source(tmp_path):
    source = tmp_path / "records.json"
    records = pd.read_csv(FIXTURES / "sample_inspections_raw.csv", dtype="string").to_dict(
        "records"
    )
    source.write_text(json.dumps(records))
    frame, metadata = load_inspections(source)
    assert len(frame) == 6 and metadata["format"] == "json"
    bad = tmp_path / "bad.json"
    bad.write_text("{}")
    with pytest.raises(DataLoadError):
        load_inspections(bad)
    with pytest.raises(DataLoadError):
        load_inspections(tmp_path / "missing.csv")


def test_retrieved_at_uses_local_file_mtime_in_utc_when_no_fetch_time_exists(tmp_path):
    source = tmp_path / "snapshot.csv"
    source.write_bytes((FIXTURES / "sample_inspections_raw.csv").read_bytes())
    timestamp = 1_700_000_000
    os.utime(source, (timestamp, timestamp))

    _, metadata = load_inspections(source)

    assert metadata["retrieved_at"] == datetime.fromtimestamp(timestamp, timezone.utc).isoformat()


def test_clean_flags_bad_dates_and_missing_identity_without_mutation():
    raw, _ = load_inspections(FIXTURES / "sample_inspections_raw.csv")
    raw.loc[0, "inspection_date"] = "not a date"
    before = raw.copy(deep=True)
    clean, review = clean_inspections(raw)
    assert len(clean) == 5
    assert "invalid inspection_date" in review.review_reason.tolist()
    pd.testing.assert_frame_equal(raw, before)


def test_clean_deduplicates_exact_rows_but_keeps_distinct_violations():
    raw, _ = load_inspections(FIXTURES / "sample_inspections_raw.csv")
    duplicated = pd.concat([raw.iloc[[0]], raw.iloc[[0]], raw.iloc[[1]]], ignore_index=True)
    clean, review = clean_inspections(duplicated)
    assert len(clean) == 2
    assert clean.inspection_serial_num.nunique() == 1
    assert clean.inspection_id.nunique() == 2
    assert review.review_reason.tolist() == ["duplicate inspection row"]


def test_clean_flags_malformed_optional_numeric_values():
    raw, _ = load_inspections(FIXTURES / "sample_inspections_raw.csv")
    raw["inspection_score"] = raw.inspection_score.astype("object")
    raw.loc[0, "inspection_score"] = "not-a-score"
    clean, review = clean_inspections(raw)
    assert len(clean) == 5
    assert "invalid numeric inspection value" in review.review_reason.tolist()


@pytest.mark.parametrize("suffix", [".csv", ".json", ".ndjson"])
def test_supported_formats_preserve_valid_rows_while_reviewing_bad_scores(tmp_path, suffix):
    records = []
    for index, (name, zip_code, score) in enumerate(
        [
            ("NA", 98105, 8),
            ("Missing ZIP Cafe", None, 8.0),
            ("Missing Score Cafe", "98105", None),
            ("Boolean Score Cafe", "98105", True),
            ("Malformed Score Cafe", "98105", "bad-score"),
            ("Non-finite Score Cafe", "98105", 1e999),
            ("NaN Score Cafe", "98105", float("nan")),
        ]
    ):
        records.append(
            {
                "name": name,
                "program_identifier": f"program-{index}",
                "inspection_date": "2026-01-01",
                "classification": "Restaurant",
                "address": f"{index} Pine St",
                "city": "Seattle",
                "zip_code": zip_code,
                "inspection_type": "Routine",
                "inspection_score": score,
                "inspection_result": "Satisfactory",
                "inspection_closed_business": False,
                "seating_range": None,
                "risk_category": "Low",
                "violation_type": "",
                "violation_description": "",
                "violation_points": 1,
                "grade": "A",
                "parcel_number": None,
                "business_id": f"est-{index}",
                "inspection_serial_num": f"serial-{index}",
            }
        )
    source = tmp_path / f"snapshot{suffix}"
    if suffix == ".csv":
        with source.open("w", newline="", encoding="utf-8") as handle:
            writer = csv.DictWriter(handle, fieldnames=KING_COUNTY_RAW_COLUMNS)
            writer.writeheader()
            writer.writerows(records)
    elif suffix == ".json":
        source.write_text(json.dumps(records), encoding="utf-8")
    else:
        source.write_text(
            "\n".join(json.dumps(record) for record in records) + "\n",
            encoding="utf-8",
        )

    raw, metadata = load_inspections(source)
    clean, review = clean_inspections(raw)

    assert metadata["record_count"] == 7
    expected_format = {".csv": "csv", ".json": "json", ".ndjson": "ndjson"}[suffix]
    assert metadata["format"] == expected_format
    assert clean.business_name.tolist() == [
        "NA",
        "Missing ZIP Cafe",
        "Missing Score Cafe",
    ]
    assert clean.loc[0, "zip_code"] == "98105"
    assert pd.isna(clean.loc[1, "zip_code"])
    assert clean.loc[0, "inspection_score"] == 8.0
    assert clean.loc[1, "inspection_score"] == 8.0
    assert pd.isna(clean.loc[2, "inspection_score"])
    assert len(review) == 4
    assert review.review_reason.tolist() == ["invalid numeric inspection value"] * 4


def test_csv_with_only_required_columns_keeps_omitted_optional_numeric_values(tmp_path):
    required = {
        "name": "Optional Fields Cafe",
        "inspection_date": "2026-01-01",
        "address": "123 Pine St",
        "inspection_result": "Satisfactory",
        "business_id": "optional-fields",
        "inspection_serial_num": "optional-serial",
    }
    source = tmp_path / "required-only.csv"
    with source.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(required))
        writer.writeheader()
        writer.writerow(required)

    raw, _ = load_inspections(source)
    clean, review = clean_inspections(raw)

    assert raw.loc[0, "inspection_score"] is pd.NA
    assert raw.loc[0, "violation_points"] is pd.NA
    assert len(clean) == 1
    assert pd.isna(clean.loc[0, "inspection_score"])
    assert pd.isna(clean.loc[0, "violation_points"])
    assert review.empty


def test_json_record_omitting_one_optional_numeric_field_stays_clean(tmp_path):
    required = {
        "name": "Optional Fields Cafe",
        "inspection_date": "2026-01-01",
        "address": "123 Pine St",
        "inspection_result": "Satisfactory",
        "business_id": "optional-fields",
        "inspection_serial_num": "optional-serial",
    }
    records = [
        {**required, "inspection_score": 8},
        {
            **required,
            "name": "Scored Cafe",
            "address": "125 Pine St",
            "business_id": "scored-cafe",
            "inspection_serial_num": "scored-serial",
            "inspection_score": 7,
            "violation_points": 3,
        },
    ]
    source = tmp_path / "partial-record.json"
    source.write_text(json.dumps(records), encoding="utf-8")

    raw, _ = load_inspections(source)
    clean, review = clean_inspections(raw)

    assert raw.loc[0, "violation_points"] is pd.NA
    assert len(clean) == 2
    assert pd.isna(clean.loc[0, "violation_points"])
    assert clean.loc[1, "violation_points"] == 3.0
    assert review.empty


def test_json_snapshot_missing_required_column_is_rejected_before_padding(tmp_path):
    record = {
        "name": "Missing Serial Cafe",
        "program_identifier": "program-missing-serial",
        "inspection_date": "2026-01-01",
        "classification": "Restaurant",
        "address": "123 Pine St",
        "city": "Seattle",
        "zip_code": "98105",
        "inspection_type": "Routine",
        "inspection_result": "Satisfactory",
        "business_id": "missing-serial",
        # inspection_serial_num is required, but absent from the whole snapshot.
    }
    source = tmp_path / "missing-required-column.json"
    source.write_text(json.dumps([record]), encoding="utf-8")

    with pytest.raises(DataLoadError):
        load_inspections(source)


def test_json_row_missing_required_value_is_reviewed_when_column_exists(tmp_path):
    first = {
        "name": "Missing Serial Cafe",
        "inspection_date": "2026-01-01",
        "address": "123 Pine St",
        "inspection_result": "Satisfactory",
        "business_id": "missing-serial",
        # This row omits the value, but another row supplies the required column.
    }
    second = {
        **first,
        "name": "Valid Serial Cafe",
        "address": "125 Pine St",
        "business_id": "valid-serial",
        "inspection_serial_num": "serial-2",
    }
    source = tmp_path / "row-missing-required-value.json"
    source.write_text(json.dumps([first, second]), encoding="utf-8")

    raw, _ = load_inspections(source)
    clean, review = clean_inspections(raw)

    assert len(clean) == 1
    assert clean.iloc[0].inspection_serial_num == "serial-2"
    assert len(review) == 1
    assert review.iloc[0].review_reason == "missing required field"
