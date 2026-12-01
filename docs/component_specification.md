# SeattleAsianLife — Component Specification

**Course:** CSE 583 — Software Development for Data Scientists  
**Team:** David Xu, Evan Fan, Johnson Zhang, Wentao Yan  
**Status:** Proposed design for team review

## 1. Software Components

SeattleAsianLife follows a modular `src`-layout Python package design (`src/SeattleAsianLife/`) that separates data ingestion, data processing, geospatial and transportation accessibility, food inspection integration, search logic, and user interface presentation.

Shared schema constants, record contracts, and exceptions live in `models.py`. Module names and interfaces below are proposed for team review and may be refined during implementation.

### Component 1 — Data Loader

- **Proposed module:** `src/SeattleAsianLife/data_loader.py`
- **Purpose:** Acquire place, food safety inspection, and transportation facility datasets from supported local files or verified public endpoints and deliver raw tabular inputs with provenance metadata.

**Inputs:**

- Local CSV/JSON/GeoJSON/GTFS files or verified public data endpoints
- Source configuration and required field definitions

**Outputs:**

- Raw place DataFrame
- Raw inspection DataFrame
- Raw transportation facility DataFrame(s)
- Available source, license attribution, and retrieval metadata

**Responsibilities:**

- Read supported data formats (CSV, JSON, GeoJSON, GTFS `stops.txt`/`routes.txt`).
- Validate the presence of required source columns.
- Raise explicit retrieval/validation errors (`DataLoadError`) for inaccessible sources or malformed input.
- Preserve reproducible access and retrieval timestamps.

**Suggested interfaces:**

- `load_places(source: str | Path) -> tuple[pd.DataFrame, dict[str, Any]]`
- `load_inspections(source: str | Path) -> tuple[pd.DataFrame, dict[str, Any]]`
- `load_transportation_facilities(source: str | Path, facility_source_type: str) -> tuple[pd.DataFrame, dict[str, Any]]`

### Component 2 — Data Cleaning and Integration

- **Proposed module:** `src/SeattleAsianLife/data_processing.py`
- **Purpose:** Transform raw place, inspection, and transportation datasets into consistent, validated, deduplicated records.

**Inputs:**

- Raw place DataFrame
- Raw inspection DataFrame
- Raw transportation facility DataFrame(s)
- Field mappings and normalization rules

**Outputs:**

- Cleaned place DataFrame
- Cleaned inspection DataFrame
- Cleaned transportation facility DataFrame
- Records flagged for curator review (invalid rows, missing coordinates, duplicates)

**Responsibilities:**

- Normalize text, category labels, and street addresses.
- Parse and validate numeric fields (coordinates, prices, capacities, scores) and dates.
- Identify invalid and duplicate records without silently dropping conflicting provenance.
- Maintain missing optional values (`pd.NA` / `None`) without inventing prices, capacities, or rates.
- Normalize transportation datasets into the shared transportation facility contract while keeping unrelated facility-specific attributes optional.

**Technology choice:**

Pandas (`>=2.2`) is the proposed library for the initial implementation.

Our Technology Review compared Pandas (`3.1.2`), Polars (`1.44.2`), and DuckDB (`2.0.1`) using identical synthetic input datasets. All three implementations produced the expected output, including eight input places, six cleaned places, two missing prices, and two places retained without matching inspection records. Runtime and memory usage were not benchmarked. Pandas is proposed for readability, ecosystem maturity, and modular Python development.

**Suggested interfaces:**

- `normalize_text(value: str | None) -> str`
- `normalize_address(address: str | None) -> str`
- `clean_places(raw_places: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]`
- `clean_inspections(raw_inspections: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]`
- `clean_transportation_facilities(raw_facilities: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]`

### Component 3 — Place Search and Filtering

- **Proposed module:** `src/SeattleAsianLife/search.py`
- **Purpose:** Retrieve and filter destinations according to user-specified keyword, category, cuisine, budget, and optional proximity or accessibility criteria.

**Inputs:**

- Normalized place DataFrame
- Optional keyword, category, cuisine, and maximum price
- Optional origin coordinates and maximum straight-line radius (delegating distance math to `geospatial.py`)
- Optional transportation accessibility filter constraints

**Outputs:**

- Filtered place DataFrame (with computed straight-line distance column when origin is supplied)
- Explicit empty DataFrame when no records match

**Responsibilities:**

- Support case-insensitive keyword searches across name, cuisine, category, and address.
- Filter places by normalized category and cuisine.
- Enforce price constraints strictly on confirmed numeric prices (unknown prices never satisfy `max_price`).
- Delegate geographic distance calculation to `geospatial.py` and clearly distinguish straight-line proximity from walking/driving time.
- Return empty results cleanly without unhandled exceptions.

**Suggested interface:**

- `search_places(places: pd.DataFrame, keyword: str | None = None, category: str | None = None, cuisine: str | None = None, max_price: float | None = None, origin: tuple[float, float] | None = None, max_distance_km: float | None = None) -> pd.DataFrame`

### Component 4 — Inspection Manager

- **Proposed module:** `src/SeattleAsianLife/inspections.py`
- **Purpose:** Safely associate places with food safety establishments and provide ordered, source-attributed inspection histories.

**Inputs:**

- Normalized place records
- Cleaned inspection records
- Validated matching relationships

**Outputs:**

- Place-to-establishment matching DataFrame (`confirmed`, `uncertain`, `unmatched`)
- Grouped inspection history ordered chronologically
- Most recent available inspection summary
- Source attribution and explicit availability status (`available`, `unavailable`, `uncertain`)

**Responsibilities:**

- Match places with inspection establishments using normalized names and addresses without automatically merging uncertain matches.
- Group multiple violation rows belonging to the same `inspection_serial_num`.
- Order inspection history descending by `inspection_date`.
- Preserve official findings, scores, grades, and disclaimers that historical records reflect conditions on the inspection date.
- Distinguish missing/unmatched records from retrieval failures and never interpret missing records as satisfactory food safety.

**Suggested interfaces:**

- `match_inspections(places: pd.DataFrame, inspections: pd.DataFrame) -> pd.DataFrame`
- `get_inspection_history(place_id: str, inspections: pd.DataFrame, matches: pd.DataFrame) -> dict[str, Any]`
- `get_latest_inspection(place_id: str, inspections: pd.DataFrame, matches: pd.DataFrame) -> dict[str, Any]`

### Component 5 — Geospatial and Transportation Accessibility

- **Proposed modules:** `src/SeattleAsianLife/geospatial.py`, `src/SeattleAsianLife/accessibility.py`
- **Purpose:** Provide reusable geographic distance calculations, radius-based spatial queries, and transportation accessibility summaries for destination search and visualization.

**Inputs:**

- Normalized place records or destination coordinates (`latitude`, `longitude`)
- Origin coordinates (including optional predefined UW campus landmarks)
- Normalized transportation facility records
- Search radius in meters (`radius_m`)
- Preferred transportation mode (`walking`, `cycling`, `transit`, `driving`) and optional facility filters

**Outputs:**

- Validated straight-line geographic distances (meters / kilometers)
- Nearby transit stops (`bus_stop`, `light_rail_station`)
- Nearby bicycle parking facilities (`bicycle_rack`)
- Nearby automobile parking facilities (`car_parking_lot`, `parking_garage`, `street_parking`)
- Transportation facility metadata (`capacity`, `parking_rate`, `operating_hours`, `restrictions`, `route_ids`) with source attribution
- Explicit unavailable-data or invalid-coordinate statuses

**Responsibilities:**

- Validate latitude (`[-90, 90]`) and longitude (`[-180, 180]`) coordinates.
- Calculate straight-line geographic distances (e.g., Haversine formula) cleanly and deterministically.
- Perform radius-based spatial queries (including exact boundary inclusion `<= radius_m`) and sort nearby facilities by proximity.
- Support filtering by `facility_type` (`bus_stop`, `light_rail_station`, `bicycle_rack`, `car_parking_lot`, `parking_garage`, `street_parking`).
- Preserve dataset provenance (`source`, `source_id`, `updated_at`) for every facility returned.
- Handle missing coordinates and empty transportation matches explicitly without crashing.
- Clearly distinguish straight-line geographic distance from street/pedestrian network distance and travel time.
- Avoid unsupported assumptions about real-time parking vacancy, bike rack occupancy, or live transit arrivals.

**Suggested interfaces (`geospatial.py`):**

- `validate_coordinates(lat: float | None, lon: float | None) -> bool`
- `calculate_distance(origin: tuple[float, float], destination: tuple[float, float]) -> float` (returns distance in meters)
- `find_nearby_facilities(destination: tuple[float, float], facilities: pd.DataFrame, radius_m: float, facility_type: str | tuple[str, ...] | None = None) -> pd.DataFrame`

**Suggested interfaces (`accessibility.py`):**

- `get_nearby_transit_stops(destination: tuple[float, float], transit_data: pd.DataFrame, radius_m: float = 500.0) -> pd.DataFrame`
- `get_nearby_bicycle_parking(destination: tuple[float, float], bicycle_parking_data: pd.DataFrame, radius_m: float = 300.0) -> pd.DataFrame`
- `get_nearby_car_parking(destination: tuple[float, float], parking_data: pd.DataFrame, radius_m: float = 500.0) -> pd.DataFrame`
- `get_destination_accessibility(place_id: str, place_coords: tuple[float | None, float | None], transportation_data: pd.DataFrame, radius_m: float = 500.0) -> dict[str, Any]`

### Component 6 — User Interface and Visualization

- **Proposed module:** `src/SeattleAsianLife/app.py`
- **Purpose:** Provide an accessible presentation layer for searching destinations, viewing inspection histories, exploring transportation accessibility, and rendering map visualizations.

**Inputs:**

- User search criteria, selected origin, and preferred transportation mode
- Filtered place search results
- Selected place details, inspection summaries, and transportation accessibility summaries

**Outputs:**

- Search results and comparison views
- Place detail views with inspection history and source disclaimers
- Transportation accessibility summaries (transit, bicycle parking, automobile parking)
- Map visualization with distinguishable markers (restaurants, cafés, grocery stores, cultural destinations, transit stops, bicycle parking, automobile parking) and external directions links
- Clear error and missing-information notices

**Responsibilities:**

- Accept search, budget, proximity, and transportation mode inputs.
- Render results and facility markers cleanly while keeping UI logic decoupled from spatial and data-processing modules.
- Communicate unavailable prices, missing inspections, static-only parking info, straight-line distance caveats, and data retrieval failures explicitly.

The final UI framework (e.g., Streamlit, Dash, or interactive web/CLI view) will be confirmed by team agreement before Workstream 4 implementation.

### Proposed Shared Data Model

#### Place records

| Field | Required | Description |
| --- | --- | --- |
| `place_id` | Yes (Internal) | Unique internal place identifier |
| `name` | Yes | Place name |
| `category` | Yes | Normalized category (`restaurant`, `cafe`, `grocery`, `cultural`, `other`) |
| `cuisine` | No | Cuisine type, when available |
| `address` | No | Street address |
| `city`, `zip_code` | No | City and postal code |
| `latitude`, `longitude` | No | WGS84 geographic coordinates |
| `price` | No | Available estimated price (`pd.NA` when unknown) |
| `website`, `opening_hours` | No | Optional website/menu URL and opening hours |
| `source_id`, `source` | Yes | External identifier and original data provider |
| `updated_at` | No | Data update or retrieval timestamp |

#### Inspection records

| Field | Required | Description |
| --- | --- | --- |
| `inspection_id` | Yes (Internal) | Unique internal inspection row identifier |
| `establishment_id` | Yes (External) | Establishment identifier (`business_id` / `program_identifier`) |
| `inspection_serial_num` | Yes (External) | Inspection event identifier shared across multiple violation rows |
| `business_name` | Yes | Business name in inspection dataset |
| `address`, `city`, `zip_code` | No | Establishment address fields |
| `inspection_date` | Yes | Date of inspection |
| `inspection_result` | No | Official inspection result |
| `inspection_score`, `grade` | No | Official numeric score and grade |
| `violation_type`, `violation_description`, `violation_points` | No | Violation details (grouped by `inspection_serial_num` in `inspections.py`) |
| `source` | Yes | `"Public Health - Seattle & King County"` |

#### Matching relationships

| Field | Required | Description |
| --- | --- | --- |
| `place_id` | Yes | Internal place identifier |
| `establishment_id` | No | Associated inspection-source establishment (`NA` if unmatched) |
| `match_status` | Yes | `"confirmed"`, `"uncertain"`, or `"unmatched"` |
| `match_method` | Yes | Method used to establish the relationship |
| `match_score` | No | Similarity score for curator review |

#### Transportation facility records

Supported `facility_type` values: `bus_stop`, `light_rail_station`, `bicycle_rack`, `car_parking_lot`, `parking_garage`, `street_parking`.

| Field | Required | Applicable Facility Types | Description |
| --- | --- | --- | --- |
| `facility_id` | Yes (Internal) | All | Unique internal transportation facility identifier |
| `facility_type` | Yes | All | One of the six supported facility types above |
| `name` | Yes | All | Stop, station, lot/garage, or location name |
| `latitude`, `longitude` | Yes | All | WGS84 geographic coordinates required for spatial queries |
| `address` | No | Parking / stations | Street address or cross-street description |
| `capacity` | No | `bicycle_rack`, `car_parking_lot`, `parking_garage` | Static rack capacity or stall count (never live availability) |
| `parking_rate` | No | Car parking | Posted parking rate text or hourly rate when available |
| `operating_hours` | No | Car parking / transit | Posted operating hours when available |
| `restrictions` | No | `street_parking`, parking lots | Time limits, permit zones, or peak-hour restrictions |
| `route_ids` | No | `bus_stop`, `light_rail_station` | Comma-separated or list of served route identifiers (from GTFS) |
| `source` | Yes | All | Original provider (e.g., `"King County Metro"`, `"Sound Transit"`, `"City of Seattle"`, `"OpenStreetMap"`) |
| `source_id` | Yes | All | External identifier (`stop_id`, `OBJECTID`, `osm_id`) |
| `updated_at` | No | All | Dataset update or retrieval timestamp |

> Facility-specific optional columns remain `pd.NA`/`None` for unrelated facility types (e.g., `route_ids` is `NA` for parking lots; `parking_rate` is `NA` for bus stops).

## 2. Component Interactions to Accomplish Use Cases

### Component Architecture and Data Flow

```text
Place Data          -> Data Loader -> Data Processing -> Normalized Places
Inspection Data     -> Data Loader -> Data Processing -> Normalized Inspections
Transportation Data -> Data Loader -> Data Processing -> Normalized Facilities

Normalized Places + Geospatial (`geospatial.py`)        -> Place Search (`search.py`)
Normalized Places + Normalized Inspections              -> Inspection Manager (`inspections.py`)
Normalized Facilities + Geospatial (`geospatial.py`)    -> Accessibility Component (`accessibility.py`)

Place Search + Accessibility Component + Inspection Manager -> User Interface & Visualization (`app.py`)
```

Data ingestion, cleaning, spatial math, search, and inspection management remain strictly decoupled from `app.py` so every core component can be tested independently offline.

### End-to-End Walkthrough: Finding a Convenient, Clean Chinese Restaurant (UC1 + UC6)

**Related use cases:** UC1 (`#9`, `#15`) and UC6 (Evaluating Transportation Accessibility).

1. **Ingestion & Cleaning:** `data_loader.py` loads place, inspection, and transportation datasets; `data_processing.py` standardizes fields, flags invalid rows, and produces `places_df`, `inspections_df`, and `facilities_df`.
2. **Search & Proximity Filtering:** The user enters `"Chinese"`, a budget limit (`max_price=20`), and a UW campus origin in `app.py`. `search.py` filters matching restaurants with confirmed prices `<= 20` and calls `geospatial.calculate_distance` to sort by straight-line proximity.
3. **Inspection Lookup:** The user selects a restaurant. `inspections.py` resolves `matches_df` and retrieves the grouped, chronologically sorted inspection history (or an explicit `"unavailable"` status).
4. **Transportation Accessibility Lookup:** `accessibility.py` invokes `geospatial.find_nearby_facilities` around the restaurant's coordinates to return nearby bus stops, Link light rail stations, bicycle racks, and parking lots/garages sorted by straight-line distance.
5. **Presentation:** `app.py` displays the restaurant details, dated inspection history with official attribution, nearby transit/bike/car parking options on a map with distinguishable markers, an external directions link, and explicit caveats for straight-line distance and static parking data.

## 3. Preliminary Plan, Priorities, and Proposed Ownership

### Proposed Feature Priorities (Subject to Team Review)

- **P0 — Core Features:** Place discovery and search; category filtering; official food safety inspection integration; geographic distance calculation; nearby bus stops and light rail stations; clear handling of missing information.
- **P1 — Extended Features:** Bicycle parking rack discovery; public parking lot and garage discovery; street parking information; parking rates and restrictions where supported; transportation map markers; combined destination and accessibility filtering.
- **P2 — Optional Features:** Pedestrian and bicycle network routing; estimated travel times; detailed transit route schedules; advanced parking filters; multi-destination trip planning.
- **Future Work:** Real-time parking availability; real-time transit arrivals; dynamic multimodal route optimization; user-contributed reviews (#19).

### Proposed Team Ownership (On Hold — Pending Team Confirmation)

To keep transportation data acquisition, spatial calculations, and map rendering clearly separated:

- **David Xu (`dehuixu2002`) — Technical Lead and Core Developer**
  - Architecture and shared interface contracts (`models.py`)
  - Repository and branch management, GitHub Actions CI, and package/dependency management
  - Place Search and Filtering (`search.py`)
  - Geospatial and Transportation Accessibility (`geospatial.py`, `accessibility.py`)
  - Cross-component integration, end-to-end testing, and release preparation
- **Wentao Yan (`Yan15T`) — Data Engineering**
  - Place data acquisition (`data_loader.py`)
  - Transportation data acquisition and normalization, in coordination with David
  - Data cleaning, standardization, deduplication, and provenance (`data_processing.py`)
  - Data-processing unit tests
- **Evan Fan (`EvanFan1213`) — Food Inspection Integration**
  - Food inspection data acquisition and processing support
  - Entity matching, grouped inspection history, and availability status logic (`inspections.py`)
  - Matching and inspection unit tests
- **Johnson Zhang (`xinyz62`) — User Interface and Visualization**
  - Search interface, destination details, and inspection information display (`app.py`)
  - Transportation accessibility display, map visualization, and distinguishable facility markers
  - UI and integration tests

### Testing Requirements (Including Geospatial & Accessibility)

Unit and integration tests across the package must cover:

1. Identical origin and destination coordinates returning `0.0` distance.
2. Known Seattle coordinate pairs matching expected Haversine distances within tolerance.
3. Invalid coordinates (out-of-range latitude/longitude) or missing (`NA`/`None`) coordinates handled safely without crashes.
4. Radius-based facility searches returning only facilities within `radius_m`.
5. Boundary conditions where a facility lies exactly on the search radius (`distance == radius_m`).
6. Empty transportation search results returning clean empty DataFrames / `"unavailable"` notices.
7. Sorting nearby facilities in ascending distance order.
8. Missing parking capacity, missing parking rates, or missing `route_ids` preserved as unavailable rather than defaulted to `0`.
9. Filtering across distinct `facility_type` values (`bus_stop`, `light_rail_station`, `bicycle_rack`, `car_parking_lot`, `parking_garage`, `street_parking`).
10. End-to-end integration linking destination search (`search.py`), inspections (`inspections.py`), accessibility (`accessibility.py`), and presentation (`app.py`).

### Preliminary Task Phases

- **Priority 1 — Data and Design:** Confirm transportation/OSM snapshot acquisition strategy, verify schemas (`models.py`), finalize UI framework, and confirm team ownership.
- **Priority 2 — Core Implementation:** Implement P0 modules (`data_loader.py`, `data_processing.py`, `inspections.py`, `geospatial.py`, `accessibility.py`, `search.py`, `app.py`) on separate feature branches, followed by P1 extensions.
- **Priority 3 — Testing and Software Quality:** Implement unit tests for all 10 geospatial/accessibility cases plus data/search/inspection/UI edge cases; enforce docstrings, Ruff linting, and GitHub Actions CI.
- **Priority 4 — Documentation and Delivery:** Complete README usage instructions, reproducible examples, data limitations, team contribution records, and final demonstration.

## References

- [Functional Specification](./functional_specification.md)
- [Project Use Cases](../use_cases.md)
- [Project repository](https://github.com/dehuixu2002/SeattleAsianLife)
- [Pandas documentation](https://pandas.pydata.org/docs/)
- SeattleAsianLife Technology Review and synthetic data-cleaning experiment.
