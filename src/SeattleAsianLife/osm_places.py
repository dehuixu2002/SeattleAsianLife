"""Optional offline OSM extraction using the shared BBBike Seattle source."""

import json
import re
import tempfile
from datetime import datetime, timezone
from http.client import HTTPException
from pathlib import Path
from urllib.request import Request, urlopen

from .models import DataLoadError
from .place_snapshots import read_manifest, sha256_file

BBBIKE_URL = "https://download.bbbike.org/osm/bbbike/Seattle/Seattle.osm.pbf"
DEFAULT_PBF = Path("data/raw/osm/Seattle.osm.pbf")


def _dependencies():
    try:
        import osmium
        from shapely import wkb
        from shapely.geometry import LineString, Point, Polygon, mapping, shape
    except ImportError as exc:
        raise DataLoadError(
            "OSM extraction requires the optional 'osm' extra: pip install '.[osm]'"
        ) from exc
    return osmium, wkb, LineString, Point, Polygon, mapping, shape


def _header(path: Path) -> dict:
    osmium, *_ = _dependencies()
    try:
        with osmium.io.Reader(str(path)) as reader:
            header = reader.header()
            return {
                "snapshot_timestamp": header.get("osmosis_replication_timestamp")
                or header.get("timestamp")
                or None,
                "generator": header.get("generator"),
                "extract_bbox": str(header.box()),
            }
    except (RuntimeError, OSError, ValueError) as exc:
        raise DataLoadError(f"Invalid OSM extract {path}: {exc}") from exc


def ensure_pbf(
    path: str | Path = DEFAULT_PBF, *, download: bool = False, expected_sha256: str | None = None
) -> dict:
    """Reuse a local PBF or explicitly download a missing copy, never at startup.

    The canonical path/URL are the Architecture V2 parking source conventions.
    Existing sidecars are verified. For copies with no acquisition manifest,
    retrieval time is explicitly unknown; file modification time is recorded
    separately. The source header provides the source snapshot timestamp.
    """
    path = Path(path)
    sidecar = path.with_name(path.name + ".manifest.json")
    try:
        if not path.exists():
            if not download:
                raise DataLoadError(f"Missing PBF {path}; supply a local copy or pass --download")
            path.parent.mkdir(parents=True, exist_ok=True)
            with tempfile.TemporaryDirectory(dir=path.parent) as temporary:
                staged = Path(temporary) / path.name
                request = Request(
                    BBBIKE_URL, headers={"User-Agent": "SeattleAsianLife/CSE583 snapshot"}
                )
                with urlopen(request, timeout=60) as response, staged.open("wb") as output:
                    last_modified = response.headers.get("Last-Modified")
                    expected_length = response.headers.get("Content-Length")
                    received = 0
                    for block in iter(lambda: response.read(1024 * 1024), b""):
                        output.write(block)
                        received += len(block)
                    if expected_length is not None and received != int(expected_length):
                        raise DataLoadError(
                            "Incomplete PBF download; Content-Length does not match"
                        )
                header = _header(staged)
                digest = sha256_file(staged)
                if expected_sha256 and digest != expected_sha256:
                    raise DataLoadError("Downloaded PBF checksum mismatch")
                metadata = {
                    **header,
                    "source_url": BBBIKE_URL,
                    "sha256": digest,
                    "retrieved_at": datetime.now(timezone.utc).isoformat(),
                    "http_last_modified": last_modified,
                    "file": path.name,
                    "license": "ODbL-1.0",
                    "attribution": "© OpenStreetMap contributors",
                }
                staged_manifest = Path(temporary) / sidecar.name
                staged_manifest.write_text(json.dumps(metadata, indent=2) + "\n")
                staged.replace(path)
                try:
                    staged_manifest.replace(sidecar)
                except OSError:
                    path.unlink(missing_ok=True)
                    raise
        digest = sha256_file(path)
        if expected_sha256 and digest != expected_sha256:
            raise DataLoadError("Local PBF checksum mismatch")
        if sidecar.exists():
            metadata = read_manifest(sidecar)
            if metadata.get("sha256") != digest:
                raise DataLoadError("Local PBF does not match its acquisition manifest")
        else:
            metadata = {
                "source_url": BBBIKE_URL,
                "sha256": digest,
                "retrieved_at": None,
                "acquisition_status": "local_copy_original_retrieval_unknown",
            }
        return {
            **metadata,
            **_header(path),
            "file": str(path),
            "local_file_mtime": datetime.fromtimestamp(
                path.stat().st_mtime, timezone.utc
            ).isoformat(),
            "license": "ODbL-1.0",
            "attribution": "© OpenStreetMap contributors",
        }
    except (OSError, RuntimeError, ValueError, HTTPException) as exc:
        raise DataLoadError(f"Cannot acquire OSM snapshot: {exc}") from exc


def category_from_tags(tags: dict) -> str | None:
    """Select relevant venue candidates without declaring Asian relevance."""
    if tags.get("amenity") in {"restaurant", "fast_food", "food_court", "cafe", "ice_cream"}:
        return tags["amenity"]
    if tags.get("shop") in {
        "supermarket",
        "convenience",
        "bakery",
        "confectionery",
        "tea",
        "coffee",
        "deli",
    }:
        return tags["shop"]
    if tags.get("shop") in {"variety_store", "stationery", "houseware", "gift"}:
        return "other"
    if (
        tags.get("tourism") in {"museum", "gallery", "attraction"}
        or tags.get("amenity") in {"arts_centre", "community_centre", "place_of_worship"}
        or tags.get("leisure") == "garden"
        or tags.get("shop") == "books"
    ):
        return "cultural"
    return None


def extract_places(path: str | Path) -> tuple[list[dict], dict, dict]:
    """Extract node points, way geometry and assembled multipolygon relations.

    Polygons use an interior representative point (holes respected), not a mean
    or potentially exterior centroid. Open ways use a line midpoint. Incomplete
    geometry/non-area relations retain missing coordinates for review. The OSM
    Seattle admin_level=8 polygon from the same file defines production scope;
    a clipped/missing city polygon fails explicitly rather than using a box.
    """
    osmium, wkb, LineString, Point, Polygon, mapping, _ = _dependencies()
    from shapely.errors import GEOSException

    factory = osmium.geom.WKBFactory()
    records, boundaries = {}, []

    class Collector(osmium.SimpleHandler):
        """Osmium stream handler collecting Seattle Asian place nodes, ways, and areas."""

        def save(self, obj, kind, identifier, geometry=None, method="unavailable"):
            """Normalize and record one candidate OSM place element."""
            tags = dict(obj.tags)
            category = category_from_tags(tags)
            if category is None:
                return
            key = f"osm:{kind}/{identifier}"
            street = " ".join(
                tags[key] for key in ("addr:housenumber", "addr:street") if tags.get(key)
            )
            address = (tags.get("addr:full") or street).strip()
            unit = (tags.get("addr:unit") or "").strip()
            if address and unit:
                unit_pattern = rf"(?:\b(?:unit|apt|suite|ste)\b|#)\s*{re.escape(unit)}\b"
                if not re.search(unit_pattern, address, re.IGNORECASE):
                    address = f"{address} unit {unit}"
            row = {
                "name": tags.get("name"),
                "category": category,
                "cuisine": tags.get("cuisine"),
                "address": address or None,
                "city": tags.get("addr:city") or tags.get("addr:town") or tags.get("addr:village"),
                "zip_code": tags.get("addr:postcode"),
                "latitude": geometry.y if geometry is not None else None,
                "longitude": geometry.x if geometry is not None else None,
                "price": None,
                "website": tags.get("website") or tags.get("contact:website"),
                "opening_hours": tags.get("opening_hours"),
                "source": "OpenStreetMap",
                "source_id": key,
                "updated_at": str(obj.timestamp),
                "osm_tags": tags,
                "geometry_method": method,
            }
            previous = records.get(key)
            if previous is None or method == "polygon_representative_point":
                records[key] = row

        def node(self, node):
            """Extract point geometry and metadata for an OSM node candidate."""
            if category_from_tags(dict(node.tags)) is not None:
                point = (
                    Point(node.location.lon, node.location.lat) if node.location.valid() else None
                )
                self.save(
                    node, "node", node.id, point, "node" if point is not None else "unavailable"
                )

        def way(self, way):
            """Extract representative polygon/line geometry for an OSM way candidate."""
            if category_from_tags(dict(way.tags)) is None:
                return
            point, method = None, "unavailable"
            try:
                coordinates = [(node.lon, node.lat) for node in way.nodes]
                if way.is_closed() and len(coordinates) >= 4:
                    geometry = Polygon(coordinates)
                    method = "polygon_representative_point"
                    if geometry.is_valid and not geometry.is_empty:
                        point = geometry.representative_point()
                elif len(coordinates) >= 2:
                    point = LineString(coordinates).interpolate(0.5, normalized=True)
                    method = "line_midpoint"
            except (RuntimeError, ValueError, GEOSException):
                pass
            self.save(way, "way", way.id, point, method if point is not None else "unavailable")

        def relation(self, relation):
            """Record a relation candidate pending area resolution."""
            self.save(relation, "relation", relation.id)

        def area(self, area):
            """Capture Seattle municipal boundary or multipolygon place geometries."""
            tags = dict(area.tags)
            is_city = (
                tags.get("boundary") == "administrative"
                and tags.get("admin_level") == "8"
                and tags.get("name") == "Seattle"
            )
            if not is_city and category_from_tags(tags) is None:
                return
            try:
                geometry = wkb.loads(factory.create_multipolygon(area), hex=True)
                if not geometry.is_valid or geometry.is_empty:
                    return
                if is_city:
                    boundaries.append(
                        {
                            "type": "Feature",
                            "geometry": mapping(geometry),
                            "properties": {
                                "source_id": f"osm:relation/{area.orig_id()}",
                                "name": "Seattle",
                                "admin_level": "8",
                            },
                        }
                    )
                else:
                    self.save(
                        area,
                        "way" if area.from_way() else "relation",
                        area.orig_id(),
                        geometry.representative_point(),
                        "polygon_representative_point",
                    )
            except (RuntimeError, ValueError, GEOSException):
                return

    try:
        Collector().apply_file(str(path), locations=True)
    except (RuntimeError, OSError, ValueError) as exc:
        raise DataLoadError(f"Could not completely parse OSM extract {path}: {exc}") from exc
    if len(boundaries) != 1:
        raise DataLoadError("Expected one complete Seattle administrative polygon in the PBF")
    boundary = {"type": "FeatureCollection", "features": boundaries}
    return [records[key] for key in sorted(records)], boundary, _header(Path(path))
