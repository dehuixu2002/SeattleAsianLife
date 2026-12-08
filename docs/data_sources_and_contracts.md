# SeattleAsianLife — Data Sources, Practical Acquisition & Contracts

**Status:** Live source verification complete; GTFS/SDOT local-snapshot acquisition implemented and merged into `main` via [PR #31](https://github.com/dehuixu2002/SeattleAsianLife/pull/31) (`examples/acquire_transportation.py`); offline OSM PBF & Parking Contract V2 proposed under Architecture V2 ([PR #32](https://github.com/dehuixu2002/SeattleAsianLife/pull/32), pending full team approval).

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
   - *Verified Extraction (merged in PR #31):* `routes.txt` (`route_type=3`), `trips.txt`, `stop_times.txt`, `stops.txt` (`6,244` usable `bus_stop` records). Static schedule associations only.
3. **Sound Transit Link Rail GTFS (`sound_transit_gtfs`) & Seattle GIS Station Points**
   - *URLs:* `https://gtfs.sound.obaweb.org/prod/40_gtfs.zip` (redirect target of `www.soundtransit.org/GTFS-rail/40_gtfs.zip`, ~3.2 MB ZIP) and `https://services.arcgis.com/ZOyb2t4B0UYuYNYH/arcgis/rest/services/Sound_Transit_Link_Light_Station_Point/FeatureServer/0`
   - *License & Attribution:* Sound Transit Open Transit Data Terms of Use (follow provider terms before redistributing Sound Transit data or derived records) / City of Seattle Open Data.
   - *Verified Extraction (merged in PR #31):* `routes.txt` (`route_type=0`), merging located parent stations (`51` usable `light_rail_station` records). Static locations and routes only.
4. **Seattle City GIS / SDOT — Bicycle Racks (`seattle_bike`)**
   - *URL:* `https://services.arcgis.com/ZOyb2t4B0UYuYNYH/ArcGIS/rest/services/Bicycle_Racks_CDL/FeatureServer/0` (~2.0 MB GeoJSON)
   - *License & Attribution:* City of Seattle Open Data Policy (`City of Seattle / SDOT`)
   - *Verified Extraction (merged in PR #31):* `OBJECTID`, `UNITID`, `UNITDESC`, `CURRENT_STATUS` (`INSVC`), `RACK_CAPACITY` (`3,824` usable `bicycle_rack` records, `17` invalid-coordinate review rows). Replaces earlier deprecated Socrata entries (`hgdw-64h3`, `cbyb-69xx`). Static right-of-way racks only.
5. **Seattle City GIS / SDOT — Public Garages, Parking Lots & Street Parking (`seattle_offstreet`, `seattle_street`)**
   - *URLs:* `https://services.arcgis.com/ZOyb2t4B0UYuYNYH/ArcGIS/rest/services/Public_Garages_and_Parking_Lots/FeatureServer/1` (~329 KB GeoJSON) and `Parking_Features/FeatureServer/2` (~16 MB GeoJSON)
   - *License & Attribution:* City of Seattle Open Data Policy (`City of Seattle / SDOT`)
   - *Verified Extraction (merged in PR #31):* Off-street (`OBJECTID`, `FAC_TYPE`, `FAC_NAME`, `DEA_FACILITY_NAME`, `DEA_FACILITY_ADDRESS`, `DEA_STALLS`, `RTE_*`, `HRS_*`, `OUTOFSERV`: `700` total rows = `20` active `parking_garage`, `7` active `car_parking_lot`, `1` `OUTOFSERV=Y`, plus `672` City business-license rows with `FAC_TYPE=None` comprising `622` deduplicated unknown-type candidates, `42` zero-stall non-facilities, and `8` duplicates); Street parking (`OBJECTID`, `UNITDESC`, `PARKING_CATEGORY`, `PEAK_HOUR`, `RPZ_ZONE`: `36,499` curb segments, `89` invalid-geometry review rows). Static metadata only — **no real-time parking vacancy**.
6. **OpenStreetMap — Offline BBBike Seattle Extract & Nominatim (`jsonv2`)**
   - *URLs:* BBBike Seattle PBF (`https://download.bbbike.org/osm/bbbike/Seattle/Seattle.osm.pbf`, ~66 MB, cached locally at `data/raw/osm/Seattle.osm.pbf`) and Nominatim Search API (`https://nominatim.openstreetmap.org/search`, `format=jsonv2&addressdetails=1&extratags=1`, requires `User-Agent`, max 1 req/sec)
   - *License & Attribution:* **ODbL 1.0** (`© OpenStreetMap contributors`) — **keep raw OSM extracts separate from SDOT/municipal tables unless ODbL Share-Alike / Derivative Database obligations are confirmed**; project MIT software license applies only to source code, not OSM data.
   - *Verified Fields (Places & Parking Feasibility Study):* `10,417` geolocated `amenity=parking` features extracted locally (`9,992` ways, `215` nodes, `210` relations); `parking` subtype present on 72.1%, whereas `access` is missing on 61.3% (`6,390`) and `fee` on 76.2% (`7,939`).

### Tier 2 — Candidate / Reference Sources Requiring Selective Filtering

7. **Overture Maps Places (`2026-10-21.0`):** STAC catalog verified (`taxonomy.primary`, replacing deprecated `categories.primary`); licensed primarily under **CDLA-Permissive-2.0** (`Apache 2.0` for Foursquare-derived records), offering future commercial-friendly enrichment without ODbL Share-Alike obligations when kept separate from OSM. Deferred from initial local pipeline due to sandboxed S3/DuckDB `httpfs` network restriction.
8. **PSRC Regional Parking Inventory (`2022-Parking-Summaries.xlsx`):** Covers Seattle CBD, U-District, Chinatown–ID, and adjacent districts via aerial imagery + field survey; distributes regional zone aggregates rather than facility-level POI coordinates, useful only as a macro reference baseline.
9. **SDOT `Metered Parking Rates` (`attu-rcw6`):** Catalog entry exists on `data.seattle.gov`; JSON schema returned empty/unconfirmed.

### Tier 3 — Optional / Unreliable / Deprecated / Deferred

10. **OpenStreetMap Overpass Bicycle Parking (`osm_bike`, `overpass-api.de`, `overpass.kumi.systems`, `overpass.private.coffee`):** Adapter implemented and verified offline in PR #31, while public Overpass servers returned `502 Gateway Timeout` / timeouts during live verification. Optional fallback snapshot (`python examples/acquire_transportation.py --source osm_bike`); do not double-count alongside `seattle_bike`. Ordinary tests and startup must **never** depend on live Overpass calls.
11. **Deprecated SDOT Bike Racks Socrata Views (`hgdw-64h3`, `cbyb-69xx`):** Direct Socrata endpoints returned `404 Not found`; superseded by `Bicycle_Racks_CDL/FeatureServer/0`.
12. **SDOT `SDOT_Bike_Facilities` (`FeatureServer`):** Verified polyline bike lanes/trails only (optional P2 cycling routing, not point bike racks).
13. **Real-time Feeds (OneBusAway / GTFS-RT / Real-time Parking Sensors):** Unverified; deferred to Future Work.

---

## 2. Practical Acquisition Strategy & Redistribution Rules

All raw downloads stay local under `data/raw/` (excluded from Git via `.gitignore` so large archives and third-party redistributions are not committed to the repository). Teammates reproduce local transportation snapshots with:

```bash
python examples/acquire_transportation.py
python examples/acquire_transportation.py --source osm_bike  # optional OSM fallback
```

| Domain | Practical Snapshot Strategy & Reproducibility |
| --- | --- |
| **Place Data (Wentao)** | Export/cache bounded Seattle OSM extract (`data/raw/osm/Seattle.osm.pbf` reusable where helpful); preserve missing prices as `pd.NA` and communicate sparse price coverage explicitly. |
| **Food Inspections (Evan)** | Download filtered Seattle CSV/JSON snapshot from King County `r878-4sxa` (`Public Domain`) into `data/raw/`. |
| **Transit Stops (David)** | Run `acquire_transportation.py` for `metro_gtfs` and `sound_transit_gtfs`, then load via `load_transportation_snapshot`. |
| **Bicycle Parking (David)** | Primary: `seattle_bike` (`Bicycle_Racks_CDL/FeatureServer/0`) via `acquire_transportation.py`; optional fallback: `osm_bike` cached extract. |
| **Automobile Parking (David)** | Run `acquire_transportation.py` for `seattle_offstreet` and `seattle_street` (`load_transportation_snapshot`); under **Architecture V2**, extend with offline BBBike Seattle OSM PBF extraction (`data/raw/osm/Seattle.osm.pbf`), SHA-256 + boundary manifests, optional `osmium`/`shapely`, and separate raw SDOT/OSM provenance layers. |

---

## 3. Canonical DataFrame Dtypes, Units, JSON Safety & Parking Contract V2

Workstream A now extracts evidence-reviewed Seattle places offline from the shared
BBBike PBF. Production snapshots, source manifests and generated datasets remain
local and gitignored; see [acquisition and reading](./place_data_processing.md) and
[actual validation findings](./place_data_validation.md). Complete datasets publish
through an atomic versioned manifest with checksum-verified artifacts. The nullable
place schema is unchanged, and unknown numeric prices remain unavailable.

All current schemas, Pandas nullable dtype dictionaries (`PLACES_DTYPES`, `KING_COUNTY_RAW_DTYPES`, `INSPECTIONS_DTYPES`, `MATCHES_DTYPES`, `FACILITIES_DTYPES`), `TypedDict` contracts, and validators live in `src/SeattleAsianLife/models.py`:

- **Identifiers & codes preserve leading zeros:** `place_id`, `source_id`, `inspection_id`, `establishment_id`, `inspection_serial_num`, `zip_code`, `parcel_number`, and `route_ids` use Pandas nullable `"string"` dtype (never integer/float).
- **Nullable numerics & dates:** `latitude`, `longitude`, `price`, `inspection_score`, `violation_points`, `match_score` use `"Float64"`; `capacity` uses `"Int64"`; `inspection_date` uses `"datetime64[ns]"` in cleaned DataFrames and ISO `YYYY-MM-DD` strings in `InspectionEvent`.
- **Missing-value representation & strict JSON compliance:** `""` in CSV -> `pd.NA`/`pd.NaT` in Pandas DataFrames -> `None` (`null` in JSON) in `TypedDict` and planned FastAPI REST responses (`allow_nan=False`). In `NearbyFacilitiesResult` and `AccessibilitySummary`, invalid `destination` and invalid/non-finite `radius_m` return `None` (`null` in JSON) rather than `NaN`/`pd.NA` or fabricated numbers.
- **Canonical distance unit:** **meters (`float`)** (`distance_m`, `radius_m`, `distance_unit = "meters"`); presentation conversions use `METERS_PER_KM = 1000.0` and `METERS_PER_MILE = 1609.344`.
- **Place `cuisine` representation & matching semantics:** `PLACES_COLUMNS["cuisine"]` remains a single nullable `"string"` (`str | None` in `PlaceRecord`, never a JSON/Python list). Multiple OSM cuisine tags are preserved as semicolon-separated normalized tokens (e.g., `"chinese;noodles"`, `"japanese;sushi"`). `search_places(..., cuisine=...)` normalizes whitespace and case (`NFKC` + `casefold`) and matches complete semicolon-delimited tokens while keeping query filtering single-valued (not splitting the query parameter on `";"` and ignoring empty tokens / nulls).
- **UI integration (`AccessibilitySummary["source_availability"]`):** Reports per-category status (`"available"`, `"empty"`, `"not_loaded"`, `"error"`), `record_count`, and `nearby_count` across `"transit"`, `"bicycle_parking"`, and `"car_parking"`. Availability is tracked **per category** rather than per sub-source (e.g., if `seattle_offstreet` garages load while `seattle_street` street parking fails or is absent, `car_parking` reports `"available"`/`"empty"`; planned `/api/v1/data-status` and manifest counts expose sub-source status separately).

### Proposed Parking Contract V2 Extension (Pending Team Approval)

To integrate multi-source off-street parking safely without collapsing uncertainty or access restrictions:

1. **Preserve existing 6 `FACILITY_TYPES` and add `offstreet_parking_unknown`:**
   - Existing (`models.py`): `bus_stop`, `light_rail_station`, `bicycle_rack`, `car_parking_lot`, `parking_garage`, `street_parking`.
   - Proposed V2: `offstreet_parking_unknown` (admits valid deduplicated SDOT business-licensed facilities lacking `FAC_TYPE`, without guessing garage vs. surface lot).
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

### Inspection attribution and snapshot timestamps

- Place-to-establishment confirmation requires normalized business name, street address, and city to agree. A known ZIP-code mismatch also blocks confirmation. Missing city, partial evidence, or a tie remains `uncertain` and is not used to display confirmed history.
- An establishment that moves keeps its King County `establishment_id`. Matching uses its latest dated inspection location as the latest location observed in this source. If equally recent rows disagree about the location, or multiple locations cannot be ordered because dates are missing, the establishment remains ambiguous. After a place matches the latest observed location, history may include older events for that establishment; each event keeps the address recorded for that event, so inspections are not rewritten to the place's current address. This is continuity by source establishment ID, not a claim that the business occupied the same address throughout its history.
- An inspection event is keyed by `establishment_id` plus `inspection_serial_num`. Rows for that event may contribute multiple violations, but they must agree on event-level details such as outcome, date, and address. If those fields conflict, the whole event is withheld from public history rather than choosing whichever row appeared first. A withheld event is not evidence of a satisfactory outcome.
- `retrieved_at` is an ISO 8601 UTC timestamp derived from the local snapshot file's modification time (`st_mtime`) when no actual retrieval timestamp was recorded. It is a filesystem-time proxy, not proof of when King County published the data or when a download occurred; copying or touching a file can change it. When a real fetch time is available, record that instead.

---

## 4. Synthetic Fixtures & Expected Outputs (`tests/fixtures/`)

All records in `tests/fixtures/` are **synthetic test fixtures** for offline parallel development and must never be presented as real businesses or official inspection results:

- `sample_places_raw.csv`, `sample_places_clean.csv`
- `sample_inspections_raw.csv`, `sample_inspections_clean.csv`
- `sample_matches.csv` (`confirmed`, `uncertain`, `unmatched`)
- `sample_facilities.csv` (all 6 `FACILITY_TYPES`, leading-zero `route_ids` `"044;049;070"`, missing capacity & rates)
- `expected_outputs.json`
