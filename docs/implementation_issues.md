# SeattleAsianLife — Proposed Implementation Issues & Branch Plan

**Status:** **DRAFT FOR TEAM REVIEW** — Ownership assignments are provisional until all four team members confirm the team agreement Pull Request. Do not create remote GitHub issues or assign teammates until confirmed.  
**Related Planning Docs:** [team_constitution.md](./team_constitution.md), [.kiro/specs/seattle-asian-life/tasks.md](../.kiro/specs/seattle-asian-life/tasks.md), [.kiro/specs/seattle-asian-life/design.md](../.kiro/specs/seattle-asian-life/design.md)

Existing use-case issues `#7`–`#22` remain untouched. The four implementation issues below match the non-overlapping component boundaries in the Team Constitution and Component Specification.

---

## Issue A — Place Data Engineering

- **Proposed Future Branch:** `feature/data-processing`
- **Proposed Owner (Provisional):** Wentao Yan (`Yan15T`)
- **Related Use Cases & Issues:** UC4 (`#12`), plus foundational place snapshots for UC1–UC6 (`#7`, `#9`, `#15`, `#16`, `#17`, `#18`)

### Objective
Implement general-purpose file-loading utilities (`data_loader.py`) and reproducible place acquisition, Asian destination classification, cleaning, normalization, deduplication, and quality validation (`data_processing.py`).

### Acceptance Criteria & Testing
- `read_csv_records`, shared JSON helpers, and `load_places` preserve leading-zero dtypes from `models.py`, return `SourceMetadata`, and raise `DataLoadError` on retrieval/schema errors.
- `normalize_text`, `normalize_address`, and `clean_places` preserve `pd.NA` for missing prices/coordinates and flag invalid/duplicate rows into `flagged_review_df`.
- Unit tests (`tests/test_data_loader.py`, `tests/test_data_processing.py`) pass with docstrings and clean `ruff check .`.

---

## Issue B — Food Inspection and Entity Matching

- **Proposed Future Branch:** `feature/inspections`
- **Proposed Owner (Provisional):** Evan Fan (`EvanFan1213`)
- **Related Use Cases & Issues:** UC3 (`#8`, `#14`, `#21`, `#22`), UC1 (`#9`, `#15`), UC4 (`#12`)

### Objective
Implement King County inspection snapshot loading and normalization (`inspection_processing.py`), safe establishment-to-place entity matching (`matching.py`), multi-violation grouping, and inspection history retrieval (`inspections.py`).

### Acceptance Criteria & Testing
- Reuses shared CSV/text helpers where available while keeping inspection-specific rules encapsulated.
- `match_inspections` outputs `confirmed`, `uncertain` (never auto-merged), or `unmatched`.
- `get_inspection_history` and `get_latest_inspection` return `InspectionHistoryResult` / `InspectionSummary`, group violations by `inspection_serial_num`, sort descending by date, and never present missing/unmatched records as satisfactory safety.
- Unit tests (`tests/test_inspection_processing.py`, `tests/test_matching.py`, `tests/test_inspections.py`) pass offline against `tests/fixtures/` and `expected_outputs.json`.

---

## Issue C — Search, Transportation Data, and Geospatial Accessibility

- **Proposed Future Branch:** `feature/search-accessibility`
- **Proposed Owner (Provisional):** David Xu (`dehuixu2002`)
- **Related Use Cases & Issues:** UC1 (`#9`, `#15`), UC2 (`#7`, `#16`), UC5 (`#10`, `#11`, `#13`, `#17`, `#18`), UC6 (User Stories #12, #13)

### Objective
Implement transportation snapshot acquisition & normalization (`transportation_data.py`), canonical meter-based geospatial calculations (`geospatial.py`), transit/bike/car accessibility queries (`accessibility.py`), and destination search/filtering (`search.py`), alongside cross-component integration.

### Acceptance Criteria & Testing
- `load_transportation_facilities` and `clean_transportation_facilities` normalize GTFS/Seattle GIS/OSM snapshots into `FACILITIES_COLUMNS`/`FACILITIES_DTYPES`.
- `calculate_distance` (meters) and `find_nearby_facilities` return `NearbyFacilitiesResult` handling identical coords (`0.0` m), known distances, exact boundary (`<= radius_m`), invalid/missing coords, and ascending distance sorting.
- `get_nearby_transit_stops` (P0), `get_nearby_bicycle_parking` (P1), `get_nearby_car_parking` (P1), and `get_destination_accessibility` return JSON-safe `NearbyFacilitiesResult` / `AccessibilitySummary` (`None` for invalid coords/radius, explicit `available`/`empty`/`invalid_coordinates`/`unavailable`/`error` statuses, and per-category `source_availability`).
- `search_places` returns `SearchResult`, excludes unknown prices from `max_price` filtering, and uses `max_distance_m` in meters.
- Unit tests (`tests/test_transportation_data.py`, `tests/test_geospatial.py`, `tests/test_accessibility.py`, `tests/test_search.py`) cover all 10 required geospatial/accessibility scenarios.

---

## Issue D — Application and Visualization

- **Proposed Future Branch:** `feature/ui`
- **Proposed Owner (Provisional):** Johnson Zhang (`xinyz62`)
- **Related Use Cases & Issues:** UC1–UC3, UC5–UC6 (`#7`, `#8`, `#9`, `#14`, `#15`, `#16`, `#21`, `#22`)

### Objective
Select a lightweight UI framework with team agreement (Streamlit candidate, not mandatory) and implement `app.py` and `visualization.py` for destination search, filter controls, place details, inspection histories, transportation accessibility, map visualization with distinguishable facility markers, and startup documentation.

### Acceptance Criteria & Testing
- `build_place_summary` returns `PlaceDetailSummary` and stays decoupled from spatial/data-processing modules; initial development uses clearly labeled mock services conforming to `models.py` contracts.
- Map visualization distinguishes destination categories, transit stops, bicycle parking, and car parking markers, converting internal meters to km/miles for presentation with `DISTANCE_CAVEAT`.
- Explicitly displays missing prices, unavailable inspections, static-only parking info, per-category `source_availability` (noting category-level aggregation across garages vs. street parking), and `error` notices distinct from `empty` results.
- Unit/application tests (`tests/test_app.py`) pass with docstrings and clean `ruff check .`.
