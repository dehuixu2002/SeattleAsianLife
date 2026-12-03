# SeattleAsianLife — Data Sources, Practical Acquisition & Contracts

**Status:** Pre-development verification complete; local-snapshot acquisition implemented for transportation sources (`examples/acquire_transportation.py`).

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
   - *Verified Extraction:* `routes.txt` (`route_type=3`), `trips.txt`, `stop_times.txt`, `stops.txt` (`6,244` usable `bus_stop` records). Static schedule associations only.
3. **Sound Transit Link Rail GTFS (`sound_transit_gtfs`) & Seattle GIS Station Points**
   - *URLs:* `https://gtfs.sound.obaweb.org/prod/40_gtfs.zip` (redirect target of `www.soundtransit.org/GTFS-rail/40_gtfs.zip`, ~3.2 MB ZIP) and `https://services.arcgis.com/ZOyb2t4B0UYuYNYH/arcgis/rest/services/Sound_Transit_Link_Light_Station_Point/FeatureServer/0`
   - *License & Attribution:* Sound Transit Open Transit Data Terms of Use (follow provider terms before redistributing Sound Transit data or derived records) / City of Seattle Open Data.
   - *Verified Extraction:* `routes.txt` (`route_type=0`), merging located parent stations (`51` usable `light_rail_station` records). Static locations and routes only.
4. **Seattle City GIS / SDOT — Bicycle Racks (`seattle_bike`)**
   - *URL:* `https://services.arcgis.com/ZOyb2t4B0UYuYNYH/ArcGIS/rest/services/Bicycle_Racks_CDL/FeatureServer/0` (~2.0 MB GeoJSON)
   - *License & Attribution:* City of Seattle Open Data Policy (`City of Seattle / SDOT`)
   - *Verified Extraction:* `OBJECTID`, `UNITID`, `UNITDESC`, `CURRENT_STATUS` (`INSVC`), `RACK_CAPACITY` (`3,824` usable `bicycle_rack` records, `17` invalid-coordinate review rows). Replaces earlier deprecated Socrata entries (`hgdw-64h3`, `cbyb-69xx`). Static right-of-way racks only.
5. **Seattle City GIS — Public Garages, Parking Lots & Street Parking (`seattle_offstreet`, `seattle_street`)**
   - *URLs:* `https://services.arcgis.com/ZOyb2t4B0UYuYNYH/ArcGIS/rest/services/Public_Garages_and_Parking_Lots/FeatureServer/1` (~329 KB GeoJSON) and `Parking_Features/FeatureServer/2` (~16 MB GeoJSON)
   - *License & Attribution:* City of Seattle Open Data Policy (`City of Seattle / SDOT`)
   - *Verified Extraction:* Off-street (`OBJECTID`, `FAC_TYPE`, `FAC_NAME`, `DEA_FACILITY_NAME`, `DEA_FACILITY_ADDRESS`, `DEA_STALLS`, `RTE_*`, `HRS_*`, `OUTOFSERV`: `20` garages + `7` surface lots, `672` unknown-type review rows); Street parking (`OBJECTID`, `UNITDESC`, `PARKING_CATEGORY`, `PEAK_HOUR`, `RPZ_ZONE`: `36,499` curb segments, `89` invalid-geometry review rows). Static metadata only—**no real-time parking vacancy**.
6. **OpenStreetMap Nominatim (`jsonv2`)**
   - *URL:* `https://nominatim.openstreetmap.org/search` (`format=jsonv2&addressdetails=1&extratags=1`, requires `User-Agent`, max 1 req/sec)
   - *License & Attribution:* **ODbL 1.0** (`© OpenStreetMap contributors`)
   - *Verified Fields:* `osm_type`, `osm_id`, `name`, `category`, `type`, `lat`, `lon`, `address`, `extratags` (`cuisine`, `opening_hours`, `phone`, `website`). Sparse price/menu coverage.

### Tier 2 — Requires Further Investigation

7. **SDOT `Metered Parking Rates` (`attu-rcw6`):** Catalog entry exists on `data.seattle.gov`; JSON schema returned empty/unconfirmed.

### Tier 3 — Optional / Unreliable / Deferred

8. **OpenStreetMap Overpass Bicycle Parking (`osm_bike`, `overpass-api.de`):** Adapter implemented and verified offline, while public Overpass servers returned `502 Gateway Timeout` / timeouts during live checks. Optional fallback snapshot (`python examples/acquire_transportation.py --source osm_bike`); do not double-count alongside `seattle_bike`.
9. **Deprecated SDOT Bike Racks Socrata Views (`hgdw-64h3`, `cbyb-69xx`):** Returned `404 Not found`; superseded by `Bicycle_Racks_CDL/FeatureServer/0`.
10. **SDOT `SDOT_Bike_Facilities` (`FeatureServer`):** Verified polyline bike lanes/trails only (optional P2 cycling routing, not point bike racks).
11. **Real-time Feeds (OneBusAway / GTFS-RT / Real-time Parking Sensors):** Unverified; deferred to Future Work.

---

## 2. Practical Initial Acquisition Strategy & Redistribution Rules

All raw downloads stay local under `data/raw/` (excluded from Git via `.gitignore` so large archives and third-party redistributions are not committed to the repository). Teammates reproduce local transportation snapshots with:

```bash
python examples/acquire_transportation.py
python examples/acquire_transportation.py --source osm_bike  # optional OSM fallback
```

| Domain | Practical Initial Snapshot Strategy |
| --- | --- |
| **Place Data** | Export/cache a bounded Seattle OpenStreetMap extract into `data/raw/`; communicate missing price fields explicitly. |
| **Food Inspections** | Download filtered Seattle CSV/JSON snapshot from King County `r878-4sxa` into `data/raw/`. |
| **Transit Stops** | Run `acquire_transportation.py` for `metro_gtfs` and `sound_transit_gtfs`, then load via `load_transportation_snapshot`. |
| **Bicycle Parking** | Primary: `seattle_bike` (`Bicycle_Racks_CDL/FeatureServer/0`) via `acquire_transportation.py`; optional fallback: `osm_bike` cached extract. |
| **Automobile Parking** | Run `acquire_transportation.py` for `seattle_offstreet` and `seattle_street`, then load via `load_transportation_snapshot`. |

---

## 3. Canonical DataFrame Dtypes, Units & Shared Interface Updates

Workstream A includes a small real bounded OSM snapshot with acquisition metadata,
attribution and [offline reproduction instructions](../data/raw/README.md).
Normalized outputs and review rows are in `data/processed/`; the
[shared helper handoff](./place_data_processing.md) documents behavior/findings.
This curated sample is not full Seattle coverage; all retained real records have
unknown numeric prices. Synthetic fixtures remain separate and unchanged.

All schemas, Pandas nullable dtype dictionaries (`PLACES_DTYPES`, `KING_COUNTY_RAW_DTYPES`, `INSPECTIONS_DTYPES`, `MATCHES_DTYPES`, `FACILITIES_DTYPES`), `TypedDict` contracts, and lightweight validators live in `src/SeattleAsianLife/models.py`:

- **Identifiers & codes preserve leading zeros:** `place_id`, `source_id`, `inspection_id`, `establishment_id`, `inspection_serial_num`, `zip_code`, `parcel_number`, and `route_ids` use Pandas nullable `"string"` dtype.
- **Nullable numerics & dates:** `latitude`, `longitude`, `price`, `inspection_score`, `violation_points`, `match_score` use `"Float64"`; `capacity` uses `"Int64"`; `inspection_date` uses `"datetime64[ns]"` in cleaned DataFrames and ISO `YYYY-MM-DD` strings in `InspectionEvent`.
- **Missing-value representation & strict JSON compliance:** Empty string `""` in CSV -> `pd.NA`/`pd.NaT` in Pandas DataFrames -> `None` (`null` in JSON) in public `TypedDict` returns. In `NearbyFacilitiesResult` and `AccessibilitySummary`, invalid `destination` and invalid/non-finite `radius_m` return `None` (`null` in JSON) rather than `NaN`/`pd.NA` or fabricated numbers.
- **Canonical distance unit:** **meters (`float`)** (`distance_m`, `radius_m`, `distance_unit = "meters"`); presentation conversions use `METERS_PER_KM = 1000.0` and `METERS_PER_MILE = 1609.344`.
- **UI integration (`AccessibilitySummary["source_availability"]`):** Reports per-category status (`"available"`, `"empty"`, `"not_loaded"`, `"error"`), `record_count`, and `nearby_count` across `"transit"`, `"bicycle_parking"`, and `"car_parking"`. Note that availability is tracked **per category** rather than per sub-source (e.g., if `seattle_offstreet` garages load while `seattle_street` street parking is absent or fails, `car_parking` still reports `"available"`/`"empty"` unless sub-source statuses are checked separately).

---

## 4. Synthetic Fixtures & Expected Outputs (`tests/fixtures/`)

All records in `tests/fixtures/` are **synthetic test fixtures** for offline parallel development and must never be presented as real businesses or official inspection results:

- `sample_places_raw.csv`, `sample_places_clean.csv`
- `sample_inspections_raw.csv`, `sample_inspections_clean.csv`
- `sample_matches.csv` (`confirmed`, `uncertain`, `unmatched`)
- `sample_facilities.csv` (all 6 `FACILITY_TYPES`, leading-zero `route_ids` `"044;049;070"`, missing capacity & rates)
- `expected_outputs.json`
