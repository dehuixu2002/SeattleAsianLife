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
    raw = tmp_path / "seattle_bike.geojson"
    metadata = tmp_path / "seattle_bike.manifest.json"
    assert manifest["valid_count"] == 2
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
