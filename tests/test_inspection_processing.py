import json
import os
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
import pytest

from SeattleAsianLife.inspection_processing import clean_inspections, load_inspections
from SeattleAsianLife.models import INSPECTIONS_COLUMNS, DataLoadError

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
