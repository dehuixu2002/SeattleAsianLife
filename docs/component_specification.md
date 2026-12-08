# SeattleAsianLife — Component Specification

**Course:** CSE 583 — Software Development for Data Scientists  
**Team:** David Xu, Evan Fan, Johnson Zhang, Wentao Yan  
**Status:** Architecture V2 update proposed for team review (replaces tentative Streamlit UI with React + FastAPI)

## 1. Software Components

SeattleAsianLife follows a three-layer **Architecture V2** centered on a modular `src`-layout Python core (`src/SeattleAsianLife/`), an optional local **FastAPI REST API** (`src/SeattleAsianLife/api/`), and a single **React + TypeScript + Vite + React Leaflet** web frontend (`frontend/`). All Python business and data modules remain independently importable, testable, and usable without starting FastAPI or React.

Shared schema constants, Pandas dtype definitions, distance constants, lightweight validators, and typed return contracts live in `src/SeattleAsianLife/models.py`.

> **Dependency & status note:** Core modules `search.py`, `geospatial.py`, `accessibility.py`, and `transportation_data.py` are **implemented and merged into `main` via [PR #31](https://github.com/dehuixu2002/SeattleAsianLife/pull/31)** (`4a986c9`). Components 6–7 below represent the proposed Architecture V2 extension pending team approval in [PR #32](https://github.com/dehuixu2002/SeattleAsianLife/pull/32).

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
- Filter by normalized `category` and single normalized `cuisine` token (splitting stored semicolon-separated `cuisine` values such as `"chinese;noodles"` into complete normalized tokens while preserving `cuisine` as a nullable string).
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

**Suggested interfaces (`transportation_data.py` & `parking_enrichment.py` [proposed V2]):**

- `load_transportation_facilities(source: str | Path, facility_source_type: str) -> tuple[pd.DataFrame, SourceMetadata]`
- `resolve_manifest_snapshot(manifest_path: str | Path, *, verify_checksum: bool = True) -> tuple[Path, dict[str, Any]]`
- `load_transportation_snapshot(manifest_path: str | Path, facility_source_type: str | None = None, *, verify_checksum: bool = True) -> tuple[pd.DataFrame, dict[str, Any]]`
- `clean_transportation_facilities(raw_facilities: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]`
- *Proposed V2 (`feature/offstreet-parking`):* Offline BBBike Seattle OSM PBF parking extractor (`data/raw/osm/Seattle.osm.pbf` with SHA-256/coverage manifest) and conservative SDOT–OSM entity resolver (`resolve_offstreet_parking`) separating physical type, access status, verification status, conflicts (`1:N`/`N:1`, capacity/rate mismatches), and field-level provenance.

**Suggested interfaces (`geospatial.py`):**

- `validate_coordinates(lat: Any, lon: Any) -> bool`
- `calculate_distance(origin: tuple[float, float], destination: tuple[float, float]) -> float`
- `find_nearby_facilities(destination: tuple[float, float], facilities: pd.DataFrame | None, radius_m: float, facility_type: FacilityType | tuple[FacilityType, ...] | None = None) -> NearbyFacilitiesResult`

**Suggested interfaces (`accessibility.py`):**

- `get_nearby_transit_stops(destination: tuple[float, float], transit_data: pd.DataFrame | None, radius_m: float = 500.0) -> NearbyFacilitiesResult`
- `get_nearby_bicycle_parking(destination: tuple[float, float], bicycle_parking_data: pd.DataFrame | None, radius_m: float = 300.0) -> NearbyFacilitiesResult`
- `get_nearby_car_parking(destination: tuple[float, float], parking_data: pd.DataFrame | None, radius_m: float = 500.0) -> NearbyFacilitiesResult`
- `get_destination_accessibility(place_id: str, place_coords: tuple[float | None, float | None], transportation_data: pd.DataFrame | None, mode: TransportationMode | None = None, radius_m: float = 500.0, source_statuses: Mapping[str, str | Mapping[str, Any]] | None = None) -> AccessibilitySummary`

### Component 6 — FastAPI REST API Layer (Proposed V2)

- **Proposed modules (`feature/api`, David Xu):** `src/SeattleAsianLife/api/app.py`, `src/SeattleAsianLife/api/schemas.py`, `src/SeattleAsianLife/api/dependencies.py`
- **Purpose:** Expose `SeattleAsianLife` Python modules over a local FastAPI + Uvicorn HTTP/JSON API with strict Pydantic validation, startup snapshot loading/in-memory caching, OpenAPI documentation (`/openapi.json`, `/docs`), and explicit error/empty/partial-availability semantics.
- **Endpoints:**
  - `GET /api/v1/places` — Query filtering (`keyword`, `category`, `cuisine`, `max_price`, `origin_lat`, `origin_lon`, `max_distance_m`, `limit`, `offset`) delegating directly to `search.search_places`.
  - `GET /api/v1/places/{place_id}` — Single destination detail record and missing-field summary (`404` when `place_id` is absent). An embedded `accessibility_summary` is optional and nullable.
  - `GET /api/v1/places/{place_id}/inspections` — Delegates to `inspections.get_inspection_history` and `get_latest_inspection`, preserving `confirmed`/`uncertain`/`unmatched`, `INSPECTION_DISCLAIMER`, nullable `establishment_id`, and optional nullable `latest_inspection`.
  - `GET /api/v1/places/{place_id}/accessibility` — Delegates to `accessibility.get_destination_accessibility` (`mode`, `radius_m`, plus parking visibility filters `include_unverified_parking`, `include_restricted_parking`), preserving `distance_unit="meters"`, `DISTANCE_CAVEAT`, and `source_availability`.
  - `GET /api/v1/health` — Process liveness and loaded package/API version.
  - `GET /api/v1/data-status` — Per-snapshot load state (`loaded` | `not_loaded` | `error`), counts, timestamps, licenses, and attributions across Places, Inspections, Metro GTFS, Sound Transit GTFS, Seattle Bike Racks, SDOT Off-Street/Street Parking, and OSM Parking.
- **Design rules:** Zero business logic duplication; strict JSON (`allow_nan=False`, `null` for `None`); structured validation/error responses (`422`/`404`/`503`). Tested via Pytest + HTTPX `TestClient`.

### Component 7 — React Web Frontend & Visualization (Foundation Implemented; Map/Detail UI on `feature/ui`)

- **Location & Build:** `frontend/` (`React 19` + `TypeScript` + `Vite` + `React Leaflet 5` + `Leaflet` + lightweight CSS + `Vitest` & React Testing Library; Node 22.12+ in the Node 22 series, pinned in `frontend/.nvmrc`). Built-in React state and custom hooks coordinate search and map selection.
- **Directory Ownership & Boundaries:**
  - `frontend/src/types/` (**David**): Shared TypeScript contracts (`common.ts`, `places.ts`, `inspections.ts`, `accessibility.ts`, `system.ts`, `components.ts`) matching `models.py` + Architecture V2 extensions (`SearchResult`, `InspectionHistoryResult`, `AccessibilitySummary`, `DataStatusResponse`, Parking V2 fields).
  - `frontend/src/api/` & `frontend/src/mocks/` (**David**): `MockPlacesApiClient`, `HttpPlacesApiClient`, `createPlacesApiClient()`, and `SYNTHETIC_*` datasets unblocking Johnson (`VITE_USE_MOCK_API=true` by default).
  - `frontend/src/hooks/` (**David**): `usePlaceSearch`, `usePlaceDetail`, `usePlaceAccessibility`, and `useDataStatus` with `AbortController` request cancellation and non-destructive error states.
  - `frontend/src/components/common/`, `search/`, `results/` (**David**): `DemoModeBanner`, `SearchFilterBar`, and `SearchResultsList` shell (extended in `feature/frontend-core`).
  - `frontend/src/components/map/` (**Johnson**, currently `MapViewPlaceholder.tsx` on `feature/web-foundation`): Interactive React Leaflet map, destination markers, bus/light-rail/bicycle layers, 3-group parking layers (`Unverified` hidden by default), and bidirectional place/facility selection.
  - `frontend/src/components/details/` (**Johnson**, currently `PlaceDetailPlaceholder.tsx`): Place overview panel, missing-field badges, external map/directions links, and responsive layout shell.
  - `frontend/src/components/inspections/` (**Johnson**, currently `InspectionHistoryPlaceholder.tsx`): Latest summary badge, historical inspection timeline, grouped violation table, `uncertain`/`unavailable`/`error` banners, and `INSPECTION_DISCLAIMER`.
  - `frontend/src/components/accessibility/` (**Johnson**, currently `AccessibilitySummaryPlaceholder.tsx`): Mode tabs (`walking`, `cycling`, `transit`, `driving`), nearby facility lists, per-category `source_availability` indicators, and partial-availability warnings.
  - `frontend/src/components/parking/` (**Johnson**, currently `ParkingControlsPlaceholder.tsx`): 3-group parking toggles (`Unverified` hidden by default), access restriction tags, verification badges, static-capacity notices, unknown-rate warnings, and source attribution.
- **Shared Frontend Contract (mock-first integration):** Root application wires `selectedPlaceId`, `onSelectPlace(placeId)`, `selectedFacilityId`, `onSelectFacility(facilityId)`, `parkingVisibility` (`showTransitAndBike`, `showPublicPermissive`, `showRestrictedCustomer`, `showUnverified: false`), independent `accessibilityState` plus shared `visibleFacilities`, and typed async states (`{ status: "idle" | "loading" | "success" | "error", data, error, lastUpdatedAt }`). See [Frontend Handoff Guide](./frontend_handoff.md).

---

### Canonical Distance, Missing-Value & Data Type Conventions

- **Canonical distance unit:** **meters (`float`)** across all internal functions and REST API responses (`distance_m`, `radius_m`, `distance_unit="meters"`). Frontend converts using `METERS_PER_KM = 1000.0` or `METERS_PER_MILE = 1609.344` for display only.
- **Leading-zero preservation:** `place_id`, `source_id`, `inspection_id`, `establishment_id`, `inspection_serial_num`, `zip_code`, `parcel_number`, and `route_ids` use Pandas nullable `"string"` dtype (never numeric).
- **Nullable numerics & dates:** `latitude`, `longitude`, `price`, `inspection_score`, `violation_points`, `match_score` use `"Float64"`; `capacity` uses `"Int64"`; `inspection_date` uses `"datetime64[ns]"` in cleaned DataFrames and ISO `YYYY-MM-DD` strings in `InspectionEvent`.
- **Missing-value representation & JSON safety:** `""` in CSV -> `pd.NA`/`pd.NaT` in DataFrames -> `None` (`null` in JSON) in Python `TypedDict` and FastAPI JSON returns. In `NearbyFacilitiesResult` and `AccessibilitySummary`, invalid `destination` and invalid/non-finite `radius_m` return `None` (`null` in JSON) so responses always satisfy strict `json.dumps(..., allow_nan=False)`.
- **Per-category `source_availability`:** `AccessibilitySummary` exposes optional `source_availability` (`transit`, `bicycle_parking`, `car_parking` -> `available` | `empty` | `not_loaded` | `error` with `record_count` and `nearby_count`). Availability is tracked **at the category level** rather than per sub-source: if one sub-source in a category succeeds (e.g., `seattle_offstreet` garages load while `seattle_street` street parking is missing or fails, or `metro_gtfs` loads without `sound_transit_gtfs`), the category reports `"available"` (or `"empty"`). Callers needing sub-source distinction inspect `GET /api/v1/data-status`, per-manifest acquisition status, or `facility_type` counts directly.
- **Status semantics:**
  - `results` / `available`: valid query returned one or more records.
  - `empty`: valid query completed with zero matches.
  - `unavailable`: unmatched establishment or no transportation source/coverage.
  - `uncertain`: ambiguous inspection or entity-resolution candidate flagged for review (never shown as confirmed).
  - `invalid_coordinates` / `invalid_origin`: missing or out-of-range coordinates.
  - `error`: upstream load/validation failure (`DataLoadError`), distinct from `empty` or `unavailable`.

### Proposed Shared Data Model & Parking Contract V2 Extension

*(Current canonical definitions live in `src/SeattleAsianLife/models.py`; Parking V2 fields below are proposed for Amendment 1 team approval before modifying `models.py`.)*

- **Place records (`PLACES_COLUMNS`):** `place_id` (required internal), `name` (required), `category` (required), `source` (required), `source_id` (required external); optional `cuisine`, `address`, `city`, `zip_code`, `latitude`, `longitude`, `price`, `website`, `opening_hours`, `updated_at`.
- **Inspection records (`INSPECTIONS_COLUMNS`):** `inspection_id` (required internal), `establishment_id` (required external), `inspection_serial_num` (required external), `business_name` (required), `inspection_date` (required), `inspection_result` (required), `source` (required); optional `address`, `city`, `zip_code`, `inspection_type`, `inspection_score`, `grade`, `inspection_closed_business`, `violation_type`, `violation_description`, `violation_points`.
- **Matching relationships (`MATCHES_COLUMNS`):** `place_id`, `establishment_id` (nullable), `match_status` (`confirmed` | `uncertain` | `unmatched`), `match_method`, `match_score`.
- **Transportation facility records (`FACILITIES_COLUMNS` + Proposed Parking V2 Extension):**
  - *Implemented required `FACILITY_TYPES` in `models.py` (merged in PR #31):* `bus_stop`, `light_rail_station`, `bicycle_rack`, `car_parking_lot`, `parking_garage`, `street_parking` (`address`, `capacity` `Int64`, `parking_rate`, `operating_hours`, `restrictions`, `route_ids`, `updated_at`).
  - *Proposed 7th type (Architecture V2, refining earlier `"offstreet_parking"` note):* `offstreet_parking_unknown` (admits ~622 valid deduplicated SDOT business-licensed facilities whose upstream `FAC_TYPE` is `None` without guessing garage vs. surface-lot classification).
  - *Proposed orthogonal parking attributes (additive nullable fields, pending team approval):*
    - `access_status`: `public` | `permissive` | `customers` | `permit` | `private` | `prohibited` | `unknown`
    - `verification_status`: `source_verified` | `cross_source_matched` | `manually_verified` | `unverified` | `conflict_flagged`
    - `pricing_status`: `paid` | `free` | `free_with_validation` | `unknown`
    - `source_provenance`: raw provider IDs and per-field provenance (keeping SDOT and OSM records auditable without merging conflicting `capacity`, `parking_rate`, or `access` silently).

## 2. Component Interactions to Accomplish Use Cases

### Component Architecture V2 and Data Flow

```text
Snapshots (Places, King County r878-4sxa, Metro/ST GTFS, Seattle GIS, BBBike OSM PBF)
   -> Python Core Ingestion, Cleaning & Conservative Entity Resolution
   -> In-Memory Normalized DataFrames (Search, Inspections, Accessibility)
   -> FastAPI REST Layer (/api/v1/places, inspections, accessibility, health, data-status)
   -> React + TypeScript UI (David: api/types/hooks/search/results <-> Johnson: map/details/inspections/accessibility/parking)
```

### End-to-End Walkthrough: Finding a Convenient, Clean Chinese Restaurant (UC1 + UC6)

1. At FastAPI startup (`dependencies.py`), `data_loader.py` / `data_processing.py`, `inspection_processing.py` / `matching.py`, and `transportation_data.py` / `parking_enrichment.py` load verified local snapshots (`data/raw/`) into cached DataFrames and expose snapshot status via `/api/v1/data-status`.
2. In React, the user enters `"Chinese"`, `max_price=20.0`, and a UW campus origin in David's `components/search/`. `usePlaceSearch` calls `GET /api/v1/places`, backed by `search.py` + `geospatial.py`, returning strict JSON `SearchResult` sorted by `distance_m`.
3. Selecting a result in `components/results/` or `components/map/` updates `selectedPlaceId`, triggering `GET /api/v1/places/{place_id}/inspections` and `GET /api/v1/places/{place_id}/accessibility`.
4. Johnson's `components/inspections/`, `components/accessibility/`, `components/parking/`, `components/details/`, and `components/map/` convert `distance_m` to `km`/`mi`, display `INSPECTION_DISCLAIMER`, `DISTANCE_CAVEAT`, `source_availability` warnings, distinguishable facility markers, and three-group parking controls (`Unverified` hidden by default).

## 3. Preliminary Plan, Priorities, and Amended Ownership (Pending Approval)

### Proposed Feature Priorities

- **P0 — Core Features:** Place discovery and search; category filtering; official food safety inspection integration; geographic distance calculation (meters); nearby bus stops and light rail stations; explicit missing-information handling; local React + FastAPI core MVP.
- **P1 — Extended Features:** Bicycle parking rack discovery; conservative SDOT–OSM off-street parking enrichment (`offstreet_parking_unknown`, access & verification badges); street parking information; parking rates and restrictions where supported; interactive React Leaflet layers; combined destination and accessibility filtering.
- **P2 — Optional Features:** Pedestrian and bicycle network routing; estimated travel times; detailed transit route schedules; advanced parking filters; multi-destination trip planning.
- **Future Work:** Real-time parking availability; real-time transit arrivals; dynamic multimodal route optimization; community reviews (#19).

### Proposed Team Ownership (Amendment 1 — Pending Team Approval)

- **David Xu (`dehuixu2002`) — Technical Lead, Backend, Frontend Core, Transportation & Parking:** Shared contracts (`models.py`), spec/repo/CI/packaging maintenance, `search.py`, `geospatial.py`, `accessibility.py`, `transportation_data.py`, FastAPI REST API (`src/SeattleAsianLife/api/`), React+TS foundation & mocks (`frontend/src/types/`, `api/`, `hooks/`, `components/search/`, `components/results/`), offline OSM PBF + SDOT parking enrichment (`parking_enrichment.py`), API & integration tests, and final E2E validation.
- **Johnson Zhang (`xinyz62`) — React Visualization and User Experience:** Interactive React Leaflet map (`frontend/src/components/map/`), place details (`details/`), inspection history UI (`inspections/`), accessibility panels (`accessibility/`), 3-group parking verification & restriction displays (`parking/`), `source_availability`/error UX, responsive layout & a11y, and Vitest + RTL component tests.
- **Wentao Yan (`Yan15T`) — Place Data Engineering (Unchanged):** Shared CSV/JSON readers (`data_loader.py`), place cleaning/classification (`data_processing.py`), real-world place acquisition & snapshots (coordinating optional reuse of `data/raw/osm/Seattle.osm.pbf`), provenance, and unit tests.
- **Evan Fan (`EvanFan1213`) — Food Inspection and Entity Matching (Unchanged):** King County `r878-4sxa` acquisition & cleaning (`inspection_processing.py`), establishment matching (`matching.py`), multi-violation grouping/history (`inspections.py`), quality/uncertainty handling, and unit tests.

### Testing & CI Requirements (Architecture V2)

- **Python Core & FastAPI (GitHub Actions Python 3.10, 3.12, 3.13):** Ruff lint + Pytest coverage preserving all offline geospatial/accessibility boundary checks, strict JSON (`allow_nan=False`), FastAPI HTTPX endpoint validation (`422`/`404`/`503`/partial `source_availability`), parking access/conflict/snapshot-integrity tests, and zero live external network calls in ordinary CI.
- **React Frontend (`.github/workflows/frontend.yaml`, Node 22 LTS):** Lockfile install (`npm ci`), TypeScript typecheck (`tsc --noEmit`), ESLint (`npm run lint`), Vitest + React Testing Library component/API/hook tests (`npm test`), and `vite build` verification.

## References

- [Functional Specification](./functional_specification.md)
- [Project Use Cases](../use_cases.md)
- [Project repository](https://github.com/dehuixu2002/SeattleAsianLife)
- [Pandas documentation](https://pandas.pydata.org/docs/)
