# SeattleAsianLife — Data Sources, Verified Schemas & Shared Contracts

**Status:** Verified against live endpoints during pre-development audit; final snapshot/acquisition strategy to be confirmed by Data Engineering (`Yan15T`) and Technical Lead (`dehuixu2002`).

---

## 1. Confirmed Accessible Data Sources

### Source 1 — OpenStreetMap (Places & Candidate Bicycle/Parking Tags)

- **Portal:** <https://www.openstreetmap.org/>
- **Verified Accessible Endpoint:** Nominatim Search API (<https://nominatim.openstreetmap.org/search>, `format=jsonv2&addressdetails=1&extratags=1` with descriptive `User-Agent`, max 1 req/sec).
- **Overpass API Observation:** Public Overpass servers (`overpass-api.de`, `overpass.kumi.systems`) returned `502 Gateway Timeout` / timeouts under heavy load during verification. Local Seattle OSM snapshots or bounded retry logic are required for reliable offline/test execution.
- **License & Attribution:** **ODbL 1.0** (`© OpenStreetMap contributors`).
- **Observed Fields:** `osm_type`, `osm_id`, `name`, `category`, `type`, `lat`, `lon`, `address` (`house_number`, `road`, `city`, `postcode`), `extratags` (`cuisine`, `opening_hours`, `phone`, `website`), plus `amenity=bicycle_parking` (`capacity`, `bicycle_parking`) and `amenity=parking`.

### Source 2 — Public Health – Seattle & King County Food Establishment Inspection Data (`r878-4sxa`)

- **Portal & API:** <https://data.kingcounty.gov/Health-Wellness/Food-Establishment-Inspection-Data/r878-4sxa> | `https://data.kingcounty.gov/resource/r878-4sxa.json` (and `.csv`)
- **License & Attribution:** **Public Domain** (`Public Health - Seattle & King County`).
- **Verified 20 Columns:** `name`, `program_identifier`, `inspection_date`, `classification`, `address`, `city`, `zip_code`, `inspection_type`, `inspection_score`, `inspection_result`, `inspection_closed_business`, `seating_range`, `risk_category`, `violation_type`, `violation_description`, `violation_points`, `grade`, `parcel_number`, `business_id`, `inspection_serial_num`.
- **Limitations:** Multiple violation rows share one `inspection_serial_num`; dataset omits latitude/longitude; historical dates do not guarantee current safety.

### Source 3 — King County Metro GTFS (Bus Stops & Routes)

- **Verified Endpoint:** `https://metro.kingcounty.gov/GTFS/google_transit.zip` (HTTP 200 verified, ~10.8 MB ZIP, updated `Mon, 23 Nov 2026`).
- **Expected Standard GTFS Files & Fields:** `stops.txt` (`stop_id`, `stop_name`, `stop_lat`, `stop_lon`), `routes.txt` (`route_id`, `route_short_name`, `route_long_name`), `trips.txt`, `stop_times.txt`.
- **Attribution & Scope:** King County Metro attribution. Static stop/route schedules only (no live arrivals).

### Source 4 — Sound Transit Link Rail GTFS & Seattle GIS Station Points

- **Verified Endpoints:**
  - `https://www.soundtransit.org/GTFS-rail/40_gtfs.zip` (HTTP 200 verified, ~3.2 MB ZIP, updated `Tue, 10 Nov 2026`).
  - Seattle City GIS `Sound_Transit_Link_Light_Station_Point` (`https://services.arcgis.com/ZOyb2t4B0UYuYNYH/arcgis/rest/services/Sound_Transit_Link_Light_Station_Point/FeatureServer/0`, Point geometry: `OBJECTID`, `NAME`, `STATION`, `LINK_TYPE`, `STATUS`).
- **Attribution & Scope:** Sound Transit / City of Seattle Open Data. Static station locations and rail lines only.

### Source 5 — Seattle City GIS Public Garages, Parking Lots & Parking Features

- **Portal:** <https://data-seattlecitygis.opendata.arcgis.com/>
- **Verified Endpoints:**
  - `https://services.arcgis.com/ZOyb2t4B0UYuYNYH/arcgis/rest/services/Public_Garages_and_Parking_Lots/FeatureServer/1` (GeoJSON Point geometry verified: `OBJECTID`, `FAC_NAME`, `DEA_FACILITY_NAME`, `DEA_FACILITY_ADDRESS`, `FAC_TYPE`, `DEA_STALLS`, `HRS_MONFRI`, `HRS_SAT`, `HRS_SUN`, `RTE_1HR`, etc.).
  - `https://services.arcgis.com/ZOyb2t4B0UYuYNYH/arcgis/rest/services/Parking_Features/FeatureServer` (layers `0: Parking Facilities`, `2: Street Parking`, `4: Parking Signs`).
- **Attribution & Scope:** City of Seattle Open Data. Static facility metadata and stall counts only—**never** real-time parking vacancy.

---

## 2. Candidate / Backup Transportation Sources

- **SDOT Bike Racks (`data.seattle.gov` catalog `hgdw-64h3`, `cbyb-69xx`):** Direct Socrata JSON/CSV endpoints returned `404 Not found` during verification. **Backup strategy:** download and cache **both** OpenStreetMap `amenity=bicycle_parking` and a verified SDOT/Seattle GIS bike rack export (if located on `data-seattlecitygis.opendata.arcgis.com`) as dual local backup files in `data/raw/`.
- **SDOT `SDOT_Bike_Facilities` (`FeatureServer`):** Verified as polyline bike lanes/trails rather than point bicycle racks; candidate for future P2 cycling-network routing.
- **SDOT `Metered Parking Rates` (`attu-rcw6`) / Curbspace Blockfaces:** Candidate requiring further schema inspection.
- **Real-time Feeds (OneBusAway / GTFS-RT / Real-time Parking Sensors):** Unconfirmed and explicitly deferred to Future Work.

---

## 3. Synthetic Test Fixtures (`tests/fixtures/`)

All records in `tests/fixtures/` are **synthetic test fixtures** created strictly for offline contract testing and parallel development:

- `tests/fixtures/sample_places_raw.csv`
- `tests/fixtures/sample_inspections_raw.csv`
- `tests/fixtures/sample_places_clean.csv`
- `tests/fixtures/sample_matches.csv`
- `tests/fixtures/sample_facilities.csv` (covers all 6 `FACILITY_TYPES`: `bus_stop`, `light_rail_station`, `bicycle_rack`, `car_parking_lot`, `parking_garage`, `street_parking`)
