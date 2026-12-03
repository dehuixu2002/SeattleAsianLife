# Transportation snapshots

Acquire transportation snapshots explicitly from the repository root after installing the
package. Search and accessibility queries use local DataFrames. Ordinary tests use small
synthetic fixtures and do not contact these services.

```bash
python examples/acquire_transportation.py
python examples/acquire_transportation.py --source seattle_bike
python examples/acquire_transportation.py --source osm_bike
```

The first command refreshes both GTFS feeds and the three Seattle GIS layers. The OpenStreetMap
fallback runs on request. Each successful refresh writes an immutable, version-specific raw
artifact (`<source>.<version>.<ext>`) and then atomically replaces `<source>.manifest.json` on the
same filesystem under `data/raw/transportation/`. Manifest replacement is the commit point: the
manifest records the active `version`, `file`, retrieval timestamp in UTC, source URL, attribution,
SHA-256 checksum, and validation counts. Previously published versioned data files are retained
until pruned manually, so any download, validation, staging, or manifest-replacement failure leaves
the previous manifest and its referenced snapshot intact and checksum-valid. Note that atomic
directory-entry replacement (`Path.replace`) ensures consistent same-filesystem publication, not
full OS power-loss crash durability (`fsync` of parent directories is not performed).

Normalize a saved snapshot using its manifest (which verifies the SHA-256 checksum before reading)
and retain the flagged rows separately:

```python
from pathlib import Path

from SeattleAsianLife.transportation_data import (
    clean_transportation_facilities,
    load_transportation_snapshot,
)

manifest = Path("data/raw/transportation/metro_gtfs.manifest.json")
raw, metadata = load_transportation_snapshot(manifest, "metro_gtfs")
facilities, review = clean_transportation_facilities(raw)
output = Path("data/processed")
output.mkdir(parents=True, exist_ok=True)
facilities.to_csv(output / "metro_facilities.csv", index=False)
review.to_csv(output / "metro_review.csv", index=False)
```

### GTFS & GIS Validation Policies

- **GTFS `stops.txt` duplicates and missing IDs:** Identical duplicate `stop_id` rows within a single GTFS feed are deduplicated deterministically; conflicting duplicate `stop_id` rows (differing name, coordinates, `location_type`, or `parent_station`) raise `DataLoadError` rather than silently overwriting earlier coordinates; rows missing `stop_id` are quarantined so `clean_transportation_facilities` flags them in `review`. Identifiers are scoped by source (`metro_gtfs` vs. `sound_transit_gtfs`).
- **Required GIS fields:** `seattle_bike` requires `CURRENT_STATUS`, `seattle_offstreet` requires `FAC_TYPE`, and `seattle_street` requires `PARKING_CATEGORY` (plus `OBJECTID`/`UNITID` identity) on every feature. Missing required fields raise `DataLoadError`, distinguishing malformed snapshots from valid empty FeatureCollections (`features: []`) or valid inactive records (`CURRENT_STATUS: "PLANNED"`).

Load each source separately before concatenating cleaned frames for a combined query. Use SDOT
bike racks or the OSM fallback for the same area to avoid counting the same rack twice.
The loader supports `normalized_csv` for reloading canonical CSVs and testing against the
shared fixture. Read the download manifest for the acquisition time. For a local file
provided without a manifest, loader metadata reports the file's modification time.

## Source mappings and limitations

| Source kind and attribution | Mapping | Coverage limits |
| --- | --- | --- |
| `metro_gtfs`, [King County Metro](https://kingcounty.gov/en/dept/metro/rider-tools/mobile-and-web-apps#toc-transit-data-terms-of-use) | Route type 3 in `routes.txt` selects bus service. Join trips and stop times by ID, then read `stop_id`, `stop_name`, `stop_lat` and `stop_lon` from `stops.txt`. Store unique, sorted GTFS route IDs. | The feed includes regional bus service. Route associations reflect the snapshot and do not predict service at a particular time. |
| `sound_transit_gtfs`, [Sound Transit](https://www.soundtransit.org/help-contacts/business-information/open-transit-data-otd/transit-data-terms-use) | Route type 0 selects light rail. Merge eligible platforms into their located parent stations and union their route IDs. Preserve the platform when the parent is missing or unlocated. | Static route associations and coordinates. The adapter reads the published archive without changing it and builds an in-memory lookup. Use current data and follow the provider's terms before distributing Sound Transit data or derived records. |
| `seattle_offstreet`, [City of Seattle / SDOT](https://services.arcgis.com/ZOyb2t4B0UYuYNYH/ArcGIS/rest/services/Public_Garages_and_Parking_Lots/FeatureServer/1) | Use point geometry and `OBJECTID`. Map `FAC_TYPE` (`GARAGE` / `SURFACE LOT`), fallback names (`FAC_NAME` -> `DEA_FACILITY_NAME` -> `OP_NAME`), address, `DEA_STALLS`, `HRS_*`, `RTE_*`; skip `OUTOFSERV=Y`. | Server has 700 total rows: 28 SDOT-typed e-Park records (20 active garages, 7 active lots, 1 out-of-service) plus 672 City business-licensed facilities with `FAC_TYPE=None` (`622` valid unique facilities, `42` zero-stall office/non-facility licenses, `8` duplicates). Rates/hours are populated only on ~26 typed rows. Capacity is static. |
| `seattle_street`, [City of Seattle / SDOT](https://services.arcgis.com/ZOyb2t4B0UYuYNYH/ArcGIS/rest/services/Parking_Features/FeatureServer/2) | Use parking categories and available peak-hour/RPZ restrictions. Represent a LineString with a point halfway along its segment lengths. Exclude records explicitly marked No Parking Allowed. | Distance refers to the representative point. There is no exact curb distance, per-space availability, or numerical tariff in this layer. |
| `seattle_bike`, [City of Seattle / SDOT](https://services.arcgis.com/ZOyb2t4B0UYuYNYH/ArcGIS/rest/services/Bicycle_Racks_CDL/FeatureServer/0) | Select in-service points, use `UNITID` or `OBJECTID`, `UNITDESC`, and `RACK_CAPACITY`. | Inventory of SDOT racks. No campus-wide or private rack coverage guarantee, and no occupancy information. |
| `osm_bike`, [OpenStreetMap contributors](https://www.openstreetmap.org/copyright) | Read `amenity=bicycle_parking` nodes and way/relation centers from an Overpass JSON extract. Keep element type and ID, tagged capacity and access. Explicit private or prohibited records are excluded. | The bounded Seattle query depends on public service availability. Load a cached Overpass JSON extract when the endpoint is unavailable. ODbL 1.0 and attribution apply. |

When displaying Metro-derived data, use the provider's required attribution:
“Transit scheduling, geographic, and real-time data provided by permission of King County.”
Identify Seattle-derived data and its version and transformations. [City Open Data Policy](https://www.seattle.gov/Documents/Departments/Tech/OpenData/COS_OpenDataPolicy.pdf)

Review validation rejects invalid identities, coordinates and duplicate facility or source IDs.
A usable facility with an invalid capacity retains its location and a missing capacity, and
the original row goes to review. Reproducible imports preserve leading-zero identifiers and
nullable attributes. Distinct provider IDs are retained. Cross-provider conflation has not
been performed.

## Live validation on December 1, 2026

| Snapshot | Usable records | Review rows |
| --- | ---: | ---: |
| Metro GTFS | 6,244 bus stops | 0 |
| Sound Transit GTFS | 51 light rail stations | 0 |
| Seattle off-street | 20 garages and 7 surface lots | 672 review rows (622 valid unclassified, 42 zero-stall non-facilities, 8 duplicates) + 1 out-of-service |
| Seattle street | 36,499 curb segments | 89 unsupported or invalid geometries |
| Seattle bicycle racks | 3,824 racks | 17 invalid or missing coordinates |

### Off-Street Parking Investigation & Proposed Contract Extension

1. **Confirmed root cause:** Official server inspection (`outFields=*`, `returnIdsOnly=700`, `Parking_Features/FeatureServer/0`) confirmed that `Public_Garages_and_Parking_Lots/FeatureServer/1` returns `FAC_TYPE=None` on 672 of 700 rows upstream (not an acquisition bug). `Parking_Features/0` mirrors the same 700 rows with only `DEA_FACILITY_NAME` and `DEA_FACILITY_ADDRESS`; `7jzm-ucez` (`Annual Parking Study Data`) covers curb parking only; Overpass and Geofabrik timed out during checks.
2. **Current conservative policy:** Unknown `FAC_TYPE` records are never mislabeled as `car_parking_lot`; valid unique facilities (`622`, including `37` in U-District `98105` and `17` on Chinatown–ID corridors) are isolated under `review_reason = "unknown facility type"`, separated from `42` zero-stall non-facilities and `8` duplicates.
3. **Proposed contract extension (pending team & UI approval):** Add `"offstreet_parking"` to `FACILITY_TYPES` in `models.py` and `_CAR` in `accessibility.py`. **UI implications (`app.py` / `visualization.py`):** render a neutral off-street marker/label without assuming garage vs. surface lot, expect `parking_rate=None` and `operating_hours=None` on ~617 business-licensed facilities, and note that commercial licenses may include private/monthly lots alongside public pay parking.

The Seattle Bicycle Racks FeatureServer replaces the unavailable earlier Socrata candidates.
The primary Overpass request returned HTTP 502 and a request to the alternate Private.coffee
endpoint timed out. The OSM JSON adapter is verified offline. SDOT racks provide the current
verified bike baseline. A newer refresh may yield different counts.

Note on earlier unversioned local manifests: snapshots created prior to the versioned-filename
change still pass `load_transportation_snapshot(..., verify_checksum=True)` as long as their
`file` and `sha256` match, and re-running `python examples/acquire_transportation.py` publishes
new immutable versioned files (`<source>.<version>.<ext>`) with `"version"` metadata.

Note on category-level availability: `AccessibilitySummary["source_availability"]` aggregates
availability per category (`transit`, `bicycle_parking`, `car_parking`) rather than per individual
sub-source (`seattle_offstreet` vs. `seattle_street`, or `metro_gtfs` vs. `sound_transit_gtfs`).
If garage data loads successfully while street parking fails or is omitted, `car_parking` still
reports `available` (or `empty`); inspect per-manifest status or `facility_type` counts when
sub-source distinction is required.
