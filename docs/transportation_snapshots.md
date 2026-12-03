# Transportation snapshots & Multi-Source Parking Integration

> **Implementation Status:** The baseline GTFS/SDOT snapshot acquisition script ([examples/acquire_transportation.py](../examples/acquire_transportation.py)) and loader ([src/SeattleAsianLife/transportation_data.py](../src/SeattleAsianLife/transportation_data.py)) are **implemented and merged into `main` via [PR #31](https://github.com/dehuixu2002/SeattleAsianLife/pull/31)** (`4a986c9`). Sections 2–5 below document the **proposed Architecture V2 offline BBBike OSM PBF extraction and SDOT–OSM off-street parking integration** (`feature/offstreet-parking`), pending team approval in [PR #32](https://github.com/dehuixu2002/SeattleAsianLife/pull/32).

---

## 1. Baseline Transportation Snapshots (Implemented on `main` via PR #31)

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

### Source mappings and limitations

| Source kind and attribution | Mapping | Coverage limits |
| --- | --- | --- |
| `metro_gtfs`, [King County Metro](https://kingcounty.gov/en/dept/metro/rider-tools/mobile-and-web-apps#toc-transit-data-terms-of-use) | Route type 3 in `routes.txt` selects bus service. Join trips and stop times by ID, then read `stop_id`, `stop_name`, `stop_lat` and `stop_lon` from `stops.txt`. Store unique, sorted GTFS route IDs. | The feed includes regional bus service. Route associations reflect the snapshot and do not predict service at a particular time. |
| `sound_transit_gtfs`, [Sound Transit](https://www.soundtransit.org/help-contacts/business-information/open-transit-data-otd/transit-data-terms-use) | Route type 0 selects light rail. Merge eligible platforms into their located parent stations and union their route IDs. Preserve the platform when the parent is missing or unlocated. | Static route associations and coordinates. The adapter reads the published archive without changing it and builds an in-memory lookup. Use current data and follow the provider's terms before distributing Sound Transit data or derived records. |
| `seattle_offstreet`, [City of Seattle / SDOT](https://services.arcgis.com/ZOyb2t4B0UYuYNYH/ArcGIS/rest/services/Public_Garages_and_Parking_Lots/FeatureServer/1) | Use point geometry and `OBJECTID`. Map `FAC_TYPE` (`GARAGE` / `SURFACE LOT`), fallback names (`FAC_NAME` -> `DEA_FACILITY_NAME` -> `OP_NAME`), address, `DEA_STALLS`, `HRS_*`, `RTE_*`; skip `OUTOFSERV=Y`. | Server has 700 total rows: 28 SDOT-typed e-Park records (20 active garages, 7 active lots, 1 out-of-service) plus 672 City business-licensed facilities with `FAC_TYPE=None` (`622` valid unique facilities, `42` zero-stall office/non-facility licenses, `8` duplicates). Rates/hours are populated only on ~26 typed rows. Capacity is static. |
| `seattle_street`, [City of Seattle / SDOT](https://services.arcgis.com/ZOyb2t4B0UYuYNYH/ArcGIS/rest/services/Parking_Features/FeatureServer/2) | Use parking categories and available peak-hour/RPZ restrictions. Represent a LineString with a point halfway along its segment lengths. Exclude records explicitly marked No Parking Allowed. | Distance refers to the representative point. There is no exact curb distance, per-space availability, or numerical tariff in this layer. |
| `seattle_bike`, [City of Seattle / SDOT](https://services.arcgis.com/ZOyb2t4B0UYuYNYH/ArcGIS/rest/services/Bicycle_Racks_CDL/FeatureServer/0) | Select in-service points, use `UNITID` or `OBJECTID`, `UNITDESC`, and `RACK_CAPACITY`. | Inventory of SDOT racks. No campus-wide or private rack coverage guarantee, and no occupancy information. |
| `osm_bike`, [OpenStreetMap contributors](https://www.openstreetmap.org/copyright) | Read `amenity=bicycle_parking` nodes and way/relation centers from an Overpass JSON extract. Keep element type and ID, tagged capacity and access. Explicit private or prohibited records are excluded. | The bounded Seattle query depends on public service availability. Load a cached Overpass JSON extract when the endpoint is unavailable. ODbL 1.0 and attribution apply. |

When displaying Metro-derived data, use the provider's required attribution:
"Transit scheduling, geographic, and real-time data provided by permission of King County."
Identify Seattle-derived data and its version and transformations. [City Open Data Policy](https://www.seattle.gov/Documents/Departments/Tech/OpenData/COS_OpenDataPolicy.pdf)

Review validation rejects invalid identities, coordinates and duplicate facility or source IDs.
A usable facility with an invalid capacity retains its location and a missing capacity, and
the original row goes to review. Reproducible imports preserve leading-zero identifiers and
nullable attributes. Distinct provider IDs are retained. Cross-provider conflation has not
been performed in the PR #31 baseline (proposed for Architecture V2 in Sections 2–5).

### Live validation on December 1, 2026 (PR #31 Baseline)

| Snapshot | Usable records | Review rows |
| --- | ---: | ---: |
| Metro GTFS | 6,244 bus stops | 0 |
| Sound Transit GTFS | 51 light rail stations | 0 |
| Seattle off-street | 20 garages and 7 surface lots | 672 review rows (622 valid unclassified, 42 zero-stall non-facilities, 8 duplicates) + 1 out-of-service |
| Seattle street | 36,499 curb segments | 89 unsupported or invalid geometries |
| Seattle bicycle racks | 3,824 racks | 17 invalid or missing coordinates |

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
reports `available` (or `empty`); inspect per-manifest status, `/api/v1/data-status` (proposed V2),
or `facility_type` counts when sub-source distinction is required.

---

## 2. Offline BBBike Seattle OSM Acquisition & Extraction (Proposed V2)

Public Overpass endpoints (`overpass-api.de`, `overpass.kumi.systems`, `overpass.private.coffee`) returned `HTTP 502` or timed out during live verification, and `download.geofabrik.de` timed out under load. To ensure reproducible, zero-Overpass local builds and ordinary CI execution:

- **Primary offline source:** BBBike Seattle PBF extract (`https://download.bbbike.org/osm/bbbike/Seattle/Seattle.osm.pbf`, ~66 MB), cached locally at `data/raw/osm/Seattle.osm.pbf` (excluded via `.gitignore`; **never committed**).
- **Reproducible extraction utility (`feature/offstreet-parking`):**
  1. Reuse `data/raw/osm/Seattle.osm.pbf` when present; support explicit download into `data/raw/osm/` with versioned `.manifest.json` storing source URL, retrieval UTC timestamp, SHA-256 checksum, and verified Seattle bounding box.
  2. Parse `amenity=parking` (plus optional `amenity=parking_entrance` / `building=parking` audit flags) preserving `osm_type`, `osm_id`, centroid + polygon geometry, and tags (`parking`, `access`, `motorcar`, `capacity`, `fee`, `opening_hours`, `name`, `operator`, `addr:*`).
  3. Filter features against a verified Seattle municipal boundary / bounding box so Greater Seattle Metro records outside Seattle (e.g., Redmond/Bothell included in BBBike's rectangular bbox) are cleanly excluded before joining SDOT.
  4. Keep `pyosmium`/`shapely` extraction dependencies optional (`[project.optional-dependencies]` or dedicated script) so core `SeattleAsianLife` installation and offline unit tests remain lightweight.
  5. Coordinate shared reuse of `data/raw/osm/Seattle.osm.pbf` with Wentao's place engineering pipeline (`feature/data-processing`) without altering ownership.

---

## 3. SDOT–OSM Off-Street Parking Feasibility Study & Resolution Rules (Proposed V2)

> **PoC Disclaimer:** Counts below come from an offline exploratory feasibility study run on Dec 1–2, 2026 (`data/raw/osm/Seattle.osm.pbf`, BBBike Nov 28, 2026 extract vs. `seattle_offstreet.geojson`). Treat them as an exploratory engineering baseline, **not** verified production coverage.

### Exploratory Quantitative Baseline

- **SDOT off-street raw breakdown (`700` rows):** `27` classified (`20` garages, `7` surface lots), `1` `OUTOFSERV=Y`, `622` deduplicated candidates lacking `FAC_TYPE` (derived from Seattle business licenses `BUSLIC_ID`/`DEA_*`), `42` zero-capacity non-facilities (e.g., office suites, shuttle licenses), `8` duplicates. (Official server inspection on `Parking_Features/FeatureServer/0` and `Public_Garages_and_Parking_Lots/FeatureServer/1` confirmed `FAC_TYPE=None` on 672 rows upstream.)
- **Offline OSM extract (`Seattle.osm.pbf`):** `10,417` geolocated `amenity=parking` features (`9,992` ways, `215` nodes, `210` relations). `parking` tag present on 72.1% (`surface` 6,464, `multi-storey` 206, `underground` 124, `street_side` 513, `lane` 111, etc.), while **`access` is unset on 61.3% (6,390)** and **`fee` is unset on 76.2% (7,939)**.
- **Accepted-27 cross-check:** `6` high-confidence matches to OSM agreed `6/6` (`parking_garage` ↔ OSM `multi-storey`), while `16` (including underground mixed-use garages such as `PACIFIC PLACE`, `Convention Center`, `WAC Garage`, and `AMAZON PHASE 1A–4`) were unmatched in `amenity=parking` because building-integrated garages are often mapped only as `amenity=parking_entrance` (`1,226` nodes citywide) or unnamed footprints.
- **Strict PoC resolution on the `622` SDOT unknown candidates:**
  - **57 high-confidence PoC matches** (`33` exact normalized address, `22` polygon containment + operator brand without lot-number conflict, `2` polygon + facility ID) recovering `43 surface`, `12 multi-storey`, `1 rooftop`, `1 underground`, and `20` OSM capacity values (`5` capacity conflicts exceeding `>25%` and `>10` stalls, e.g., `U PARK 53`: SDOT `539` vs. OSM `75`).
  - **218 ambiguous matches** retained for review (`184` polygon containment/20m proximity on unnamed/generic OSM polygons — of which `72` had `contains=True` including `6` tagged `access=private`, proving containment alone is unsafe — plus `19` operator-brand-only proximity, `9` weak name proximity, `4` multi-candidate ties, `2` lot-number conflicts).
  - **347 unmatched SDOT candidates**, many being real commercial lots missing from OSM `amenity=parking`.
- **Unmatched OSM discovery inside SDOT Seattle bounding box:** `3,352` OSM `amenity=parking` inside Seattle bbox → `3,242` off-street candidates → `2,943` unmatched against SDOT candidates, including **`255` tagged `access=yes` or `access=permissive`** (`49` named, e.g., `Northgate Park-and-Ride B/D`, `IBM Building Parking`, `Century Square Garage`, `5th Avenue Garage`, `UW W10/N22/W41`), `596` tagged `access=customers`, and `1,521` with unset `access`.

### Mandatory Conservative Resolution & Contract Rules for Production (`feature/offstreet-parking`)

1. **Refine earlier `"offstreet_parking"` draft to `offstreet_parking_unknown`:** The initial PR #31 note proposed `"offstreet_parking"`; Architecture V2 supersedes that proposal with **`offstreet_parking_unknown`** alongside orthogonal `access_status`, `verification_status`, `pricing_status`, and field-level provenance so physical structure, access restrictions, and confidence are never conflated.
2. **Re-audit all 57 PoC high-confidence matches — especially the 22 `poly_plus_operator_brand` cases:** Operator brand similarity alone (`Diamond Parking`, `U-Park`, `Impark`, `Republic Parking`) caused false cross-lot collisions in initial naive matching (`IMPARK 58` colliding with `Midtown Parking Lot 61`; `U PARK 108` & `U PARK 28` sharing one polygon). Production resolution requires normalized address, specific facility name/lot-number agreement, polygon containment, and conflict-free attributes.
3. **Detect `1:N` / `N:1` collisions & multi-geometry OSM duplicates:** In the PoC, `32` OSM features were matched by `>=2` SDOT rows (`70` SDOT rows total), and large sites sometimes carry overlapping OSM node + way/relation elements. Conflicting matches must be routed to review / `conflict_flagged` rather than auto-merged.
4. **Strict non-inference:** Never default unknown SDOT or OSM lots to `car_parking_lot` (`surface`), and never infer `public` access or free pricing from missing OSM tags, business licenses, or static stall counts.

---

## 4. Manual Validation Samples (UW, U-District, Chinatown–ID)

Authoritative university, municipal, and operator checks confirm why access, pricing, and conflict provenance must remain explicit:

| Area | Facility / Sample | Verification Source | Observed Finding & Modeling Implication |
| --- | --- | --- | --- |
| **UW Campus** | `Central Plaza Garage` & `Padelford Garage` | UW Transportation Self-Serve | Absent from SDOT; weekday `$5/hr` (`$21.50` daily max), evening/Sat `$7`–`$14`, free off-hours. Demonstrates municipal dataset gap on campus visitor garages. |
| **U-District** | `University Book Store Parking` (`4315 15th Ave NE`, `95` stalls) | SDOT `OBJECTID 268104` + U Book Store | Unmatched in OSM `amenity=parking`, verified public lot (`30 min` free; `2 hrs` free w/ `$5` purchase; `<1h $5` to `5+h $35`, off-hours `$5`). Supports retaining valid unclassified SDOT lots with unverified flag. |
| **U-District** | `U Park 43` (`4259 Roosevelt Way NE`) | SDOT vs. OSM `way/1289748774` | Exact address match caught SDOT zip typo (`98015` vs. `98105`), confirming `surface`, `access=yes`, `fee=yes`. |
| **U-District** | `Diamond WX33`, `Lot 3B Manor`, `Diamond WU51` | SDOT vs. OSM containment check | SDOT points sit inside OSM polygons tagged `access=private`; must stay excluded from public parking recommendations unless verified otherwise. |
| **Chinatown–ID** | `Diamond Parking A398` (`611 S Lane St`, `24` stalls) | SDOT + Diamond Parking + OSM `way/27182913` | Confirmed active commercial `surface` lot (`access=yes`, `fee=yes`). |
| **Chinatown–ID** | `U Park 53` (`425 S Washington St`) | SDOT vs. OSM `way/27183156` | Exact address match (`U-Park System #053`) reveals `539` (SDOT) vs. `75` (OSM) stall conflict → must flag conflict with provenance. |
| **Chinatown–ID** | `Intl Dist Merchants 27` (`616 6th Ave S`) | SDOT + PermitPoint `A728` + OSM `way/27183172` | Tagged `access=customers, fee=yes` (`Merchants Parking`); must render as restricted/customer parking, never unrestricted public parking. |

---

## 5. Licensing, Attribution & Redistribution Guardrails

- **Code vs. Data Licenses:** The project's MIT license applies strictly to repository software (`src/`, `frontend/`, `tests/`), **never** overriding upstream data licenses.
- **OpenStreetMap (ODbL 1.0):** Requires visible attribution `© OpenStreetMap contributors`. Keeping raw BBBike OSM snapshots and raw SDOT GeoJSON snapshots separated with field-level provenance avoids creating an accidental ODbL Derivative Database when mixing proprietary/commercial feeds or redistributing combined raw datasets.
- **City of Seattle / SDOT & GTFS Providers:** Display required King County Metro permission text, Sound Transit terms compliance, and City of Seattle Open Data attribution with snapshot timestamps. Never commit `data/raw/` datasets to Git.
