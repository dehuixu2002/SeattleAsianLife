# SeattleAsianLife — Data Sources, Practical Acquisition & Contracts

**Status:** Pre-development verification complete; local-snapshot acquisition prioritized for initial implementation.

---

## 1. Source Verification Tiers

### Tier 1 — Confirmed Accessible & Schema-Verified

1. **Public Health – Seattle & King County Food Establishment Inspection Data (`r878-4sxa`)**
   - *URLs:* <https://data.kingcounty.gov/Health-Wellness/Food-Establishment-Inspection-Data/r878-4sxa> | `https://data.kingcounty.gov/resource/r878-4sxa.csv` (and `.json`)
   - *License & Attribution:* **Public Domain** (`Public Health - Seattle & King County`)
   - *Verified 20 Columns:* `name`, `program_identifier`, `inspection_date`, `classification`, `address`, `city`, `zip_code`, `inspection_type`, `inspection_score`, `inspection_result`, `inspection_closed_business`, `seating_range`, `risk_category`, `violation_type`, `violation_description`, `violation_points`, `grade`, `parcel_number`, `business_id`, `inspection_serial_num`.
   - *Limitations:* Multiple violation rows share one `inspection_serial_num`; dataset omits coordinates.
2. **Seattle City GIS — Public Garages, Parking Lots & Parking Features**
   - *URLs:* `https://services.arcgis.com/ZOyb2t4B0UYuYNYH/arcgis/rest/services/Public_Garages_and_Parking_Lots/FeatureServer/1` and `Parking_Features/FeatureServer` (layers `0: Parking Facilities`, `2: Street Parking`, `4: Parking Signs`)
   - *License & Attribution:* City of Seattle Open Data
   - *Verified Fields:* `OBJECTID`, `FAC_NAME`, `DEA_FACILITY_NAME`, `DEA_FACILITY_ADDRESS`, `FAC_TYPE`, `DEA_STALLS`, `HRS_MONFRI`, `HRS_SAT`, `HRS_SUN`, `RTE_1HR`, GeoJSON Point coordinates.
   - *Limitations:* Static locations, stall capacities, hours, and rates only; **no real-time parking vacancy**.
3. **Seattle City GIS — Sound Transit Link Light Rail Station Points**
   - *URL:* `https://services.arcgis.com/ZOyb2t4B0UYuYNYH/arcgis/rest/services/Sound_Transit_Link_Light_Station_Point/FeatureServer/0`
   - *License & Attribution:* City of Seattle / Sound Transit Open Data
   - *Verified Fields:* `OBJECTID`, `NAME`, `STATION`, `LINK_TYPE`, `STATUS`, GeoJSON Point coordinates.
4. **OpenStreetMap Nominatim (`jsonv2`)**
   - *URL:* `https://nominatim.openstreetmap.org/search` (`format=jsonv2&addressdetails=1&extratags=1`, requires `User-Agent`, max 1 req/sec)
   - *License & Attribution:* **ODbL 1.0** (`© OpenStreetMap contributors`)
   - *Verified Fields:* `osm_type`, `osm_id`, `name`, `category`, `type`, `lat`, `lon`, `address`, `extratags` (`cuisine`, `opening_hours`, `phone`, `website`).
   - *Limitations:* Sparse price/menu coverage; rate-limited (not suitable for uncached live bulk scraping).

### Tier 2 — Confirmed Accessible Archives (Schema Pending Local Extraction)

5. **King County Metro GTFS (`google_transit.zip`)** — `https://metro.kingcounty.gov/GTFS/google_transit.zip` (HTTP 200, ~10.8 MB ZIP, updated `Mon, 23 Nov 2026`). Standard GTFS `stops.txt` / `routes.txt` expected; exact Seattle subset extraction deferred to local snapshot build.
6. **Sound Transit Link Rail GTFS (`40_gtfs.zip`)** — `https://www.soundtransit.org/GTFS-rail/40_gtfs.zip` (HTTP 200, ~3.2 MB ZIP, updated `Tue, 10 Nov 2026`). Static schedules/stops only.

### Tier 3 — Requires Further Investigation

7. **SDOT Bike Racks (`hgdw-64h3`, `cbyb-69xx`):** Direct Socrata API/CSV endpoints returned `404 Not found`.
8. **SDOT `Metered Parking Rates` (`attu-rcw6`):** Catalog entry exists; JSON schema returned empty/unconfirmed.

### Tier 4 — Optional / Unreliable / Deferred

9. **Public Overpass Servers (`overpass-api.de`, `overpass.kumi.systems`):** Returned `502 Gateway Timeout` / request timeout during testing; use pre-fetched local OSM extracts instead of live runtime calls.
10. **SDOT `SDOT_Bike_Facilities` (`FeatureServer`):** Verified polyline bike lanes/trails only (optional P2 cycling routing, not point bike racks).
11. **Real-time Feeds (OneBusAway / GTFS-RT / Real-time Parking Sensors):** Unverified; deferred to Future Work.

---

## 2. Practical Initial Acquisition Strategy (Local Snapshot First)

To keep the MVP reproducible, fast, and immune to external rate limits or 502 outages:

| Domain | Practical Initial Snapshot Strategy |
| --- | --- |
| **Place Data** | Export/cache a bounded Seattle OpenStreetMap extract (via Nominatim or curated OSM JSON/CSV extract) into `data/raw/places_seattle.*`; communicate missing price fields explicitly. |
| **Food Inspections** | Download filtered Seattle CSV/JSON snapshot from King County `r878-4sxa` into `data/raw/inspections_seattle.csv`. |
| **Transit Stops** | Extract `stops.txt` and stop-to-route mappings from `google_transit.zip` (King County Metro) and `40_gtfs.zip` / Seattle GIS `Sound_Transit_Link_Light_Station_Point` into `data/raw/transit_stops.csv`. |
| **Bicycle Parking** | Download/cache **both** OpenStreetMap `amenity=bicycle_parking` extract and any verified SDOT/Seattle GIS bike rack export as dual local backups (`data/raw/`). |
| **Automobile Parking** | Export GeoJSON/CSV from Seattle City GIS `Public_Garages_and_Parking_Lots/FeatureServer/1` and `Parking_Features/FeatureServer` layers `0`/`2` into `data/raw/parking_seattle.csv`. |

---

## 3. Canonical DataFrame Dtypes, Units & Missing Semantics

All schemas, Pandas nullable dtype dictionaries (`PLACES_DTYPES`, `KING_COUNTY_RAW_DTYPES`, `INSPECTIONS_DTYPES`, `MATCHES_DTYPES`, `FACILITIES_DTYPES`), `TypedDict` contracts, and lightweight validators live in `src/SeattleAsianLife/models.py`:

- **Identifiers & codes preserve leading zeros:** `place_id`, `source_id`, `inspection_id`, `establishment_id`, `inspection_serial_num`, `zip_code`, `parcel_number`, and `route_ids` use Pandas nullable `"string"` dtype (never integer/float).
- **Nullable numerics & dates:** `latitude`, `longitude`, `price`, `inspection_score`, `violation_points`, `match_score` use `"Float64"`; `capacity` uses `"Int64"`; `inspection_date` uses `"datetime64[ns]"` in cleaned DataFrames and ISO `YYYY-MM-DD` strings in `InspectionEvent`.
- **Missing-value representation:** Empty string `""` in CSV -> `pd.NA` / `pd.NaT` in Pandas DataFrames -> `None` in public `TypedDict` returns.
- **Canonical distance unit:** **meters (`float`)** (`distance_m`, `radius_m`, `distance_unit = "meters"`); presentation conversions use `METERS_PER_KM = 1000.0` and `METERS_PER_MILE = 1609.344`.

### Inspection attribution and snapshot timestamps

- Place-to-establishment confirmation requires normalized business name, street address, and city to agree. A known ZIP-code mismatch also blocks confirmation. Missing city, partial evidence, or a tie remains `uncertain` and is not used to display confirmed history.
- An establishment that moves keeps its King County `establishment_id`. Matching uses its latest dated inspection location as the latest location observed in this source. If equally recent rows disagree about the location, or multiple locations cannot be ordered because dates are missing, the establishment remains ambiguous. After a place matches the latest observed location, history may include older events for that establishment; each event keeps the address recorded for that event, so inspections are not rewritten to the place's current address. This is continuity by source establishment ID, not a claim that the business occupied the same address throughout its history.
- An inspection event is keyed by `establishment_id` plus `inspection_serial_num`. Rows for that event may contribute multiple violations, but they must agree on event-level details such as outcome, date, and address. If those fields conflict, the whole event is withheld from public history rather than choosing whichever row appeared first. A withheld event is not evidence of a satisfactory outcome.
- `retrieved_at` is an ISO 8601 UTC timestamp derived from the local snapshot file's modification time (`st_mtime`) when no actual retrieval timestamp was recorded. It is a filesystem-time proxy, not proof of when King County published the data or when a download occurred; copying or touching a file can change it. When a real fetch time is available, record that instead.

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
