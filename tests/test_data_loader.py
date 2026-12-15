"""Offline regression tests for shared readers and place snapshots."""

import json
from datetime import datetime
from pathlib import Path

import pandas as pd
import pytest

from SeattleAsianLife.data_loader import (
    load_places,
    read_csv_records,
    read_json_records,
)
from SeattleAsianLife.models import (
    KING_COUNTY_RAW_DTYPES,
    PLACES_DTYPES,
    PLACES_REQUIRED_RAW_COLUMNS,
    DataLoadError,
)

FIXTURES_DIR = Path(__file__).parent / "fixtures"


def test_read_csv_records_reads_place_fixture():
    df = read_csv_records(FIXTURES_DIR / "sample_places_raw.csv")

    assert len(df) == 8
    assert "name" in df.columns
    assert "source_id" in df.columns


def test_read_csv_records_preserves_leading_zero_strings(tmp_path):
    csv_path = tmp_path / "leading_zero.csv"
    csv_path.write_text(
        "zip_code,source_id\n02139,osm:node/0007\n",
        encoding="utf-8",
    )

    df = read_csv_records(
        csv_path,
        dtypes={"zip_code": "string", "source_id": "string"},
    )

    assert df.loc[0, "zip_code"] == "02139"
    assert df.loc[0, "source_id"] == "osm:node/0007"


def test_read_csv_records_missing_file_raises_error(tmp_path):
    with pytest.raises(DataLoadError):
        read_csv_records(tmp_path / "missing.csv")


def test_load_places_returns_data_and_metadata():
    df, metadata = load_places(FIXTURES_DIR / "sample_places_raw.csv")

    assert len(df) == 8
    assert metadata["source"] == "OpenStreetMap"
    assert metadata["format"] == "csv"
    assert metadata["record_count"] == 8
    assert metadata["retrieved_at"].endswith("+00:00")


def test_load_places_rejects_missing_required_columns(tmp_path):
    csv_path = tmp_path / "incomplete.csv"
    csv_path.write_text(
        "name,category\nNoodle House,restaurant\n",
        encoding="utf-8",
    )

    with pytest.raises(DataLoadError):
        load_places(csv_path)


def test_read_json_records_reads_list_of_objects(tmp_path):
    json_path = tmp_path / "places.json"
    json_path.write_text(
        '[{"name":"Test Cafe","source_id":"osm:node/0007"}]',
        encoding="utf-8",
    )

    df = read_json_records(json_path)

    assert len(df) == 1
    assert df.loc[0, "name"] == "Test Cafe"
    assert df.loc[0, "source_id"] == "osm:node/0007"


def test_read_json_records_rejects_malformed_json(tmp_path):
    json_path = tmp_path / "invalid.json"
    json_path.write_text("{not valid json", encoding="utf-8")

    with pytest.raises(DataLoadError):
        read_json_records(json_path)


def test_load_places_reads_json(tmp_path):
    csv_path = Path(__file__).parent / "fixtures" / "sample_places_raw.csv"
    raw_df = read_csv_records(csv_path, dtypes=PLACES_DTYPES)

    json_path = tmp_path / "places.json"
    json_path.write_text(
        raw_df.to_json(orient="records"),
        encoding="utf-8",
    )

    places, metadata = load_places(json_path)

    assert len(places) == len(raw_df)
    assert metadata["format"] == "json"


@pytest.mark.parametrize(
    "contents",
    [
        "",
        "a,a\n1,2\n",
        "a,\n1,2\n",
        "a,b\n1,2,3\n",
        "a,b\n1\n",
        'a,b\n"unterminated,2\n',
    ],
)
def test_csv_rejects_malformed_tables(tmp_path, contents):
    path = tmp_path / "invalid.csv"
    path.write_text(contents, encoding="utf-8")
    with pytest.raises(DataLoadError, match="Could not read CSV"):
        read_csv_records(path)


def test_csv_missing_cells_literal_na_bom_and_multiline_text(tmp_path):
    path = tmp_path / "records.csv"
    path.write_text(
        '\ufeffsource_id,zip_code,name,price\n0007,00123,"First\nSecond",\nNA,NA,,\n',
        encoding="utf-8",
        newline="",
    )
    frame = read_csv_records(path)
    assert frame.loc[0, "source_id"] == "0007"
    assert frame.loc[0, "zip_code"] == "00123"
    assert frame.loc[0, "name"] == "First\nSecond"
    assert frame.loc[1, "source_id"] == "NA"
    assert frame.loc[1, "zip_code"] == "NA"
    assert frame["price"].isna().all()
    assert all(str(dtype) == "string" for dtype in frame.dtypes)


def test_csv_explicit_dtypes_and_bad_conversions(tmp_path):
    path = tmp_path / "numeric.csv"
    path.write_text("source_id,price\n0007,12.5\n")
    frame = read_csv_records(path, {"price": "Float64", "unused": "string"})
    assert str(frame["price"].dtype) == "Float64"
    assert frame.loc[0, "price"] == 12.5
    assert frame.loc[0, "source_id"] == "0007"
    path.write_text("source_id,price\n0007,invalid\n")
    with pytest.raises(DataLoadError):
        read_csv_records(path, {"price": "Float64"})


@pytest.mark.parametrize(
    "reader,suffix", [(read_csv_records, ".csv"), (read_json_records, ".json")]
)
def test_readers_wrap_permission_and_decoding_errors(tmp_path, monkeypatch, reader, suffix):
    path = tmp_path / f"unreadable{suffix}"
    path.write_bytes(b"\xff\xfe")
    with pytest.raises(DataLoadError):
        reader(path)

    def denied(*args, **kwargs):
        raise PermissionError("access denied")

    monkeypatch.setattr(Path, "open", denied)
    with pytest.raises(DataLoadError, match="access denied"):
        reader(path)


@pytest.mark.parametrize("contents", ["{}", "null", "[1]", "[{} , null]", "[", '"text"'])
def test_json_rejects_invalid_shapes(tmp_path, contents):
    path = tmp_path / "invalid.json"
    path.write_text(contents)
    with pytest.raises(DataLoadError):
        read_json_records(path)


def test_json_missing_file_and_empty_array(tmp_path):
    path = tmp_path / "records.json"
    with pytest.raises(DataLoadError):
        read_json_records(path)
    path.write_text("[]")
    assert read_json_records(path).empty
    with pytest.raises(DataLoadError, match="missing required column"):
        load_places(path)


@pytest.mark.parametrize("suffix", ["csv", "json"])
@pytest.mark.parametrize("missing", PLACES_REQUIRED_RAW_COLUMNS)
def test_places_reject_each_missing_required_column(tmp_path, suffix, missing):
    row = {"name": "Synthetic", "category": "cafe", "source": "test", "source_id": "0007"}
    del row[missing]
    frame = pd.DataFrame([row])
    path = tmp_path / f"incomplete.{suffix}"
    if suffix == "csv":
        frame.to_csv(path, index=False)
    else:
        path.write_text(frame.to_json(orient="records"))
    with pytest.raises(DataLoadError, match=missing):
        load_places(path)


@pytest.mark.parametrize("suffix", ["csv", "json"])
def test_place_raw_ids_postal_codes_metadata_and_invalid_numeric_review(tmp_path, suffix):
    row = {
        "name": "Synthetic Cafe",
        "category": "cafe",
        "source": "OpenStreetMap",
        "source_id": "0007",
        "zip_code": "00123",
        "latitude": "bad",
        "price": None,
    }
    path = tmp_path / f"places.{suffix}"
    if suffix == "csv":
        pd.DataFrame([row]).to_csv(path, index=False)
    else:
        path.write_text(json.dumps([row]))
    frame, metadata = load_places(path)
    assert frame.loc[0, "source_id"] == "0007"
    assert frame.loc[0, "zip_code"] == "00123"
    assert frame.loc[0, "latitude"] == "bad"
    assert pd.isna(frame.loc[0, "price"])
    assert metadata["record_count"] == len(frame) == 1
    assert metadata["format"] == suffix
    assert metadata["source"] == "OpenStreetMap"
    assert metadata["license"] == "ODbL-1.0"
    assert metadata["attribution"] == "© OpenStreetMap contributors"
    assert datetime.fromisoformat(metadata["retrieved_at"]).utcoffset().total_seconds() == 0


def test_places_header_only_csv_and_unsupported_format(tmp_path):
    path = tmp_path / "empty.csv"
    path.write_text(",".join(PLACES_REQUIRED_RAW_COLUMNS) + "\n")
    frame, metadata = load_places(path)
    assert frame.empty and metadata["record_count"] == 0
    with pytest.raises(DataLoadError, match="Unsupported"):
        load_places(tmp_path / "places.txt")


def test_places_mixed_sources_metadata(tmp_path):
    path = tmp_path / "places.csv"
    path.write_text("name,category,source,source_id\nOne,cafe,B,0001\nTwo,cafe,A,0002\n")
    _, metadata = load_places(path)
    assert metadata["source"] == "A, B"
    assert "license" not in metadata


def test_nominatim_adapter_preserves_provenance_and_missing_values(tmp_path):
    path = tmp_path / "nominatim.json"
    path.write_text(
        json.dumps(
            [
                {
                    "name": "Synthetic Market",
                    "osm_type": "node",
                    "osm_id": "0007",
                    "type": "supermarket",
                    "lat": "47.6",
                    "lon": "-122.3",
                    "address": {"house_number": "0001", "road": "Main St", "postcode": "00123"},
                    "extratags": {"website": "https://example.invalid", "price": "1"},
                },
                {"name": "Synthetic Museum", "osm_type": "way", "osm_id": "0008", "type": "museum"},
            ]
        )
    )
    frame, metadata = load_places(path)
    assert frame.loc[0, "source_id"] == "osm:node/0007"
    assert frame.loc[0, "address"] == "0001 Main St"
    assert frame.loc[0, "zip_code"] == "00123"
    assert frame.loc[0, "website"] == "https://example.invalid"
    assert frame["price"].isna().all()
    assert frame["updated_at"].isna().all()
    assert pd.isna(frame.loc[1, "latitude"])
    assert metadata["source"] == "OpenStreetMap"


@pytest.mark.parametrize(
    "field,value",
    [
        ("address", []),
        ("extratags", "bad"),
        ("osm_type", []),
        ("osm_id", "invalid"),
    ],
)
def test_nominatim_adapter_rejects_bad_schema(tmp_path, field, value):
    row = {"name": "Synthetic", "osm_type": "node", "osm_id": "1", "type": "cafe"}
    row[field] = value
    path = tmp_path / "invalid.json"
    path.write_text(json.dumps([row]))
    with pytest.raises(DataLoadError):
        load_places(path)


def test_places_rejects_nested_canonical_values(tmp_path):
    path = tmp_path / "invalid.json"
    path.write_text(
        json.dumps(
            [
                {
                    "name": "Synthetic",
                    "category": "cafe",
                    "source": "test",
                    "source_id": {"id": 7},
                }
            ]
        )
    )
    with pytest.raises(DataLoadError, match="scalar"):
        load_places(path)


@pytest.mark.parametrize("value", ["NaN", "Infinity", "-Infinity"])
def test_json_rejects_nonstandard_numeric_constants(tmp_path, value):
    path = tmp_path / "invalid.json"
    path.write_text('[{"name":' + value + "}]")
    with pytest.raises(DataLoadError, match="Invalid JSON numeric constant"):
        read_json_records(path)


def test_shared_reader_supports_inspection_owner_dtypes():
    frame = read_csv_records(
        FIXTURES_DIR / "sample_inspections_raw.csv", dtypes=KING_COUNTY_RAW_DTYPES
    )
    assert len(frame) == 6
    assert frame.loc[0, "parcel_number"] == "0000000001"
    assert str(frame["business_id"].dtype) == "string"
    assert str(frame["inspection_score"].dtype) == "Float64"


@pytest.mark.parametrize("city_key", ["city", "town", "village", "municipality"])
def test_nominatim_address_variations_units_and_original_components(tmp_path, city_key):
    address = {
        "house_number": "0007",
        "pedestrian": "Main Walk",
        "unit": "005",
        city_key: "Synthetic City",
        "postcode": "00123",
    }
    path = tmp_path / "synthetic.json"
    path.write_text(
        json.dumps(
            [
                {
                    "osm_type": "node",
                    "osm_id": "7",
                    "type": "cafe",
                    "name": "SYNTHETIC Cafe",
                    "address": address,
                }
            ]
        )
    )
    raw, _ = load_places(path)
    assert raw.loc[0, "address"] == "0007 Main Walk unit 005"
    assert raw.loc[0, "city"] == "Synthetic City"
    assert raw.loc[0, "source_address"] == address
    assert raw.loc[0, "zip_code"] == "00123"


def test_snapshot_timestamp_io_failure_is_a_data_load_error(tmp_path, monkeypatch):
    path = tmp_path / "synthetic.csv"
    path.write_text("name,category,source,source_id\nSynthetic,cafe,test,7\n")
    original = Path.stat

    def failed_stat(target, *args, **kwargs):
        if target == path:
            raise PermissionError("synthetic timestamp failure")
        return original(target, *args, **kwargs)

    monkeypatch.setattr(Path, "stat", failed_stat)
    with pytest.raises(DataLoadError, match="timestamp") as caught:
        load_places(path)
    assert isinstance(caught.value.__cause__, PermissionError)
