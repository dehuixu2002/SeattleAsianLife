# SeattleAsianLife — Proposed Implementation Issues & Branch Plan

**Status:** **DRAFT ON HOLD FOR TEAM REVIEW** — Ownership assignments are on hold pending team discussion. Do not create remote GitHub issues or assign teammates until confirmed by the team.  
**Related Planning Docs:** [.kiro/specs/seattle-asian-life/tasks.md](../.kiro/specs/seattle-asian-life/tasks.md), [.kiro/specs/seattle-asian-life/design.md](../.kiro/specs/seattle-asian-life/design.md)

Existing use-case issues `#7`–`#22` remain untouched. The four implementation issues below match the non-overlapping component boundaries in the updated Component Specification.

---

## Issue A — General Data Processing: Shared Utilities, Place & Transportation Ingestion

- **Proposed Branch:** `feature/data-processing`
- **Proposed Owner (On Hold):** Wentao Yan (`Yan15T`)
- **Related Use Cases & Issues:** UC4 (`#12`), plus foundational place/transportation snapshots for UC1–UC6 (`#7`, `#9`, `#15`, `#16`, `#17`, `#18`)

### Objective
Implement shared tabular/JSON file-loading helpers (`data_loader.py`) and Pandas-based normalization, deduplication, and provenance tracking (`data_processing.py`) for place and transportation local snapshots.

### Acceptance Criteria & Testing
- `read_csv_records`, `load_places`, and `load_transportation_facilities` preserve leading-zero dtypes from `models.py`, return `SourceMetadata`, and raise `DataLoadError` on retrieval/schema errors.
- `normalize_text`, `normalize_address`, `clean_places`, and `clean_transportation_facilities` preserve `pd.NA` for missing prices/rates/capacities and flag invalid/duplicate rows into `flagged_review_df`.
- Unit tests (`tests/test_data_loader.py`, `tests/test_data_processing.py`) pass with docstrings and clean `ruff check .`.

---

## Issue B — Food Inspection Integration

- **Proposed Branch:** `feature/inspections`
- **Proposed Owner (On Hold):** Evan Fan (`EvanFan1213`)
- **Related Use Cases & Issues:** UC3 (`#8`, `#14`, `#21`, `#22`), UC1 (`#9`, `#15`), UC4 (`#12`)

### Objective
Implement inspection-specific snapshot loading and normalization (`load_inspections`, `clean_inspections`), safe establishment-to-place matching (`match_inspections`), multi-violation grouping, and inspection history retrieval (`inspections.py`).

### Acceptance Criteria & Testing
- Reuses shared CSV/text helpers where available while keeping inspection-specific rules encapsulated in `inspections.py`.
- `match_inspections` outputs `confirmed`, `uncertain` (never auto-merged), or `unmatched`.
- `get_inspection_history` and `get_latest_inspection` return `InspectionHistoryResult` / `InspectionSummary`, group violations by `inspection_serial_num`, sort descending by date, and distinguish `unavailable`/`uncertain` from safe status.
- Unit tests (`tests/test_inspections.py`) pass offline against `tests/fixtures/` and `expected_outputs.json`.

---

## Issue C — Search and Geospatial Accessibility

- **Proposed Branch:** `feature/search-accessibility`
- **Proposed Owner (On Hold):** David Xu (`dehuixu2002`)
- **Related Use Cases & Issues:** UC1 (`#9`, `#15`), UC2 (`#7`, `#16`), UC5 (`#10`, `#11`, `#13`, `#17`, `#18`), UC6 (User Stories #12, #13)

### Objective
Implement canonical meter-based geospatial calculations (`geospatial.py`), transit/bike/car accessibility queries (`accessibility.py`), and destination search/filtering (`search.py`).

### Acceptance Criteria & Testing
- `calculate_distance` (meters) and `find_nearby_facilities` return `NearbyFacilitiesResult` handling identical coords (`0.0` m), known distances, exact boundary (`<= radius_m`), invalid/missing coords, and ascending distance sorting.
- `get_nearby_transit_stops` (P0), `get_nearby_bicycle_parking` (P1), `get_nearby_car_parking` (P1), and `get_destination_accessibility` return `NearbyFacilitiesResult` / `AccessibilitySummary` with explicit `available`/`empty`/`invalid_coordinates`/`unavailable` statuses.
- `search_places` returns `SearchResult`, excludes unknown prices from `max_price` filtering, and uses `max_distance_m` in meters.
- Unit tests (`tests/test_geospatial.py`, `tests/test_accessibility.py`, `tests/test_search.py`) cover all 10 required geospatial/accessibility scenarios.

---

## Issue D — User Interface and Map Visualization

- **Proposed Branch:** `feature/ui`
- **Proposed Owner (On Hold):** Johnson Zhang (`xinyz62`)
- **Related Use Cases & Issues:** UC1–UC3, UC5–UC6 (`#7`, `#8`, `#9`, `#14`, `#15`, `#16`, `#21`, `#22`)

### Objective
Select the UI framework with team agreement and implement `app.py` for destination search, place details, inspection histories, transportation accessibility display, map visualization with distinguishable facility markers, and external directions links.

### Acceptance Criteria & Testing
- `build_place_summary` returns `PlaceDetailSummary` and stays decoupled from spatial/data-processing modules.
- Map visualization distinguishes destination categories, transit stops, bicycle parking, and car parking markers when feasible, converting internal meters to km/miles for presentation with `DISTANCE_CAVEAT`.
- Explicitly displays missing prices, unavailable inspections, static-only parking info, and `error` notices distinct from `empty` results.
- Unit/integration tests (`tests/test_app.py`) pass with docstrings and clean `ruff check .`.
