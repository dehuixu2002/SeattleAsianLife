# SeattleAsianLife — Component Specification

**Course:** CSE 583 — Software Development for Data Scientists  
**Team:** David Xu, Evan Fan, Johnson Zhang, Wentao Yan  
**Status:** Proposed design for team review

## 1. Software Components

SeattleAsianLife follows a modular `src`-layout Python package design (`src/SeattleAsianLife/`) separating general data ingestion/cleaning, food inspection integration, geospatial and transportation accessibility, destination search, and presentation.

Shared schema constants, Pandas dtype definitions, distance constants, lightweight validators, and typed return contracts live in `src/SeattleAsianLife/models.py`.

### Component 1 — General Data Loader (Shared Utilities & Places)

- **Proposed module:** `src/SeattleAsianLife/data_loader.py`
- **Purpose:** Provide shared CSV/JSON/GeoJSON file-loading utilities and load raw place datasets with provenance metadata.

**Inputs:**

- Local place snapshot paths (`str | Path`) or verified place sources
- Required column definitions from `models.py`

**Outputs:**

- `(raw_places_df, SourceMetadata)`
- Raises `DataLoadError` on unreadable files, malformed formats, or missing required columns

**Responsibilities:**

- Provide shared tabular/JSON reading helpers (`read_csv_records`, `read_json_records`) reusable by `transportation_data.py` and `inspection_processing.py`.
- Load place snapshots (`load_places`).
- Validate required columns via `validate_required_columns`.
- Attach `SourceMetadata` (`source`, `format`, `retrieved_at`, `record_count`, optional `license`, `attribution`).

**Suggested interfaces:**

- `read_csv_records(source: str | Path, dtypes: Mapping[str, str] | None = None) -> pd.DataFrame`
- `load_places(source: str | Path) -> tuple[pd.DataFrame, SourceMetadata]`

### Component 2 — Place Data Cleaning and Normalization

- **Proposed module:** `src/SeattleAsianLife/data_processing.py`
- **Purpose:** Provide shared text/address normalization helpers and clean raw place datasets into canonical contracts.

**Inputs:**

- Raw place DataFrame (`raw_places`)

**Outputs:**

- `(cleaned_places_df, flagged_review_df)` conforming to `PLACES_COLUMNS` / `PLACES_DTYPES`

**Responsibilities:**

- Provide shared normalization helpers (`normalize_text`, `normalize_address`) reusable across components.
- Classify Asian destinations and preserve leading zeros on identifiers and `zip_code` using Pandas `"string"` dtype.
- Preserve missing optional attributes (`price`, `latitude`, `longitude`) as `pd.NA` without inventing defaults.
- Flag invalid coordinates, missing required fields, and duplicates into `flagged_review_df`.

**Technology choice:**

Pandas (`>=2.2`) is the proposed library for the initial implementation. Our Technology Review compared Pandas (`3.1.2`), Polars (`1.44.2`), and DuckDB (`2.0.1`) on synthetic data; all three produced identical validated output (8 input places → 6 cleaned places, 2 missing prices, 2 unmatched places). Runtime and memory were not benchmarked.

**Suggested interfaces:**

- `normalize_text(value: str | None) -> str`
- `normalize_address(address: str | None) -> str`
- `clean_places(raw_places: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]`

### Component 3 — Inspection Manager (Food Inspection and Entity Matching)

- **Proposed modules:** `src/SeattleAsianLife/inspection_processing.py`, `src/SeattleAsianLife/matching.py`, `src/SeattleAsianLife/inspections.py`
- **Purpose:** Own inspection-specific acquisition, normalization, establishment-to-place entity matching, multi-violation grouping, and chronological history retrieval.

**Inputs:**

- Raw King County snapshot path (`str | Path`) or `raw_inspections` DataFrame
- Normalized `places_df` (`PLACES_COLUMNS`) and `inspections_df` (`INSPECTIONS_COLUMNS`)
- Place identifier (`place_id`) and `matches_df` (`MATCHES_COLUMNS`)

**Outputs:**

- `(raw_inspections_df, SourceMetadata)` from `load_inspections`
- `(cleaned_inspections_df, flagged_review_df)` from `clean_inspections`
- `matches_df` (`MATCHES_COLUMNS`) from `match_inspections`
- `InspectionHistoryResult` from `get_inspection_history`
- `InspectionSummary` from `get_latest_inspection`

**Responsibilities:**

- Acquire and normalize King County food inspection records (`inspection_processing.py`), reusing shared file/text helpers from Components 1–2.
- Match places to inspection establishments (`matching.py`: `confirmed`, `uncertain`, `unmatched`) without auto-merging `uncertain` matches.
- Group multiple violation rows sharing the same `inspection_serial_num` into a single `InspectionEvent` (`inspections.py`), sorted descending by `inspection_date` (`YYYY-MM-DD`).
- Return explicit status semantics (`available`, `unavailable`, `uncertain`, `error`) and `INSPECTION_DISCLAIMER`; never interpret missing records as satisfactory food safety.

**Suggested interfaces:**

- `load_inspections(source: str | Path) -> tuple[pd.DataFrame, SourceMetadata]` (`inspection_processing.py`)
- `clean_inspections(raw_inspections: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]` (`inspection_processing.py`)
- `match_inspections(places: pd.DataFrame, inspections: pd.DataFrame) -> pd.DataFrame` (`matching.py`)
- `get_inspection_history(place_id: str, inspections: pd.DataFrame, matches: pd.DataFrame) -> InspectionHistoryResult` (`inspections.py`)
- `get_latest_inspection(place_id: str, inspections: pd.DataFrame, matches: pd.DataFrame) -> InspectionSummary` (`inspections.py`)

### Component 4 — Place Search and Filtering

- **Proposed module:** `src/SeattleAsianLife/search.py`
- **Purpose:** Filter and sort destinations by keyword, category, cuisine, confirmed budget, and optional straight-line proximity in meters.

**Inputs:**

- Normalized `places: pd.DataFrame` (`PLACES_COLUMNS`)
- Optional `keyword: str | None`, `category: PlaceCategory | None`, `cuisine: str | None`, `max_price: float | None`
- Optional `origin: tuple[float, float] | None` (WGS84 `(lat, lon)`), `max_distance_m: float | None` (canonical meters)

**Outputs:**

- `SearchResult` (`status` in `{"results", "empty", "invalid_origin", "error"}`, `total_count`, `places: list[PlaceSearchRecord]`, `distance_unit="meters"`, optional `origin`, `distance_caveat`, `message`)

**Responsibilities:**

- Case-insensitive keyword matching across `name`, `cuisine`, `category`, `address`.
- Filter by normalized category and cuisine.
- Enforce `price.notna() & (price <= max_price)` so unknown prices (`pd.NA`) never satisfy budget filters.
- Delegate distance computation to `geospatial.calculate_distance` (in meters), filtering `distance_m <= max_distance_m` and excluding unlocated rows when a radius filter is active.
- Return `status="empty"` with `places=[]` when zero rows match, and `status="invalid_origin"` if `origin` fails `validate_coordinates`.

**Suggested interface:**

- `search_places(places: pd.DataFrame, keyword: str | None = None, category: PlaceCategory | None = None, cuisine: str | None = None, max_price: float | None = None, origin: tuple[float, float] | None = None, max_distance_m: float | None = None) -> SearchResult`

### Component 5 — Geospatial, Transportation Data, and Accessibility

- **Proposed modules:** `src/SeattleAsianLife/transportation_data.py`, `src/SeattleAsianLife/geospatial.py`, `src/SeattleAsianLife/accessibility.py`
- **Purpose:** Acquire and normalize transportation facility datasets (`transportation_data.py`), compute canonical meter-based Haversine distances and spatial queries (`geospatial.py`), and provide transportation accessibility summaries (`accessibility.py`).

**Inputs:**

- WGS84 `(latitude, longitude)` coordinates
- Normalized `facilities: pd.DataFrame` (`FACILITIES_COLUMNS`)
- `radius_m: float` (canonical internal unit: **meters**)
- Optional `facility_type` or `mode: TransportationMode | None`

**Outputs:**

- `bool` from `validate_coordinates`
- `float` (meters) from `calculate_distance` (raises `ValueError` on invalid coordinates)
- `NearbyFacilitiesResult` from `find_nearby_facilities`, `get_nearby_transit_stops`, `get_nearby_bicycle_parking`, `get_nearby_car_parking`
- `AccessibilitySummary` from `get_destination_accessibility`

**Responsibilities:**

- Validate finite WGS84 coordinates (`-90 <= lat <= 90`, `-180 <= lon <= 180`, rejecting `None`/`NaN`/`bool`).
- Compute straight-line Haversine distance in meters (`0.0` for identical coordinates).
- Perform boundary-inclusive spatial filtering (`distance_m <= radius_m`) sorted ascending by `distance_m`.
- Return explicit `status` (`"available"`, `"empty"`, `"invalid_coordinates"`, `"unavailable"`, `"error"`) and `DISTANCE_CAVEAT`.
- Never treat static rack `capacity` or garage `DEA_STALLS` as real-time vacancy, and never represent missing parking data as proof that no parking exists.

**Suggested interfaces (`transportation_data.py`):**

- `load_transportation_facilities(source: str | Path, facility_source_type: str) -> tuple[pd.DataFrame, SourceMetadata]`
- `resolve_manifest_snapshot(manifest_path: str | Path, *, verify_checksum: bool = True) -> tuple[Path, dict[str, Any]]`
- `load_transportation_snapshot(manifest_path: str | Path, facility_source_type: str | None = None, *, verify_checksum: bool = True) -> tuple[pd.DataFrame, dict[str, Any]]`
- `clean_transportation_facilities(raw_facilities: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]`

**Suggested interfaces (`geospatial.py`):**

- `validate_coordinates(lat: Any, lon: Any) -> bool`
- `calculate_distance(origin: tuple[float, float], destination: tuple[float, float]) -> float`
- `find_nearby_facilities(destination: tuple[float, float], facilities: pd.DataFrame | None, radius_m: float, facility_type: FacilityType | tuple[FacilityType, ...] | None = None) -> NearbyFacilitiesResult`

**Suggested interfaces (`accessibility.py`):**

- `get_nearby_transit_stops(destination: tuple[float, float], transit_data: pd.DataFrame | None, radius_m: float = 500.0) -> NearbyFacilitiesResult`
- `get_nearby_bicycle_parking(destination: tuple[float, float], bicycle_parking_data: pd.DataFrame | None, radius_m: float = 300.0) -> NearbyFacilitiesResult`
- `get_nearby_car_parking(destination: tuple[float, float], parking_data: pd.DataFrame | None, radius_m: float = 500.0) -> NearbyFacilitiesResult`
- `get_destination_accessibility(place_id: str, place_coords: tuple[float | None, float | None], transportation_data: pd.DataFrame | None, mode: TransportationMode | None = None, radius_m: float = 500.0, source_statuses: Mapping[str, str | Mapping[str, Any]] | None = None) -> AccessibilitySummary`

### Component 6 — User Interface and Visualization

- **Proposed modules:** `src/SeattleAsianLife/app.py`, `src/SeattleAsianLife/visualization.py`
- **Purpose:** Render search interactions, place details, inspection histories, transportation accessibility views, and map markers while remaining decoupled from core logic.

**Inputs:**

- User search inputs, `PlaceSearchRecord`, `InspectionSummary` / `InspectionHistoryResult`, `AccessibilitySummary`

**Outputs:**

- `PlaceDetailSummary` (`place`, `inspection_summary`, `accessibility_summary`, `missing_fields`, optional `map_url`, `directions_url`) and rendered UI views

**Responsibilities:**

- Convert internal meters to `km` (`meters / 1000.0`) or `mi` (`meters / 1609.344`) for display only while preserving `DISTANCE_CAVEAT`.
- Render explicit notices for missing prices, `unavailable`/`uncertain` inspections, missing coordinates, `empty` facility searches, and `error` states.
- Display distinguishable markers for destinations, transit stops, bicycle parking, and car parking where supported by the chosen UI framework.

**Suggested interface:**

- `build_place_summary(place: PlaceSearchRecord, inspection_summary: InspectionSummary, accessibility_summary: AccessibilitySummary) -> PlaceDetailSummary`

---

### Canonical Distance, Missing-Value & Data Type Conventions

- **Canonical distance unit:** **meters (`float`)** across all internal functions (`distance_m`, `radius_m`, `distance_unit="meters"`). Presentation converts using `METERS_PER_KM = 1000.0` or `METERS_PER_MILE = 1609.344`.
- **Leading-zero preservation:** `place_id`, `source_id`, `inspection_id`, `establishment_id`, `inspection_serial_num`, `zip_code`, `parcel_number`, and `route_ids` use Pandas nullable `"string"` dtype (never numeric).
- **Nullable numerics & dates:** `latitude`, `longitude`, `price`, `inspection_score`, `violation_points`, `match_score` use `"Float64"`; `capacity` uses `"Int64"`; `inspection_date` uses `"datetime64[ns]"` in cleaned DataFrames and ISO `YYYY-MM-DD` strings in `InspectionEvent`.
- **Missing-value representation & JSON safety:** `""` in CSV -> `pd.NA`/`pd.NaT` in DataFrames -> `None` (`null` in JSON) in public `TypedDict` returns. In `NearbyFacilitiesResult` and `AccessibilitySummary`, invalid `destination` and invalid/non-finite `radius_m` return `None` (`null` in JSON) so responses always satisfy strict `json.dumps(..., allow_nan=False)`.
- **Per-category `source_availability` (UI integration):** `AccessibilitySummary` includes optional `source_availability` (`transit`, `bicycle_parking`, `car_parking` -> `available` | `empty` | `not_loaded` | `error` with `record_count` and `nearby_count`). Availability is tracked **at the category level** rather than per sub-source: if one sub-source in a category succeeds (e.g., `seattle_offstreet` garages load while `seattle_street` street parking is missing or fails, or `metro_gtfs` loads without `sound_transit_gtfs`), the category reports `"available"` (or `"empty"`). Callers needing sub-source status must check per-manifest acquisition status or `facility_type` counts directly.
- **Status semantics:**
  - `results` / `available`: valid query returned one or more records.
  - `empty`: valid query completed with zero matches.
  - `unavailable`: unmatched establishment or no transportation source/coverage.
  - `uncertain`: ambiguous inspection candidate flagged for review (never shown as confirmed).
  - `invalid_coordinates` / `invalid_origin`: missing or out-of-range coordinates.
  - `error`: upstream load/validation failure (`DataLoadError`), distinct from `empty` or `unavailable`.

### Proposed Shared Data Model

*(Full required vs. optional column definitions, Pandas dtype dictionaries, and `TypedDict` contracts are maintained in `src/SeattleAsianLife/models.py`.)*

- **Place records (`PLACES_COLUMNS`):** `place_id` (required internal), `name` (required), `category` (required), `source` (required), `source_id` (required external); optional `cuisine`, `address`, `city`, `zip_code`, `latitude`, `longitude`, `price`, `website`, `opening_hours`, `updated_at`.
- **Inspection records (`INSPECTIONS_COLUMNS`):** `inspection_id` (required internal), `establishment_id` (required external), `inspection_serial_num` (required external), `business_name` (required), `inspection_date` (required), `inspection_result` (required), `source` (required); optional `address`, `city`, `zip_code`, `inspection_type`, `inspection_score`, `grade`, `inspection_closed_business`, `violation_type`, `violation_description`, `violation_points`.
- **Matching relationships (`MATCHES_COLUMNS`):** `place_id`, `establishment_id` (nullable), `match_status` (`confirmed` | `uncertain` | `unmatched`), `match_method`, `match_score`.
- **Transportation facility records (`FACILITIES_COLUMNS`):** `facility_id` (required internal), `facility_type` (required: `bus_stop`, `light_rail_station`, `bicycle_rack`, `car_parking_lot`, `parking_garage`, `street_parking`), `name` (required), `latitude` (required), `longitude` (required), `source` (required), `source_id` (required external); optional `address`, `capacity` (`Int64`), `parking_rate`, `operating_hours`, `restrictions`, `route_ids`, `updated_at`. *(Proposed extension pending team approval: add `"offstreet_parking"` to `FACILITY_TYPES` to admit ~622 valid Seattle business-licensed off-street facilities whose `FAC_TYPE` is `None` upstream, with neutral UI labeling and missing rate/access caveats.)*

## 2. Component Interactions to Accomplish Use Cases

### Component Architecture and Data Flow

```text
Place Snapshots          -> General Data Loader & Processing -> Normalized Places
Transportation Snapshots -> Transportation Data (`transportation_data.py`) -> Normalized Facilities
Inspection Snapshots     -> Inspection Processing (`inspection_processing.py`) -> Normalized Inspections

Normalized Places + Geospatial (`geospatial.py`)        -> Place Search (`search.py`) -> SearchResult
Normalized Places + Normalized Inspections              -> Matching & Inspections (`matching.py`, `inspections.py`) -> InspectionSummary / History
Normalized Facilities + Geospatial (`geospatial.py`)    -> Accessibility (`accessibility.py`) -> AccessibilitySummary

SearchResult + InspectionSummary + AccessibilitySummary -> App & Visualization (`app.py`, `visualization.py`) -> PlaceDetailSummary & Views
```

### End-to-End Walkthrough: Finding a Convenient, Clean Chinese Restaurant (UC1 + UC6)

1. `data_loader.py` and `data_processing.py` load and normalize place snapshots into `places_df`; `transportation_data.py` loads and normalizes transportation snapshots into `facilities_df`.
2. `inspection_processing.py` loads and normalizes inspection snapshots into `inspections_df`, and `matching.py` builds `matches_df` (`confirmed` / `uncertain` / `unmatched`).
3. The user searches `"Chinese"` with `max_price=20.0` and a UW origin; `search.py` returns `SearchResult` (excluding unknown prices, computing straight-line `distance_m` via `geospatial.py`).
4. For a selected place, `inspections.py` returns `InspectionHistoryResult` / `InspectionSummary`, and `accessibility.py` invokes `geospatial.find_nearby_facilities` (`radius_m=500.0`) to return `AccessibilitySummary`.
5. `app.py` and `visualization.py` call `build_place_summary` and render results, `INSPECTION_DISCLAIMER`, `DISTANCE_CAVEAT`, map markers, and explicit missing-data notices.

## 3. Preliminary Plan, Priorities, and Proposed Ownership

### Proposed Feature Priorities (Subject to Team Review)

- **P0 — Core Features:** Place discovery and search; category filtering; official food safety inspection integration; geographic distance calculation (meters); nearby bus stops and light rail stations; explicit missing-information handling.
- **P1 — Extended Features:** Bicycle parking rack discovery; public parking lot and garage discovery; street parking information; parking rates and restrictions where supported; transportation map markers; combined destination and accessibility filtering.
- **P2 — Optional Features:** Pedestrian and bicycle network routing; estimated travel times; detailed transit route schedules; advanced parking filters; multi-destination trip planning.
- **Future Work:** Real-time parking availability; real-time transit arrivals; dynamic multimodal route optimization; community reviews (#19).

### Proposed Team Ownership (Provisional — Pending Team Approval)

To keep place engineering, transportation engineering/accessibility, food inspection integration, and UI/map rendering clearly separated:

- **David Xu (`dehuixu2002`) — Technical Lead and Core Developer (Provisional):** Shared contracts (`models.py`), spec/repo/CI/packaging maintenance, `search.py`, `geospatial.py`, `accessibility.py`, `transportation_data.py`, cross-component integration, and end-to-end testing.
- **Wentao Yan (`Yan15T`) — Place Data Engineering (Provisional):** Shared data-loading utilities, real-world place acquisition & snapshots, place cleaning, classification, deduplication, provenance, and place unit tests (`data_loader.py`, `data_processing.py`).
- **Evan Fan (`EvanFan1213`) — Food Inspection and Entity Matching (Provisional):** King County inspection acquisition, inspection cleaning, entity matching, multi-violation grouping, inspection retrieval, and tests (`inspection_processing.py`, `matching.py`, `inspections.py`).
- **Johnson Zhang (`xinyz62`) — Application and Visualization (Provisional):** Application framework selection (Streamlit candidate, not mandatory), search UI, place details, inspection/accessibility views, map visualization & facility markers, and UI tests (`app.py`, `visualization.py`).

### Testing Requirements

Unit and integration tests must cover: identical coordinates (`0.0` m), known Seattle Haversine distances, invalid/missing coordinates, radius filtering (`<= radius_m`), exact boundary hits, empty transportation results, ascending distance sorting, missing parking capacities/rates, all 6 `facility_type` values, leading-zero identifier/postal preservation, unknown-price exclusion under `max_price`, multi-violation grouping, and end-to-end UI integration.

## References

- [Functional Specification](./functional_specification.md)
- [Project Use Cases](../use_cases.md)
- [Project repository](https://github.com/dehuixu2002/SeattleAsianLife)
- [Pandas documentation](https://pandas.pydata.org/docs/)
