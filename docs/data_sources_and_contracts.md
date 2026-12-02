# SeattleAsianLife — Data Sources, Practical Acquisition & Contracts

**Status:** Live source verification complete; GTFS/SDOT local-snapshot acquisition implemented on open [PR #31](https://github.com/dehuixu2002/SeattleAsianLife/pull/31); offline OSM PBF & Parking Contract V2 proposed under Architecture V2 (pending team approval).

---

## 1. Source Verification Tiers

### Tier 1 — Confirmed Accessible & Schema-Verified

1. **Public Health – Seattle & King County Food Establishment Inspection Data (`r878-4sxa`)**
   - *URLs:* <https://data.kingcounty.gov/Health-Wellness/Food-Establishment-Inspection-Data/r878-4sxa> | `https://data.kingcounty.gov/resource/r878-4sxa.csv` (and `.json`)
   - *License & Attribution:* **Public Domain** (`Public Health - Seattle & King County`)
   - *Verified 20 Columns:* `name`, `program_identifier`, `inspection_date`, `classification`, `address`, `city`, `zip_code`, `inspection_type`, `inspection_score`, `inspection_result`, `inspection_closed_business`, `seating_range`, `risk_category`, `violation_type`, `violation_description`, `violation_points`, `grade`, `parcel_number`, `business_id`, `inspection_serial_num`.
   - *Limitations:* Multiple violation rows share one `inspection_serial_num`; dataset omits coordinates.
2. **King County Metro GTFS (`metro_gtfs`)**
   - *URL:* `https://metro.kingcounty.gov/GTFS/google_transit.zip` (verified live, ~10.8 MB ZIP)
   - *License & Attribution:* King County Metro Transit Data Terms of Use — required attribution: `"Transit scheduling, geographic, and real-time data provided by permission of King County."`
   - *Verified Extraction (PR #31):* `routes.txt` (`route_type=3`), `trips.txt`, `stop_times.txt`, `stops.txt` (`6,244` usable `bus_stop` records). Static schedule associations only.
3. **Sound Transit Link Rail GTFS (`sound_transit_gtfs`) & Seattle GIS Station Points**
   - *URLs:* `https://gtfs.sound.obaweb.org/prod/40_gtfs.zip` (redirect target of `www.soundtransit.org/GTFS-rail/40_gtfs.zip`, ~3.2 MB ZIP) and `https://services.arcgis.com/ZOyb2t4B0UYuYNYH/arcgis/rest/services/Sound_Transit_Link_Light_Station_Point/FeatureServer/0`
   - *License & Attribution:* Sound Transit Open Transit Data Terms of Use (follow provider terms before redistributing Sound Transit data or derived records) / City of Seattle Open Data.
   - *Verified Extraction (PR #31):* `routes.txt` (`route_type=0`), merging located parent stations (`51` usable `light_rail_station` records). Static locations and routes only.
4. **Seattle City GIS / SDOT — Bicycle Racks (`seattle_bike`)**
   - *URL:* `https://services.arcgis.com/ZOyb2t4B0UYuYNYH/ArcGIS/rest/services/Bicycle_Racks_CDL/FeatureServer/0` (~2.0 MB GeoJSON)
   - *License & Attribution:* City of Seattle Open Data Policy (`City of Seattle / SDOT`)
   - *Verified Extraction (PR #31):* `OBJECTID`, `UNITID`, `UNITDESC`, `CURRENT_STATUS` (`INSVC`), `RACK_CAPACITY` (`3,824` usable `bicycle_rack` records, `17` invalid-coordinate review rows). Replaces earlier deprecated Socrata entries (`hgdw-64h3`, `cbyb-69xx`). Static right-of-way racks only.
5. **Seattle City GIS / SDOT — Public Garages, Parking Lots & Street Parking (`seattle_offstreet`, `seattle_street`)**
   - *URLs:* `https://services.arcgis.com/ZOyb2t4B0UYuYNYH/ArcGIS/rest/services/Public_Garages_and_Parking_Lots/FeatureServer/1` (~329 KB GeoJSON) and `Parking_Features/FeatureServer/2` (~16 MB GeoJSON)
   - *License & Attribution:* City of Seattle Open Data Policy (`City of Seattle / SDOT`)
   - *Verified Extraction (PR #31):* Off-street (`700` total rows: `20` active `parking_garage`, `7` active `car_parking_lot`, `1` `OUTOFSERV=Y`, plus `672` City business-license rows with `FAC_TYPE=None` comprising `622` deduplicated unknown-type candidates, `42` zero-stall non-facilities, and `8` duplicates); Street parking (`36,499` curb segments, `89` invalid-geometry review rows). Static metadata only — **no real-time parking vacancy**.
6. **OpenStreetMap — Offline BBBike Seattle Extract & Nominatim (`jsonv2`)**
   - *URLs:* BBBike Seattle PBF (`https://download.bbbike.org/osm/bbbike/Seattle/Seattle.osm.pbf`, ~66 MB, cached locally at `data/raw/osm/Seattle.osm.pbf`) and Nominatim Search API (`https://nominatim.openstreetmap.org/search`, `format=jsonv2&addressdetails=1&extratags=1`, requires `User-Agent`, max 1 req/sec)
   - *License & Attribution:* **ODbL 1.0** (`© OpenStreetMap contributors`) — **keep raw OSM extracts separate from SDOT/municipal tables unless ODbL Share-Alike / Derivative Database obligations are confirmed**; project MIT software license applies only to source code, not OSM data.
   - *Verified Fields (Places & Parking Feasibility Study):* `10,417` geolocated `amenity=parking` features extracted locally (`9,992` ways, `215` nodes, `210` relations); `parking` subtype present on 72.1%, whereas `access` is missing on 61.3% (`6,390`) and `fee` on 76.2% (`7,939`).

### Tier 2 — Candidate / Reference Sources Requiring Selective Filtering

7. **Overture Maps Places (`2026-10-21.0`):** STAC catalog verified (`taxonomy.primary`, replacing deprecated `categories.primary`); licensed primarily under **CDLA-Permissive-2.0** (`Apache 2.0` for Foursquare-derived records), offering future commercial-friendly enrichment without ODbL Share-Alike obligations when kept separate from OSM. Deferred from initial local pipeline due to sandboxed S3/DuckDB `httpfs` restriction.
8. **PSRC Regional Parking Inventory (`2022-Parking-Summaries.xlsx`):** Covers Seattle CBD, U-District, Chinatown–ID, and adjacent districts via aerial imagery + field survey; distributes regional zone aggregates rather than facility-level POI coordinates, useful only as a macro reference baseline.
9. **SDOT `Metered Parking Rates` (`attu-rcw6`):** Catalog entry exists on `data.seattle.gov`; JSON schema returned empty/unconfirmed.

### Tier 3 — Unreliable / Deprecated / Deferred

10. **Public Overpass API Servers (`overpass-api.de`, `overpass.kumi.systems`, `overpass.private.coffee`):** Returned `502 Gateway Timeout` or request timeouts during live verification. Ordinary tests and application startup must **never** depend on live Overpass calls; `osm_bike` uses a cached local snapshot only as an optional fallback alongside `seattle_bike` (do not double-count).
11. **Deprecated SDOT Bike Racks (`hgdw-64h3`, `cbyb-69xx`):** Direct Socrata endpoints returned `404 Not found`; superseded by `Bicycle_Racks_CDL/FeatureServer/0`.
12. **SDOT `SDOT_Bike_Facilities` (`FeatureServer`):** Polyline bike lanes/trails only (optional P2 routing).
13. **Real-time Feeds (OneBusAway / GTFS-RT / Real-time Parking Sensors):** Unverified; deferred to Future Work.

---

## 2. Practical Acquisition Strategy & Licensing Boundaries

All downloaded snapshots reside under `data/raw/` (gitignored via `.gitignore` so third-party archives are never committed or publicly redistributed in Git).

| Domain | Practical Snapshot Strategy & Reproducibility |
| --- | --- |
| **Place Data (Wentao)** | Export/cache bounded Seattle OSM extract (`data/raw/osm/Seattle.osm.pbf` reusable where helpful); preserve missing prices as `pd.NA`. |
| **Food Inspections (Evan)** | Download filtered Seattle CSV/JSON snapshot from King County `r878-4sxa` (`Public Domain`) into `data/raw/`. |
| **Transit & Bike & SDOT Parking (David)** | Run `examples/acquire_transportation.py` (PR #31) to publish immutable versioned snapshots + atomic SHA-256 manifests under `data/raw/transportation/`. |
| **Offline OSM Parking (David — V2)** | Reuse `data/raw/osm/Seattle.osm.pbf` (or download from BBBike), verify SHA-256 & Seattle geographic bounds, keep extraction dependencies (`osmium`/`shapely`) optional, and retain raw OSM and SDOT snapshots in separate provenance-tracked layers. |

---

## 3. Canonical DataFrame Dtypes, Units, JSON Safety & Parking Contract V2

All current schemas, Pandas nullable dtype dictionaries (`PLACES_DTYPES`, `KING_COUNTY_RAW_DTYPES`, `INSPECTIONS_DTYPES`, `MATCHES_DTYPES`, `FACILITIES_DTYPES`), `TypedDict` contracts, and validators live in `src/SeattleAsianLife/models.py`:

- **Identifiers & codes preserve leading zeros:** `place_id`, `source_id`, `inspection_id`, `establishment_id`, `inspection_serial_num`, `zip_code`, `parcel_number`, and `route_ids` use Pandas nullable `"string"` dtype (never integer/float).
- **Nullable numerics & dates:** `latitude`, `longitude`, `price`, `inspection_score`, `violation_points`, `match_score` use `"Float64"`; `capacity` uses `"Int64"`; `inspection_date` uses `"datetime64[ns]"` in cleaned DataFrames and ISO `YYYY-MM-DD` strings in `InspectionEvent`.
- **Missing-value representation & strict JSON compliance:** `""` in CSV -> `pd.NA`/`pd.NaT` in Pandas DataFrames -> `None` (`null` in JSON) in `TypedDict` and FastAPI REST responses (`allow_nan=False`). In `NearbyFacilitiesResult` and `AccessibilitySummary`, invalid `destination` and invalid/non-finite `radius_m` return `None` (`null` in JSON).
- **Canonical distance unit:** **meters (`float`)** (`distance_m`, `radius_m`, `distance_unit = "meters"`); UI display converts using `METERS_PER_KM = 1000.0` and `METERS_PER_MILE = 1609.344`.
- **Category-level `source_availability`:** `AccessibilitySummary["source_availability"]` tracks `"transit"`, `"bicycle_parking"`, and `"car_parking"` (`available` | `empty` | `not_loaded` | `error`, with `record_count` and `nearby_count`). Sub-sources within a category share that category status; `/api/v1/data-status` exposes per-manifest sub-source details.

### Proposed Parking Contract V2 Extension (Pending Team Approval)

To integrate multi-source off-street parking safely without collapsing uncertainty or access restrictions:

1. **Preserve existing 6 `FACILITY_TYPES` and add `offstreet_parking_unknown`:**
   - Existing: `bus_stop`, `light_rail_station`, `bicycle_rack`, `car_parking_lot`, `parking_garage`, `street_parking`.
   - New: `offstreet_parking_unknown` (admits valid deduplicated SDOT business-licensed facilities lacking `FAC_TYPE`, without guessing garage vs. surface lot).
2. **Separate orthogonal attributes:**
   - `access_status`: `public` | `permissive` | `customers` | `permit` | `private` | `prohibited` | `unknown` (**never infer `public` from missing tags, business licenses, or stall capacity alone**).
   - `verification_status`: `source_verified` | `cross_source_matched` | `manually_verified` | `unverified` | `conflict_flagged`.
   - `pricing_status`: `paid` | `free` | `free_with_validation` | `unknown` (missing `parking_rate` stays `unknown`, never displayed as free).
   - `source_provenance` & conflict tracking: retain separate SDOT and OSM identifiers, timestamps, and conflicting values (`capacity`, `access`, `parking_rate`, `classification`) rather than silently overwriting.
3. **Public recommendation & display safeguards:**
   - Exclude `private` and `prohibited` facilities from public parking recommendations.
   - Display `customers` parking clearly as customer-restricted rather than unrestricted public parking.
   - Present static `capacity` explicitly as snapshot stall capacity, never real-time open spaces.
   - Hide `unverified` parking by default in UI layers.

---

## 4. Synthetic Fixtures & Expected Outputs (`tests/fixtures/`)

All records in `tests/fixtures/` are **synthetic test fixtures** for offline parallel development and must never be presented as real businesses or official inspection results:

- `sample_places_raw.csv` (8 rows: duplicates, whitespace, missing price, missing coordinates, Northgate isolated place)
- `sample_places_clean.csv` (7 normalized rows matching `PLACES_COLUMNS`)
- `sample_inspections_raw.csv` (6 King County 20-column rows: multi-violation `PFE-SER-2026-01`, historical `PFE-SER-2025-09`, clean `PFE-SER-2026-02`, uncertain `PFE-SYN-1006`, unmatched `PFE-SYN-9999`)
- `sample_inspections_clean.csv` (6 normalized rows matching `INSPECTIONS_COLUMNS`)
- `sample_matches.csv` (`confirmed`, `uncertain`, `unmatched`)
- `sample_facilities.csv` (all 6 `FACILITY_TYPES`, leading-zero `route_ids` `"044;049;070"`, missing capacity & rates)
- `expected_outputs.json` (deterministic expected outputs for `search_places`, `get_inspection_history`, `get_destination_accessibility`)
