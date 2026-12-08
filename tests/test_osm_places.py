"""Final Project offline OSM extraction tests using only generated synthetic PBFs."""

import io
import json
import xml.etree.ElementTree as ET

import osmium
import pytest
from shapely.geometry import Point, Polygon

from SeattleAsianLife import osm_places
from SeattleAsianLife.models import DataLoadError
from SeattleAsianLife.osm_places import ensure_pbf, extract_places
from SeattleAsianLife.place_snapshots import sha256_file


@pytest.fixture
def synthetic_pbf(tmp_path):
    root = ET.Element("osm", version="0.6", generator="SeattleAsianLife synthetic test")
    coordinates = {
        1: (-122.32, 47.60),
        2: (-122.30, 47.60),
        3: (-122.30, 47.62),
        4: (-122.32, 47.62),
        5: (-122.35, 47.63),
        6: (-122.33, 47.63),
        7: (-122.33, 47.65),
        8: (-122.35, 47.65),
        9: (-122.345, 47.635),
        10: (-122.335, 47.635),
        11: (-122.335, 47.645),
        12: (-122.345, 47.645),
        13: (-122.4, 47.5),
        14: (-122.2, 47.5),
        15: (-122.2, 47.75),
        16: (-122.4, 47.75),
        100: (-122.31, 47.61),
    }

    def element(kind, identifier, tags, **attributes):
        obj = ET.SubElement(
            root,
            kind,
            id=str(identifier),
            version="1",
            timestamp="2020-01-01T00:00:00Z",
            **attributes,
        )
        for key, value in tags.items():
            ET.SubElement(obj, "tag", k=key, v=value)
        return obj

    for identifier, (longitude, latitude) in coordinates.items():
        tags = (
            {
                "name": "SYNTHETIC boba cafe",
                "amenity": "cafe",
                "cuisine": "boba",
                "addr:housenumber": "0007",
                "addr:street": "Main Street",
                "addr:unit": "005",
            }
            if identifier == 100
            else {}
        )
        element("node", identifier, tags, lat=str(latitude), lon=str(longitude))
    for identifier, nodes, tags in [
        (
            20,
            [1, 2, 3, 4, 1],
            {"name": "SYNTHETIC restaurant", "amenity": "restaurant", "cuisine": "chinese"},
        ),
        (21, [5, 6, 7, 8, 5], {}),
        (22, [9, 10, 11, 12, 9], {}),
        (99, [13, 14, 15, 16, 13], {}),
    ]:
        way = element("way", identifier, tags)
        for node in nodes:
            ET.SubElement(way, "nd", ref=str(node))
    relation = element(
        "relation",
        30,
        {
            "name": "SYNTHETIC multipolygon cafe",
            "type": "multipolygon",
            "amenity": "cafe",
            "cuisine": "vietnamese",
        },
    )
    ET.SubElement(relation, "member", type="way", ref="21", role="outer")
    ET.SubElement(relation, "member", type="way", ref="22", role="inner")
    city = element(
        "relation",
        9000,
        {"name": "Seattle", "type": "boundary", "boundary": "administrative", "admin_level": "8"},
    )
    ET.SubElement(city, "member", type="way", ref="99", role="outer")
    xml = tmp_path / "synthetic.osm"
    ET.ElementTree(root).write(xml, encoding="utf-8", xml_declaration=True)
    pbf = tmp_path / "synthetic.osm.pbf"
    with osmium.SimpleWriter(str(pbf)) as writer:

        class Copy(osmium.SimpleHandler):
            def node(self, obj):
                writer.add_node(obj)

            def way(self, obj):
                writer.add_way(obj)

            def relation(self, obj):
                writer.add_relation(obj)

        Copy().apply_file(str(xml))
    return pbf


def test_extract_nodes_ways_relations_boundary_and_polygon_holes(synthetic_pbf):
    records, boundary, _ = extract_places(synthetic_pbf)
    indexed = {record["source_id"]: record for record in records}
    assert set(indexed) == {"osm:node/100", "osm:way/20", "osm:relation/30"}
    assert indexed["osm:node/100"]["address"] == "0007 Main Street unit 005"
    assert indexed["osm:node/100"]["city"] is None
    assert indexed["osm:way/20"]["geometry_method"] == "polygon_representative_point"
    relation = indexed["osm:relation/30"]
    hole = Polygon([(-122.345, 47.635), (-122.335, 47.635), (-122.335, 47.645), (-122.345, 47.645)])
    assert not hole.contains(Point(relation["longitude"], relation["latitude"]))
    assert boundary["features"][0]["properties"]["source_id"] == "osm:relation/9000"


def test_supplied_pbf_never_downloads_and_verifies_sidecar(synthetic_pbf, monkeypatch):
    def forbidden(*args, **kwargs):
        raise AssertionError("Network must not be used for an existing PBF")

    monkeypatch.setattr(osm_places, "urlopen", forbidden)
    manifest = ensure_pbf(synthetic_pbf, expected_sha256=sha256_file(synthetic_pbf))
    assert manifest["retrieved_at"] is None
    sidecar = synthetic_pbf.with_name(synthetic_pbf.name + ".manifest.json")
    sidecar.write_text(json.dumps({"sha256": "wrong"}))
    with pytest.raises(DataLoadError, match="acquisition manifest"):
        ensure_pbf(synthetic_pbf)


def test_truncated_pbf_fails_instead_of_publishing_partial_results(synthetic_pbf):
    synthetic_pbf.write_bytes(synthetic_pbf.read_bytes()[:80])
    with pytest.raises(DataLoadError):
        extract_places(synthetic_pbf)


def test_missing_pbf_requires_explicit_download(tmp_path):
    with pytest.raises(DataLoadError, match="--download"):
        ensure_pbf(tmp_path / "absent.osm.pbf")


def test_failed_download_leaves_no_published_pbf(tmp_path, monkeypatch):
    def failed(*args, **kwargs):
        raise OSError("injected network failure")

    monkeypatch.setattr(osm_places, "urlopen", failed)
    path = tmp_path / "missing.osm.pbf"
    with pytest.raises(DataLoadError, match="network failure"):
        ensure_pbf(path, download=True)
    assert not path.exists()
    assert not list(tmp_path.glob("*.manifest.json"))


def test_explicit_download_publishes_verified_acquisition_metadata(
    synthetic_pbf, tmp_path, monkeypatch
):
    payload = synthetic_pbf.read_bytes()

    class Response(io.BytesIO):
        headers = {"Last-Modified": "Wed, 01 Jan 2020 00:00:00 GMT"}

    monkeypatch.setattr(osm_places, "urlopen", lambda *args, **kwargs: Response(payload))
    target = tmp_path / "download" / "Seattle.osm.pbf"
    metadata = ensure_pbf(target, download=True, expected_sha256=sha256_file(synthetic_pbf))
    assert target.read_bytes() == payload
    assert metadata["retrieved_at"] is not None
    assert metadata["sha256"] == sha256_file(target)
    assert metadata["http_last_modified"].endswith("GMT")
    assert target.with_name(target.name + ".manifest.json").is_file()


def test_complete_synthetic_acquisition_and_failed_refresh_preserve_snapshot(
    synthetic_pbf, tmp_path
):
    from examples.acquire_places import acquire_places
    from SeattleAsianLife.place_snapshots import load_place_snapshot

    output = tmp_path / "output"
    manifest = acquire_places(synthetic_pbf, output)
    clean, loaded = load_place_snapshot(output / "places.manifest.json")
    assert len(clean) == loaded["accepted_count"] == manifest["raw_candidate_count"] == 3
    assert loaded["retrieved_at"] is None
    before = {path.name: path.read_bytes() for path in output.iterdir()}
    synthetic_pbf.write_bytes(synthetic_pbf.read_bytes()[:80])
    with pytest.raises(DataLoadError):
        acquire_places(synthetic_pbf, output)
    assert {path.name: path.read_bytes() for path in output.iterdir()} == before


def test_acquisition_rejects_incomplete_curation_for_absent_id(synthetic_pbf, tmp_path):
    from examples.acquire_places import acquire_places

    entry = {"decision": "include", "reference_url": "https://example.invalid", "reason": "cited"}
    curation = tmp_path / "curation.json"
    curation.write_text(json.dumps({"osm:node/999": entry}))
    output = tmp_path / "output"
    with pytest.raises(DataLoadError, match="expected_name"):
        acquire_places(synthetic_pbf, output, curation=curation)
    assert not (output / "places.manifest.json").exists()


def test_truncated_http_body_does_not_publish_a_pbf(synthetic_pbf, tmp_path, monkeypatch):
    payload = synthetic_pbf.read_bytes()

    class Response(io.BytesIO):
        headers = {"Content-Length": str(len(payload))}

    monkeypatch.setattr(osm_places, "urlopen", lambda *args, **kwargs: Response(payload[:-20]))
    target = tmp_path / "download" / "Seattle.osm.pbf"
    with pytest.raises(DataLoadError, match="Incomplete PBF download"):
        ensure_pbf(target, download=True)
    assert not target.exists()
