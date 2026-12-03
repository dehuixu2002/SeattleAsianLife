# SeattleAsianLife — Functional Specification

**Course:** CSE 583 — Software Development for Data Scientists  
**Team:** David Xu, Evan Fan, Johnson Zhang, Wentao Yan  
**Status:** Draft for team review

## 1. Background

SeattleAsianLife is a software tool designed to help users discover Asian restaurants, cafés, grocery stores, and cultural destinations in Seattle while evaluating how conveniently each destination can be reached.

Information about local businesses and urban mobility is often distributed across multiple platforms. Users may need to consult separate sources for business locations, prices, menus, official food safety inspection records, transit stops, bicycle parking, and automobile parking options.

Our project aims to integrate place, food safety, and transportation accessibility datasets into a searchable guide that helps users make informed destination choices based on:

- Destination information (category, cuisine, address, hours, and website when available).
- Budget constraints when reliable price information exists.
- Official food safety inspection history and source-attributed findings.
- Geographic proximity from campus or a chosen starting location.
- Transportation accessibility across walking, cycling, public transit, and driving.

The system must clearly communicate the availability, update status, and limitations of all underlying datasets rather than assuming missing records indicate affordability, food safety, or open parking capacity.

## 2. User Profile

### Primary users

- University of Washington (UW) undergraduate and graduate students walking from campus dormitories, libraries, or engineering buildings between classes in search of affordable and nearby Asian restaurants, cafés, and grocery stores.
- Students commuting by bicycle who need to know where nearby bicycle racks or designated bike parking facilities are located relative to destinations.
- Students and residents relying on King County Metro buses and Sound Transit Link light rail who want to evaluate nearby stops, station proximity, and supported route information.
- Users traveling by car for group dinners or family grocery shopping who need nearby public parking lots, garages, or street parking details including rates, hours, and restrictions when available.
- International students, newcomers, and visitors unfamiliar with Seattle's neighborhoods, public food inspection terminology, and regional transportation infrastructure.

Most users are familiar with websites, smartphones, search engines, and online maps. However, they may have limited knowledge of official food safety inspection records and public municipal datasets. Users should not need programming experience to understand the information presented by the application.

### Secondary users

- Project maintainers and data curators responsible for importing, validating, normalizing, matching, and updating place, food safety inspection, and transportation facility datasets.
- These users are expected to have basic familiarity with structured data, spreadsheets, or Python.

## 3. Data Sources

The following datasets were evaluated for the initial implementation. Confirmed sources were verified as live and accessible during pre-development setup; candidate sources require further verification or snapshotting before production use.

### 3.1 Place Information (Confirmed Source)

- **Confirmed source:** [OpenStreetMap](https://www.openstreetmap.org/)
  - *Verified access:* Nominatim Search API (`https://nominatim.openstreetmap.org/search`, `format=jsonv2`, requiring a descriptive `User-Agent` and 1 req/sec rate limit). Public Overpass endpoints (`overpass-api.de`, `overpass.kumi.systems`) were observed returning `502 Gateway Timeout` / timeouts under heavy load, so local Seattle snapshots or bounded retry logic should be used for reliable acquisition.
  - *License & attribution:* Open Database License (**ODbL 1.0**); attribution required: `© OpenStreetMap contributors`.

The place dataset provides available attributes such as:

- Place name, category, and cuisine or business type
- Street address, city, and postal code
- Geographic coordinates (`latitude`, `longitude`)
- Website and opening hours, when available
- Source identifier (`osm_type`/`osm_id`)

Prices, menus, seating capacity, and other optional attributes are frequently absent in OpenStreetMap and may be incomplete or outdated.

### 3.2 Food Safety Inspection Information (Confirmed Source)

- **Confirmed source:** [Public Health – Seattle & King County, Food Establishment Inspection Data (`r878-4sxa`)](https://data.kingcounty.gov/Health-Wellness/Food-Establishment-Inspection-Data/r878-4sxa)
  - *Verified access:* Socrata JSON/CSV API (`https://data.kingcounty.gov/resource/r878-4sxa.json` and `.csv`), containing 2021–present records (~112,000+ rows).
  - *License & attribution:* **Public Domain**; attribution: `Public Health - Seattle & King County`.

Verified fields include:

- Establishment name, `business_id`, `program_identifier`, address, city, `zip_code`, and `parcel_number`
- `inspection_date`, `inspection_serial_num`, `inspection_type`, `inspection_result`, `inspection_score`, `grade`, and `inspection_closed_business`
- `violation_type`, `violation_description`, and `violation_points`

A single inspection (`inspection_serial_num`) may span multiple rows when multiple violations are cited, and this dataset does not include latitude/longitude coordinates. Historical inspection results describe conditions observed on specific dates and do not guarantee current food safety.

### 3.3 Transportation and Accessibility Information

#### Confirmed Accessible Transportation Sources

1. **King County Metro GTFS (Bus Transit)**
   - *URL:* `https://metro.kingcounty.gov/GTFS/google_transit.zip` (verified accessible, ~10.8 MB ZIP archive; 6,244 bus stops extracted in local validation).
   - *Coverage & fields:* King County bus stops (`stops.txt`: `stop_id`, `stop_name`, `stop_lat`, `stop_lon`), routes (`routes.txt`: `route_id`, `route_type=3`), and `trips.txt`/`stop_times.txt` associations.
   - *Attribution & limits:* Required attribution: `"Transit scheduling, geographic, and real-time data provided by permission of King County."` Static stop/route associations only, not real-time bus arrivals.
2. **Sound Transit Link Rail GTFS & Seattle GIS Light Rail Station Layer**
   - *URLs:* `https://gtfs.sound.obaweb.org/prod/40_gtfs.zip` (redirect target of `www.soundtransit.org/GTFS-rail/40_gtfs.zip`, ~3.2 MB ZIP; 51 Link light rail stations extracted) and Seattle City GIS `Sound_Transit_Link_Light_Station_Point` (`FeatureServer/0`).
   - *Coverage & attribution:* Puget Sound / Seattle Link light rail stations; follow Sound Transit Open Transit Data Terms of Use before redistributing Sound Transit data or derived records. Static station locations and routes, not real-time arrivals.
3. **Seattle City GIS / SDOT — Bicycle Racks (`Bicycle_Racks_CDL`)**
   - *URL:* `https://services.arcgis.com/ZOyb2t4B0UYuYNYH/ArcGIS/rest/services/Bicycle_Racks_CDL/FeatureServer/0` (verified GeoJSON Point endpoint; 3,824 in-service racks and 17 invalid-coordinate review rows observed on Dec 1, 2026).
   - *Verified fields & limits:* `OBJECTID`, `UNITID`, `UNITDESC`, `CURRENT_STATUS` (`INSVC`), `RACK_CAPACITY`. Replaces deprecated Socrata catalog entries (`hgdw-64h3`, `cbyb-69xx`, which return 404). Covers SDOT right-of-way racks only (no guarantee of UW campus or private racks; capacity is static, not real-time occupancy).
4. **Seattle City GIS — Public Garages, Parking Lots & Street Parking Features**
   - *Portal:* [Seattle GIS Open Data](https://data-seattlecitygis.opendata.arcgis.com/) / City of Seattle ArcGIS Online (`Public_Garages_and_Parking_Lots/FeatureServer/1` and `Parking_Features/FeatureServer/2`).
   - *Verified access & fields:* Live GeoJSON endpoints verified returning `OBJECTID`, `FAC_NAME` / `DEA_FACILITY_NAME`, `DEA_FACILITY_ADDRESS`, `FAC_TYPE`, `DEA_STALLS`, `HRS_MONFRI`, `HRS_SAT`, `HRS_SUN`, `RTE_1HR`–`RTE_ALLDAY`, `OUTOFSERV` (20 garages and 7 surface lots; 672 unclassified facilities flagged for review), plus street parking segments (`PARKING_CATEGORY`, `PEAK_HOUR`, `RPZ_ZONE`, `UNITDESC`; 36,499 usable curb segments).
   - *Limitations & attribution:* City of Seattle Open Data Policy attribution required. Contains static facility locations, stall capacities, posted rates, and operating hours where populated; **does not** provide real-time vacant space counts.
5. **OpenStreetMap Bicycle & Parking Features (Optional Fallback)**
   - *URL:* <https://www.openstreetmap.org/> (via Overpass JSON snapshots, ODbL 1.0, `© OpenStreetMap contributors`).
   - *Coverage & limits:* Community-mapped `amenity=bicycle_parking` (`capacity`, `access`). Public Overpass endpoints (`overpass-api.de`, `overpass.kumi.systems`) returned `502`/timeouts during verification, so cached local snapshots are required and should not be double-counted alongside SDOT racks in the same area.

#### Candidate / Unreliable Sources

- **Deprecated SDOT Bike Racks Socrata Views (`hgdw-64h3`, `cbyb-69xx`):** Direct Socrata endpoints returned `404 Not found`; superseded by verified `Bicycle_Racks_CDL/FeatureServer/0` above.
- **SDOT `SDOT_Bike_Facilities` (`FeatureServer`):** Verified as polyline bike-lane and multi-use trail segments rather than point bicycle parking racks; optional candidate only for future P2 cycling-route features.
- **SDOT `Metered Parking Rates` (`attu-rcw6`) / Blockface Curb Parking:** Listed on `data.seattle.gov`, requires schema verification before inclusion.
- **Public Overpass API Servers (`overpass-api.de`, `overpass.kumi.systems`):** Observed returning `502 Gateway Timeout` / request timeouts under load; unreliable for live runtime queries and replaced by reproducible local snapshots in the initial implementation.
- **Real-Time Transit Arrivals & Parking Occupancy (e.g., OneBusAway / GTFS-RT / Smart Parking Sensors):** Not verified or integrated in the current scope; reserved for Future Work.

### 3.4 Practical Local-Snapshot Strategy & Limitations

- **Local-snapshot-first acquisition:** For the initial course implementation, place, inspection, and transportation datasets should be acquired into reproducible local snapshots (`data/raw/`) and normalized offline rather than requiring live external API calls on every search or test run.
- **Entity matching & missing prices:** Place and inspection records lack a shared primary key and are linked using normalized names and addresses; uncertain matches are flagged for review rather than automatically merged. Because OpenStreetMap and King County datasets rarely contain reliable menu prices, budget filtering applies strictly when reliable price values exist and communicates missing real-world price coverage as a known limitation.
- **Distance & capacity semantics:** Straight-line geographic distance (measured internally in meters) is not equivalent to actual sidewalk/street walking distance, cycling distance, or travel time. Bicycle parking capacity and public garage stall counts describe static facility capacity, **not** real-time availability.
- **Explicit missing-state reporting:** Missing prices, unavailable inspection records, missing coordinates, unavailable transportation metadata, and failed data retrieval must be represented explicitly.

## 4. Functional Requirements and Use Cases

### 4.1 Functional Requirements and Proposed Feature Priorities

Feature priorities below are **proposed for team review** rather than confirmed commitments:

- **P0 — Core Features:** Place discovery and search; category filtering; official food safety inspection integration; geographic distance calculation; nearby bus stops and light rail stations; explicit handling of missing information.
- **P1 — Extended Features:** Bicycle parking rack discovery; public parking lot and garage discovery; street parking information; parking rates, hours, and restrictions where supported; transportation-related map markers; combined destination and accessibility filtering.
- **P2 — Optional Features:** Actual pedestrian and bicycle network routing; estimated travel times; detailed transit route schedules; advanced parking filters; multi-destination trip planning.
- **Future Work:** Real-time parking availability; real-time transit arrivals; dynamic multimodal route optimization; community reviews (#19).

#### Geographic Distance and Proximity

- Calculate straight-line geographic distances between user-selected origins and destinations using validated coordinates.
- Support proximity-based filtering and sorting, including predefined UW campus origins (e.g., Red Square, Engineering Library/buildings) when appropriate.
- Clearly label computed distances as straight-line geographic distances rather than actual walking distance or travel time (network routing and travel time remain P2).

#### Public Transit Accessibility

- Identify nearby bus stops and Link light rail stations within a configurable radius of a destination.
- Display stop/station locations, straight-line distances from selected destinations, and available route identifiers/names when supported by GTFS/GIS data.
- Allow users to evaluate whether destinations are conveniently reachable by public transit.

#### Bicycle Parking

- Identify nearby bicycle parking racks and designated bicycle parking facilities near selected destinations.
- Display facility locations, distances from the destination, and rack type or static capacity when reliable data is available (explicitly distinguishing capacity from real-time occupancy).

#### Automobile Parking

- Identify nearby public parking lots, parking garages, and street parking locations.
- Display facility locations and distances from selected destinations, along with posted parking rates, operating hours, and restrictions when supported by reliable data.
- Clearly distinguish static facility information from real-time parking vacancy.

#### Map and Visualization

- Display destinations and nearby transportation facilities on an interactive map where feasible.
- Use visually distinguishable markers for restaurants, cafés, grocery stores, cultural destinations, transit stops/stations, bicycle parking, and automobile parking.
- Provide external map or directions links when coordinates or street addresses are available.

### 4.2 Use Cases

The complete set of project use cases is maintained in [use_cases.md](../use_cases.md). The use cases below define the prioritized MVP and transportation-extended workflows.

#### UC1 — Finding a Clean, Affordable Chinese Restaurant Near Campus

- **Related issues:** #9, #15
- **User:** A UW student walking from campus dormitories or engineering buildings between classes or for dinner with friends.
- **Objective:** Find suitable nearby restaurants within budget, review official food safety records, and verify walking proximity or transit convenience.

**Expected interactions:**

1. The user enters a restaurant name, cuisine, or keyword and optionally selects a UW origin.
2. The system displays matching restaurants with available price info, straight-line distance from the origin, and nearby transit stop context.
3. The user applies budget or proximity filters when reliable data is available.
4. The user selects a restaurant and reviews its address, menu link (if available), dated food safety inspection records, and nearby transit/bike/car parking options.
5. The user opens a map view or external directions link.

**Exception handling:**

- If no results match, the system displays an empty-result message.
- Unknown prices must not be treated as confirmed affordable options.
- Missing inspection records must not be interpreted as satisfactory inspections.
- Straight-line distance must not be presented as exact walking time.

#### UC2 — Discovering and Comparing Asian Destinations for a Weekend Outing

- **Related issues:** #7, #16
- **User:** A student or visitor exploring Seattle across restaurants, cafés, grocery stores, and cultural destinations.
- **Objective:** Discover and compare destinations by category, budget, proximity, and transportation accessibility.

**Expected interactions:**

1. The user selects a category or enters a keyword and optional proximity/accessibility criteria.
2. The system retrieves matching destinations and summarizes available location, price, inspection, and nearby transit/parking context.
3. The user compares multiple candidates on a list or map with distinguishable facility markers.
4. The user selects a destination, reviews its details and transportation options, and opens directions.

**Exception handling:**

- Missing optional attributes (prices, hours, parking rates) are explicitly labeled as unavailable.
- Empty results or missing coordinates do not cause application errors.

#### UC3 — Reviewing Food Safety Inspection History

- **Related issues:** #8, #14, #21, #22
- **User:** A user evaluating a restaurant's official inspection history before dining or sharing a recommendation.
- **Objective:** Retrieve dated, source-attributed inspection information.

**Expected interactions:**

1. The user searches for and selects a restaurant.
2. The system retrieves associated confirmed inspection records, grouping multiple violations from the same inspection event and sorting by date.
3. The user reviews inspection results, scores/grades, violations, and source attribution.

**Exception handling:**

- If no confirmed inspection match exists, the system explicitly reports unavailability rather than implying safety.
- Historical findings are never presented as guarantees of current conditions.
- Retrieval failures are distinguished from an absence of matching records.

#### UC4 — Maintaining Accurate Place and Transportation Data

- **Related issue:** #12
- **User:** A project maintainer or data curator.
- **Objective:** Import, validate, deduplicate, and attribute place, inspection, and transportation datasets reliably.

**Expected interactions:**

1. The curator imports place, inspection, and transportation facility datasets.
2. The system validates required columns, coordinates, and source provenance.
3. The system identifies duplicates, invalid coordinates/records, and uncertain place-to-inspection matches.
4. The curator reviews flagged records; validated outputs are made available to downstream components.

**Exception handling:**

- Invalid records are reported rather than silently accepted.
- Uncertain entity matches are never merged automatically.
- Failed imports must not overwrite previously validated data.

#### UC5 — Finding Accessible Grocery Stores and Cafés

- **Related issues:** #10, #11, #13, #17, #18
- **User:** A student walking or biking for a quick café visit, or a household traveling by transit or car for Asian grocery shopping.
- **Objective:** Locate suitable cafés or grocery stores with clear walking proximity, bicycle parking, transit access, or automobile parking information.

**Expected interactions:**

1. The user filters by `cafe` or `grocery` and optionally specifies a starting location or preferred transportation mode.
2. The system returns matching places with distance and nearby transit stops, bicycle racks, or parking lots/garages.
3. The user checks operating hours, parking rates/restrictions (when available), and any applicable inspection records before traveling.

**Exception handling:**

- Grocery or café listings without food inspection matches explicitly note unavailable inspection status.
- Static parking stall counts or bike rack capacities are not presented as real-time open spaces.

#### UC6 — Evaluating Transportation Accessibility

- **Related issues:** #7, #9, #15, #16 (and User Stories #12, #13)
- **User:** A user evaluating how conveniently a selected destination can be reached by walking, cycling, public transit, or car.
- **Objective:** Inspect nearby transit stops, bicycle parking, and automobile parking around a destination before committing to a trip.

**Expected interactions:**

1. The user selects a destination and optionally chooses a preferred transportation mode (`walking`, `cycling`, `transit`, `driving`) and search radius.
2. The system validates the destination's coordinates and queries nearby transportation facilities.
3. The system computes geographic distances from the destination to nearby bus stops, Link light rail stations, bicycle parking facilities, and public lots/garages/street parking, sorted by proximity.
4. The system displays available facility metadata (stop name, route IDs, rack capacity, parking rates/hours/restrictions) with source attribution and map markers.
5. The user compares transportation options across modes or across candidate destinations.

**Exception handling:**

- If the destination lacks valid coordinates or no facilities exist within the search radius, the system reports the limitation explicitly.
- Missing parking rates, operating hours, or rack capacities are displayed as unavailable rather than inferred.
- Static facility data is never presented as real-time transit arrivals or real-time parking vacancy.

## References

- [Project repository](https://github.com/dehuixu2002/SeattleAsianLife)
- [User Stories](../user_stories.md)
- [Use Cases](../use_cases.md)
- [Component Specification](./component_specification.md)
- [GitHub Issues](https://github.com/dehuixu2002/SeattleAsianLife/issues)
