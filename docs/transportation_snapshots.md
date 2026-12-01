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
fallback runs on request. Each successful refresh writes a raw artifact and a
`<source>.manifest.json` under `data/raw/transportation/`. The manifest contains the retrieval
timestamp in UTC, source URL, attribution, checksum and validation counts. GIS exports contain
selected fields and all pages in object-ID order. Archives, extracts and manifests stay local.
A failed download or validation preserves the prior snapshot. A refresh with review rows still
succeeds when it has usable facilities. Review those rows when assessing source coverage.

Normalize a saved snapshot and retain the flagged rows separately.

```python
from pathlib import Path

from SeattleAsianLife.transportation_data import (
    clean_transportation_facilities,
    load_transportation_facilities,
)

snapshot = Path("data/raw/transportation/metro_gtfs.zip")
raw, metadata = load_transportation_facilities(snapshot, "metro_gtfs")
facilities, review = clean_transportation_facilities(raw)
output = Path("data/processed")
output.mkdir(parents=True, exist_ok=True)
facilities.to_csv(output / "metro_facilities.csv", index=False)
review.to_csv(output / "metro_review.csv", index=False)
```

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
| `seattle_offstreet`, [City of Seattle / SDOT](https://services.arcgis.com/ZOyb2t4B0UYuYNYH/ArcGIS/rest/services/Public_Garages_and_Parking_Lots/FeatureServer/1) | Use the point geometry and `OBJECTID`. Map `FAC_TYPE` of GARAGE or SURFACE LOT, facility name and address, `DEA_STALLS`, available `HRS_*` and `RTE_*` fields. | Unclassified records go to review. Most records in the verified export lacked a facility type. Rates can be absent. Capacity is static. |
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
| Seattle off-street | 20 garages and 7 surface lots | 672 unknown facility types |
| Seattle street | 36,499 curb segments | 89 unsupported or invalid geometries |
| Seattle bicycle racks | 3,824 racks | 17 invalid or missing coordinates |

The Seattle Bicycle Racks FeatureServer replaces the unavailable earlier Socrata candidates.
The primary Overpass request returned HTTP 502 and a request to the alternate Private.coffee
endpoint timed out. The OSM JSON adapter is verified offline. SDOT racks provide the current
verified bike baseline. A newer refresh may yield different counts.
