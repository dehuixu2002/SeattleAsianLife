"""Final Project regression tests for complete atomic place snapshot publication."""

import json
from pathlib import Path

import pandas as pd
import pytest

from SeattleAsianLife.data_loader import load_places, read_csv_records
from SeattleAsianLife.data_processing import clean_places
from SeattleAsianLife.models import PLACES_DTYPES, DataLoadError
from SeattleAsianLife.place_snapshots import load_place_snapshot, publish_places, sha256_file


@pytest.fixture
def clean_dataset():
    raw = pd.DataFrame(
        [
            {
                "name": "Synthetic Cafe",
                "category": "cafe",
                "cuisine": "japanese",
                "source": "OpenStreetMap",
                "source_id": "osm:node/0007",
                "latitude": 47.65,
                "longitude": -122.31,
                "zip_code": "00123",
            }
        ]
    )
    return clean_places(raw)


@pytest.mark.parametrize("failure", ["manifest", "second_artifact"])
def test_partial_publication_failure_retains_previous_complete_dataset(
    tmp_path, monkeypatch, clean_dataset, failure
):
    clean, review = clean_dataset
    publish_places(tmp_path, clean, review, {"retrieved_at": "2020-01-01T00:00:00+00:00"})
    old_files = {path.name: path.read_bytes() for path in tmp_path.iterdir()}
    old, _ = load_place_snapshot(tmp_path / "places.manifest.json")
    original = Path.replace
    replaced = []

    def failing_replace(path, destination):
        destination = Path(destination)
        if destination.name == "places.manifest.json" or (
            failure == "second_artifact" and len(replaced) == 1
        ):
            raise OSError("injected publication failure")
        result = original(path, destination)
        replaced.append(destination)
        # A reader during publication must still see the entire previous version.
        observed, _ = load_place_snapshot(tmp_path / "places.manifest.json")
        pd.testing.assert_frame_equal(observed, old)
        return result

    monkeypatch.setattr(Path, "replace", failing_replace)
    changed = clean.assign(name="a different synthetic cafe")
    with pytest.raises(DataLoadError, match="publication failure"):
        publish_places(tmp_path, changed, review, {"retrieved_at": "2021-01-01T00:00:00+00:00"})
    assert {path.name: path.read_bytes() for path in tmp_path.iterdir()} == old_files
    observed, metadata = load_place_snapshot(tmp_path / "places.manifest.json")
    pd.testing.assert_frame_equal(observed, old)
    assert metadata["retrieved_at"].startswith("2020")


def test_all_artifacts_verified_and_prior_versions_retained(tmp_path, clean_dataset):
    clean, review = clean_dataset
    first = publish_places(tmp_path, clean, review, {"retrieved_at": "2020-01-01T00:00:00Z"})
    second = publish_places(tmp_path, clean, review, {"retrieved_at": "2021-01-01T00:00:00Z"})
    assert first["file"] != second["file"]
    assert (tmp_path / first["file"]).is_file()
    (tmp_path / second["artifacts"]["review"]["file"]).write_text("tampered")
    with pytest.raises(DataLoadError, match="Checksum mismatch"):
        load_place_snapshot(tmp_path / "places.manifest.json")


def test_sidecar_checksum_and_original_retrieval_time(tmp_path):
    source = tmp_path / "snapshot.csv"
    source.write_text("name,category,source,source_id\nSynthetic,cafe,test,0007\n")
    sidecar = source.with_suffix(".metadata.json")
    sidecar.write_text(
        json.dumps({"sha256": sha256_file(source), "retrieved_at": "2020-01-01T00:00:00+00:00"})
    )
    frame, metadata = load_places(source)
    assert metadata["retrieved_at"] == "2020-01-01T00:00:00+00:00"
    assert frame.attrs["loaded_at"] != metadata["retrieved_at"]
    source.write_text(source.read_text() + "Other,cafe,test,0008\n")
    with pytest.raises(DataLoadError, match="Checksum mismatch"):
        load_places(source)


@pytest.mark.parametrize(
    "field", [key for key, dtype in PLACES_DTYPES.items() if dtype == "string"]
)
@pytest.mark.parametrize("value", [True, False])
def test_json_booleans_stay_invalid_for_all_text_fields(tmp_path, field, value):
    row = {
        "name": "Synthetic Cafe",
        "category": "cafe",
        "cuisine": "japanese",
        "source": "test",
        "source_id": "0007",
        field: value,
    }
    path = tmp_path / "synthetic.json"
    path.write_text(json.dumps([row]))
    raw, _ = load_places(path)
    assert isinstance(raw.loc[0, field], bool)
    clean, review = clean_places(raw)
    assert clean.empty
    prefix = (
        "invalid_required:" if field in {"name", "category", "source", "source_id"} else "invalid_"
    )
    assert prefix + field in review.iloc[0]["review_reason"]


def test_integer_overflow_uses_shared_error_with_cause(tmp_path):
    path = tmp_path / "overflow.csv"
    path.write_text("capacity\n9223372036854775808\n")
    with pytest.raises(DataLoadError) as caught:
        read_csv_records(path, {"capacity": "Int64"})
    assert isinstance(caught.value.__cause__, OverflowError)


def test_opaque_manifest_paths_cannot_escape_directory(tmp_path, clean_dataset):
    clean, review = clean_dataset
    manifest = publish_places(tmp_path, clean, review, {})
    manifest["artifacts"]["review"]["file"] = "../escape.csv"
    (tmp_path / "places.manifest.json").write_text(json.dumps(manifest))
    with pytest.raises(DataLoadError, match="manifest directory"):
        load_place_snapshot(tmp_path / "places.manifest.json")
