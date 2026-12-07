"""Exercise local transportation adapters without live network access."""

import json
from pathlib import Path
from zipfile import ZipFile

import pandas as pd
import pytest

from SeattleAsianLife.models import FACILITIES_COLUMNS, FACILITIES_DTYPES, DataLoadError
from SeattleAsianLife.transportation_data import (
    clean_transportation_facilities,
    load_transportation_facilities,
    load_transportation_snapshot,
    resolve_manifest_snapshot,
)


@pytest.fixture
def feed(tmp_path):
    path = tmp_path / "sample.zip"
    with ZipFile(path, "w") as archive:
        archive.writestr(
            "stops.txt", "stop_id,stop_name,stop_lat,stop_lon,location_type,parent_station\n"
            "001,Station,47.65,-122.31,1,\n002,Platform,47.651,-122.311,0,001\n"
            "003,Platform,47.652,-122.312,0,001\n004,Bus Stop,47.66,-122.31,0,\n"
            "005,Unused Stop,47.67,-122.31,0,\n006,Invalid Bus,91,-122.31,0,\n",
        )
        archive.writestr(
            "routes.txt", "route_id,route_type,route_short_name\n"
            "044,3,044\n045,3,045\n01,0,1 Line\n02,0,2 Line\n",
        )
        archive.writestr("trips.txt", "route_id,trip_id\n044,b\n045,c\n01,l\n02,m\n")
        archive.writestr(
            "stop_times.txt", "trip_id,stop_id\nb,004\nb,004\nc,004\nb,006\nl,002\nl,003\nm,003\n",
        )
    return path


def test_gtfs_routes_station_hierarchy_and_invalid_coordinates(feed):
    bus, metadata = load_transportation_facilities(feed, "metro_gtfs")
    assert metadata["record_count"] == 2
    assert metadata["format"] == "gtfs"
    assert metadata["source"] == "King County Metro"
    clean, flagged = clean_transportation_facilities(bus)
    assert list(clean.columns) == list(FACILITIES_COLUMNS)
    assert clean.iloc[0]["source_id"] == "004"
    assert clean.iloc[0]["route_ids"] == "044;045"
    assert clean.iloc[0]["facility_type"] == "bus_stop"
    assert flagged.iloc[0]["source_id"] == "006"

    rail, _ = load_transportation_facilities(feed, "sound_transit_gtfs")
    station, = rail.to_dict("records")
    assert station["facility_type"] == "light_rail_station"
    assert station["source_id"] == "001" and station["name"] == "Station"
    assert station["route_ids"] == "01;02"
    assert float(station["latitude"]) == 47.65


def test_cleaning_dtypes_duplicates_and_input_preservation():
    path = Path(__file__).parent / "fixtures" / "sample_facilities.csv"
    raw, _ = load_transportation_facilities(path, "normalized_csv")
    rows = pd.concat([raw, raw.iloc[[0]], raw.iloc[[5]].assign(facility_id="incomplete")])
    before = rows.copy(deep=True)
    clean, flagged = clean_transportation_facilities(rows)
    assert len(clean) == 6
    assert flagged["review_reason"].tolist() == ["duplicate facility", "duplicate facility"]
    assert clean.iloc[0]["route_ids"] == "044;049;070"
    assert pd.isna(clean.iloc[0]["capacity"]) and pd.isna(clean.iloc[0]["parking_rate"])
    assert all(str(clean[col].dtype) == kind for col, kind in FACILITIES_DTYPES.items())
    pd.testing.assert_frame_equal(rows, before)


def _geojson(tmp_path, features):
    path = tmp_path / "seattle.geojson"
    path.write_text(json.dumps({"type": "FeatureCollection", "features": features}))
    return path


def _feature(properties, coordinates=(-122.31, 47.65), geometry="Point"):
    return {"type": "Feature", "properties": properties,
            "geometry": {"type": geometry, "coordinates": coordinates}}


def test_gis_car_parking_preserves_static_metadata_and_flags_unknown_type(tmp_path):
    path = _geojson(tmp_path, [
        _feature({"OBJECTID": 1, "FAC_TYPE": "GARAGE", "DEA_FACILITY_NAME": " Garage ",
                  "DEA_STALLS": 80, "RTE_1HR": "$2.00", "HRS_SUN": "09:00–17:00",
                  "VACANT": 9}),
        _feature({"OBJECTID": 2, "FAC_TYPE": "SURFACE LOT", "FAC_NAME": "Lot"}),
        _feature({"OBJECTID": 3, "FAC_TYPE": None, "FAC_NAME": "Unclassified"}),
    ])
    raw, _ = load_transportation_facilities(path, "seattle_offstreet")
    clean, flagged = clean_transportation_facilities(raw)
    assert clean["facility_type"].tolist() == ["parking_garage", "car_parking_lot"]
    assert clean.iloc[0]["capacity"] == 80
    assert clean.iloc[0]["parking_rate"] == "1 hour: $2.00"
    assert clean.iloc[0]["operating_hours"] == "Sun: 09:00–17:00"
    assert pd.isna(clean.iloc[1]["parking_rate"])
    assert flagged["source_id"].tolist() == ["3"]


def test_offstreet_deduplication_zero_stalls_and_operator_fallback(tmp_path):
    path = _geojson(tmp_path, [
        _feature({
            "OBJECTID": 10, "FAC_TYPE": "PARKING GARAGE", "OP_NAME": "Operator Garage",
            "DEA_STALLS": 50, "OUTOFSERV": "N",
        }),
        _feature({
            "OBJECTID": 11, "FAC_TYPE": "SURFACE_LOT", "FAC_NAME": "Surface Lot",
            "DEA_STALLS": 20,
        }, coordinates=(-122.311, 47.651)),
        _feature({
            "OBJECTID": 12, "FAC_TYPE": "GARAGE", "FAC_NAME": "Closed Garage",
            "OUTOFSERV": "Y",
        }, coordinates=(-122.312, 47.652)),
        _feature({
            "OBJECTID": 13, "FAC_TYPE": None, "DEA_FACILITY_NAME": "Valid Unclassified Lot",
            "DEA_FACILITY_ADDRESS": "4315 15TH AVE NE, SEATTLE, WA 98105", "DEA_STALLS": 95,
        }, coordinates=(-122.3124, 47.6592)),
        _feature({
            "OBJECTID": 14, "FAC_TYPE": None, "DEA_FACILITY_NAME": "Valid Unclassified Lot",
            "DEA_FACILITY_ADDRESS": "4315 15TH AVE NE, SEATTLE, WA 98105", "DEA_STALLS": 95,
        }, coordinates=(-122.3124, 47.6592)),
        _feature({
            "OBJECTID": 15, "FAC_TYPE": None, "DEA_FACILITY_NAME": "Office Suite License",
            "DEA_FACILITY_ADDRESS": "605 1ST AVE # 600, SEATTLE, WA 98104", "DEA_STALLS": 0,
        }, coordinates=(-122.334, 47.602)),
    ])
    raw, _ = load_transportation_facilities(path, "seattle_offstreet")
    assert len(raw) == 5  # OUTOFSERV='Y' excluded
    clean, review = clean_transportation_facilities(raw)
    assert clean["facility_type"].tolist() == ["parking_garage", "car_parking_lot"]
    assert clean["name"].tolist() == ["Operator Garage", "Surface Lot"]
    assert dict(zip(review["source_id"], review["review_reason"])) == {
        "13": "unknown facility type",
        "14": "duplicate facility",
        "15": "zero capacity non-facility",
    }


@pytest.mark.parametrize("unknown_first", [True, False])
def test_unclassified_offstreet_record_does_not_hide_classified_duplicate(tmp_path, unknown_first):
    shared = {
        "FAC_NAME": "Pine Garage", "DEA_FACILITY_ADDRESS": "123 Pine St", "DEA_STALLS": 25,
    }
    unknown = _feature({**shared, "OBJECTID": 1, "FAC_TYPE": None})
    garage = _feature({**shared, "OBJECTID": 2, "FAC_TYPE": "GARAGE"})
    duplicate = _feature({**shared, "OBJECTID": 3, "FAC_TYPE": "GARAGE"})
    records = [unknown, garage] if unknown_first else [garage, unknown]
    raw, _ = load_transportation_facilities(
        _geojson(tmp_path, [*records, duplicate]), "seattle_offstreet",
    )

    clean, review = clean_transportation_facilities(raw)
    assert clean["source_id"].tolist() == ["2"]
    assert clean["facility_type"].tolist() == ["parking_garage"]
    assert dict(zip(review["source_id"], review["review_reason"])) == {
        "1": "unknown facility type",
        "3": "duplicate facility",
    }


def test_street_midpoint_and_no_parking_filter(tmp_path):
    path = _geojson(tmp_path, [
        _feature({"OBJECTID": 1, "UNITDESC": "First Ave", "PARKING_CATEGORY": "Paid Parking",
                  "RPZ_ZONE": "05", "PEAK_HOUR": "No parking 4–6 PM"},
                 [(-122.31, 47.65), (-122.31, 47.651), (-122.31, 47.654)], "LineString"),
        _feature({"OBJECTID": 2, "PARKING_CATEGORY": "No Parking Allowed"},
                 [(-122.31, 47.65), (-122.31, 47.651)], "LineString"),
    ])
    raw, _ = load_transportation_facilities(path, "seattle_street")
    clean, flagged = clean_transportation_facilities(raw)
    assert flagged.empty and len(clean) == 1
    assert clean.iloc[0]["latitude"] == pytest.approx(47.652, abs=1e-8)
    assert clean.iloc[0]["longitude"] == -122.31
    assert clean.iloc[0]["facility_type"] == "street_parking"
    assert "RPZ 05" in clean.iloc[0]["restrictions"]
    assert pd.isna(clean.iloc[0]["parking_rate"])


def test_official_bike_and_osm_fallback(tmp_path):
    path = _geojson(tmp_path, [
        _feature({"OBJECTID": 1, "UNITID": "BKR-001", "CURRENT_STATUS": "INSVC",
                  "UNITDESC": "First Ave", "RACK_CAPACITY": "2"}),
        _feature({"OBJECTID": 2, "CURRENT_STATUS": "PLANNED", "RACK_CAPACITY": 4}),
    ])
    raw, _ = load_transportation_facilities(path, "seattle_bike")
    clean, _ = clean_transportation_facilities(raw)
    assert clean["source_id"].tolist() == ["BKR-001"]
    assert clean["capacity"].tolist() == [2]

    path = tmp_path / "osm.json"
    path.write_text(json.dumps({"elements": [
        {"type": "way", "id": 8, "center": {"lat": 47.65, "lon": -122.31},
         "tags": {"amenity": "bicycle_parking", "capacity": "10"}},
        {"type": "node", "id": 8, "lat": 47.65, "lon": -122.31,
         "tags": {"amenity": "bicycle_parking", "access": "private"}},
    ]}))
    raw, metadata = load_transportation_facilities(path, "osm_bike")
    clean, _ = clean_transportation_facilities(raw)
    assert metadata["license"] == "ODbL 1.0"
    assert clean["source_id"].tolist() == ["way/8"]
    assert clean["capacity"].tolist() == [10]


def test_bad_inputs_raise_data_load_error(tmp_path):
    with pytest.raises(DataLoadError):
        load_transportation_facilities(tmp_path / "missing.zip", "metro_gtfs")
    with pytest.raises(DataLoadError):
        load_transportation_facilities(tmp_path / "missing", "other")
    with pytest.raises(DataLoadError):
        clean_transportation_facilities(pd.DataFrame({"latitude": [3]}))
    malformed = tmp_path / "broken.geojson"
    malformed.write_text('{"error": {"message": "unavailable"}}')
    with pytest.raises(DataLoadError):
        load_transportation_facilities(malformed, "seattle_bike")


def test_acquisition_paginates_and_preserves_snapshot_on_partial_failure(tmp_path, monkeypatch):
    from urllib.parse import parse_qs, urlparse

    from examples import acquire_transportation as acquisition

    requests = []

    def get_page(url):
        query = parse_qs(urlparse(url).query)
        requests.append(query)
        second = query["where"] == ["OBJECTID > 1"]
        features = [_feature({
            "OBJECTID": 2 if second else 1, "UNITID": "B-2" if second else "B-1",
            "CURRENT_STATUS": "INSVC",
        })]
        return json.dumps({
            "type": "FeatureCollection", "properties": {"exceededTransferLimit": not second},
            "features": features,
        }).encode()

    monkeypatch.setattr(acquisition, "_get", get_page)
    manifest = acquisition.acquire_snapshot("seattle_bike", tmp_path)
    raw = tmp_path / manifest["file"]
    metadata = tmp_path / "seattle_bike.manifest.json"
    assert manifest["valid_count"] == 2
    assert raw.is_file() and raw.name != "seattle_bike.geojson"
    assert [request["where"] for request in requests] == [["1=1"], ["OBJECTID > 1"]]
    assert all(request["outSR"] == ["4326"] for request in requests)
    before = raw.read_bytes(), metadata.read_bytes()

    def fail_second_page(url):
        if "OBJECTID" in parse_qs(urlparse(url).query)["where"][0]:
            raise OSError("Source became unavailable")
        return get_page(url)

    monkeypatch.setattr(acquisition, "_get", fail_second_page)
    with pytest.raises(OSError, match="unavailable"):
        acquisition.acquire_snapshot("seattle_bike", tmp_path)
    assert (raw.read_bytes(), metadata.read_bytes()) == before


def test_atomic_versioned_snapshot_publication_and_failure_preservation(tmp_path, monkeypatch):
    from examples import acquire_transportation as acquisition

    def make_payload(oid: int, unit_id: str) -> bytes:
        return json.dumps({
            "type": "FeatureCollection",
            "features": [_feature({
                "OBJECTID": oid, "UNITID": unit_id, "CURRENT_STATUS": "INSVC",
            })],
        }).encode()

    monkeypatch.setattr(acquisition, "_get", lambda _url: make_payload(1, "B-1"))
    m1 = acquisition.acquire_snapshot("seattle_bike", tmp_path)
    manifest_path = tmp_path / "seattle_bike.manifest.json"
    v1_path, loaded_m1 = resolve_manifest_snapshot(manifest_path, verify_checksum=True)
    assert loaded_m1["version"] == m1["version"]

    # Validation failure preserves v1 snapshot and checksum.
    empty_payload = b'{"type": "FeatureCollection", "features": []}'
    monkeypatch.setattr(acquisition, "_get", lambda _url: empty_payload)
    with pytest.raises(DataLoadError):
        acquisition.acquire_snapshot("seattle_bike", tmp_path)
    raw_after_val, _ = load_transportation_snapshot(manifest_path, "seattle_bike")
    assert raw_after_val["source_id"].tolist() == ["B-1"]

    # Failure while writing staged dataset preserves v1 snapshot.
    monkeypatch.setattr(acquisition, "_get", lambda _url: make_payload(2, "B-2"))
    orig_write_bytes = Path.write_bytes

    def fail_write_bytes(self, data):
        if self.name.startswith("seattle_bike."):
            raise OSError("Simulated write error")
        return orig_write_bytes(self, data)

    monkeypatch.setattr(Path, "write_bytes", fail_write_bytes)
    with pytest.raises(OSError, match="Simulated write error"):
        acquisition.acquire_snapshot("seattle_bike", tmp_path)
    monkeypatch.undo()
    assert resolve_manifest_snapshot(manifest_path)[0] == v1_path

    # Failure during manifest replacement preserves v1 snapshot and checksum.
    monkeypatch.setattr(acquisition, "_get", lambda _url: make_payload(2, "B-2"))
    orig_replace = Path.replace

    def fail_manifest_replace(self, target):
        if target.name == "seattle_bike.manifest.json":
            raise OSError("Simulated manifest replace error")
        return orig_replace(self, target)

    monkeypatch.setattr(Path, "replace", fail_manifest_replace)
    with pytest.raises(OSError, match="Simulated manifest replace error"):
        acquisition.acquire_snapshot("seattle_bike", tmp_path)
    monkeypatch.undo()
    resolved_after_fail, m_after_fail = resolve_manifest_snapshot(
        manifest_path, verify_checksum=True,
    )
    assert resolved_after_fail == v1_path
    assert m_after_fail["sha256"] == m1["sha256"]

    # Successful v2 publication points to new immutable file while retaining v1 file.
    monkeypatch.setattr(acquisition, "_get", lambda _url: make_payload(2, "B-2"))
    m2 = acquisition.acquire_snapshot("seattle_bike", tmp_path)
    v2_path, _ = resolve_manifest_snapshot(manifest_path, verify_checksum=True)
    assert v2_path != v1_path
    assert v1_path.is_file() and v2_path.is_file()
    assert m2["sha256"] != m1["sha256"]
    v2_raw, _ = load_transportation_snapshot(manifest_path, "seattle_bike")
    assert v2_raw["source_id"].tolist() == ["B-2"]


def _gtfs_zip(tmp_path: Path, name: str, stops_csv: str, route_type: str = "3") -> Path:
    path = tmp_path / name
    with ZipFile(path, "w") as archive:
        archive.writestr("stops.txt", stops_csv)
        archive.writestr("routes.txt", f"route_id,route_type\n044,{route_type}\n")
        archive.writestr("trips.txt", "route_id,trip_id\n044,t1\n")
        archive.writestr("stop_times.txt", "trip_id,stop_id\nt1,001\nt1,002\n")
    return path


def test_gtfs_duplicate_missing_and_cross_source_stop_ids(tmp_path):
    # Identical duplicates are deduplicated deterministically; missing stop_id is quarantined.
    identical_feed = _gtfs_zip(
        tmp_path,
        "identical.zip",
        "stop_id,stop_name,stop_lat,stop_lon\n"
        "001,Stop One,47.65,-122.31\n"
        "001,Stop One,47.65,-122.31\n"
        ",Missing Id Stop,47.66,-122.32\n",
    )
    raw, _ = load_transportation_facilities(identical_feed, "metro_gtfs")
    clean, review = clean_transportation_facilities(raw)
    assert clean["source_id"].tolist() == ["001"]
    assert review["review_reason"].tolist() == ["missing facility identity"]

    # Conflicting duplicate stop_id raises DataLoadError instead of silently overwriting.
    conflict_feed = _gtfs_zip(
        tmp_path,
        "conflict.zip",
        "stop_id,stop_name,stop_lat,stop_lon\n"
        "001,Stop One,47.65,-122.31\n"
        "001,Stop Conflict,47.70,-122.35\n",
    )
    with pytest.raises(DataLoadError, match="Conflicting duplicate GTFS stop_id"):
        load_transportation_facilities(conflict_feed, "metro_gtfs")

    # Identical stop_id across independent GTFS feeds remain scoped by source.
    metro = _gtfs_zip(
        tmp_path, "metro.zip", "stop_id,stop_name,stop_lat,stop_lon\n001,Bus One,47.65,-122.31\n",
        route_type="3",
    )
    st = _gtfs_zip(
        tmp_path, "st.zip", "stop_id,stop_name,stop_lat,stop_lon\n001,Link One,47.66,-122.32\n",
        route_type="0",
    )
    raw_metro, _ = load_transportation_facilities(metro, "metro_gtfs")
    raw_st, _ = load_transportation_facilities(st, "sound_transit_gtfs")
    combined_clean, combined_review = clean_transportation_facilities(
        pd.concat([raw_metro, raw_st], ignore_index=True),
    )
    assert combined_review.empty
    assert sorted(combined_clean["facility_id"].tolist()) == [
        "metro_gtfs:001", "sound_transit_gtfs:001",
    ]


def test_gis_required_fields_and_valid_empty_or_inactive_datasets(tmp_path):
    # Missing CURRENT_STATUS in seattle_bike must raise DataLoadError rather than returning empty.
    missing_status = _geojson(tmp_path, [
        _feature({"OBJECTID": 1, "UNITID": "B-1"}),
    ])
    with pytest.raises(DataLoadError, match="CURRENT_STATUS"):
        load_transportation_facilities(missing_status, "seattle_bike")

    # Valid empty datasets return 0 rows cleanly.
    empty_geo = _geojson(tmp_path, [])
    raw_empty, meta_empty = load_transportation_facilities(empty_geo, "seattle_bike")
    assert raw_empty.empty and meta_empty["record_count"] == 0

    # Valid inactive bike records return 0 usable rows without error.
    inactive_geo = _geojson(tmp_path, [
        _feature({"OBJECTID": 1, "UNITID": "B-1", "CURRENT_STATUS": "PLANNED"}),
    ])
    raw_inactive, _ = load_transportation_facilities(inactive_geo, "seattle_bike")
    assert raw_inactive.empty

    # Missing required fields in other GIS sources also raise DataLoadError.
    missing_fac_type = _geojson(tmp_path, [_feature({"OBJECTID": 1, "FAC_NAME": "Garage"})])
    with pytest.raises(DataLoadError, match="FAC_TYPE"):
        load_transportation_facilities(missing_fac_type, "seattle_offstreet")

    missing_street_cat = _geojson(tmp_path, [_feature({"OBJECTID": 1, "UNITDESC": "Main St"})])
    with pytest.raises(DataLoadError, match="PARKING_CATEGORY"):
        load_transportation_facilities(missing_street_cat, "seattle_street")

    # Optional fields legitimately absent succeed cleanly.
    minimal_bike = _geojson(tmp_path, [_feature({"OBJECTID": 7, "CURRENT_STATUS": "INSVC"})])
    raw_min, _ = load_transportation_facilities(minimal_bike, "seattle_bike")
    clean_min, review_min = clean_transportation_facilities(raw_min)
    assert review_min.empty
    assert clean_min.iloc[0]["source_id"] == "7"
    assert pd.isna(clean_min.iloc[0]["capacity"])
