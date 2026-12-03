"""Fetch and validate explicit, local transportation snapshots with source manifests."""

from __future__ import annotations

import argparse
import hashlib
import json
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from SeattleAsianLife.models import DataLoadError
from SeattleAsianLife.transportation_data import (
    SNAPSHOT_URLS,
    clean_transportation_facilities,
    load_transportation_facilities,
)

_DEFAULT_SOURCES = [kind for kind in SNAPSHOT_URLS if kind != "osm_bike"]
_PAGE_SIZE = 1000
_ARCGIS_FIELDS = {
    "seattle_offstreet": (
        "OBJECTID,BUSLIC_ID,BUSLIC_LOCATION_ID,FAC_TYPE,FAC_NAME,DEA_FACILITY_NAME,"
        "DEA_FACILITY_ADDRESS,DEA_STALLS,OP_NAME,STATUS,RTE_1HR,RTE_2HR,RTE_3HR,RTE_ALLDAY,"
        "HRS_MONFRI,HRS_SAT,HRS_SUN,OUTOFSERV"
    ),
    "seattle_street": "OBJECTID,UNITDESC,PARKING_CATEGORY,PEAK_HOUR,RPZ_ZONE",
    "seattle_bike": "OBJECTID,UNITID,UNITDESC,CURRENT_STATUS,RACK_CAPACITY",
}
# A bounded Seattle query, including ways and relations with representative centers.
_OSM_QUERY = '[out:json][timeout:25];nwr["amenity"="bicycle_parking"]'
_OSM_QUERY += "(47.49,-122.44,47.74,-122.24);out center;"


def _get(url: str) -> bytes:
    request = Request(url, headers={"User-Agent": "SeattleAsianLife/CSE583 local snapshot"})
    with urlopen(request, timeout=45) as response:
        return response.read()


def _arcgis_snapshot(url: str, fields: str) -> bytes:
    features = []
    last_oid = None
    while True:
        where = "1=1" if last_oid is None else f"OBJECTID > {last_oid}"
        parameters = urlencode({
            "where": where, "outFields": fields, "outSR": 4326,
            "f": "geojson", "orderByFields": "OBJECTID ASC", "resultRecordCount": _PAGE_SIZE,
        })
        page = json.loads(_get(f"{url}/query?{parameters}"))
        if page.get("type") != "FeatureCollection" or not isinstance(page.get("features"), list):
            raise DataLoadError(f"Seattle GIS failed to return features for {url}")
        batch = page["features"]
        more = page.get("properties", {}).get("exceededTransferLimit", False)
        if not batch:
            if more:
                raise DataLoadError("Seattle GIS reported an empty truncated page.")
            break
        ids = [feature["properties"]["OBJECTID"] for feature in batch]
        if any(not isinstance(oid, int) for oid in ids) or any(
            start >= end for start, end in zip(ids, ids[1:])
        ) or (last_oid is not None and ids[0] <= last_oid):
            raise DataLoadError("Seattle GIS did not return strictly ordered object IDs.")
        features.extend(batch)
        last_oid = ids[-1]
        if not more and len(batch) < _PAGE_SIZE:
            break
    return json.dumps({"type": "FeatureCollection", "features": features}).encode("utf-8")


def _fetch(kind: str) -> tuple[bytes, str]:
    url = SNAPSHOT_URLS[kind]
    if kind in _ARCGIS_FIELDS:
        return _arcgis_snapshot(url, _ARCGIS_FIELDS[kind]), ".geojson"
    if kind == "osm_bike":
        return _get(f"{url}?{urlencode({'data': _OSM_QUERY})}"), ".json"
    return _get(url), ".zip"


def acquire_snapshot(kind: str, output_dir: Path) -> dict:
    """Download, validate and publish one versioned snapshot atomically.

    Each snapshot is written to an immutable, version-specific file before
    atomically replacing `<kind>.manifest.json` on the same filesystem. Manifest
    replacement acts as the commit point: previously published data files and
    manifests remain untouched if any step fails. (Directory fsync for full
    power-loss crash durability is outside this helper's scope.)
    """
    payload, suffix = _fetch(kind)
    retrieved = datetime.now(timezone.utc)
    digest = hashlib.sha256(payload).hexdigest()
    version_id = f"{retrieved.strftime('%Y%m%dT%H%M%S%fZ')}-{digest[:12]}"
    filename = f"{kind}.{version_id}{suffix}"
    output_dir.mkdir(parents=True, exist_ok=True)
    target_data = output_dir / filename
    target_manifest = output_dir / f"{kind}.manifest.json"
    published_data = False

    with tempfile.TemporaryDirectory(dir=output_dir) as stage:
        temporary = Path(stage) / filename
        temporary.write_bytes(payload)
        raw, metadata = load_transportation_facilities(temporary, kind)
        clean, flagged = clean_transportation_facilities(raw)
        if clean.empty:
            raise DataLoadError(f"{kind} did not contain any usable facilities.")
        manifest = {
            **metadata,
            "version": version_id,
            "retrieved_at": retrieved.isoformat(),
            "file": filename,
            "sha256": digest,
            "valid_count": len(clean),
            "review_count": len(flagged),
        }
        if kind in _ARCGIS_FIELDS:
            manifest["query_fields"] = _ARCGIS_FIELDS[kind]
        elif kind == "osm_bike":
            manifest["query"] = _OSM_QUERY
        manifest_file = Path(stage) / f"{kind}.manifest.json"
        manifest_file.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
        try:
            temporary.replace(target_data)
            published_data = True
            manifest_file.replace(target_manifest)
        except OSError:
            if published_data and target_data.exists():
                target_data.unlink(missing_ok=True)
            raise
    return manifest


def main() -> None:
    """Refresh one or more official sources and report their results independently."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, default=Path("data/raw/transportation"))
    parser.add_argument("--source", action="append", choices=SNAPSHOT_URLS)
    args = parser.parse_args()
    failed = []
    for kind in args.source or _DEFAULT_SOURCES:
        try:
            print(json.dumps(acquire_snapshot(kind, args.output_dir)), flush=True)
        except (OSError, ValueError, KeyError, DataLoadError) as exc:
            failed.append(f"{kind}: {exc}")
    if failed:
        parser.exit(1, "\n".join(failed) + "\n")


if __name__ == "__main__":
    main()
