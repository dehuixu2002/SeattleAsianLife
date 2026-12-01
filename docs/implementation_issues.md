# SeattleAsianLife — Proposed Implementation Issues & Branch Plan

**Status:** **DRAFT ON HOLD FOR TEAM REVIEW** — Ownership assignments are on hold pending team discussion. Do not create remote GitHub issues or assign teammates until confirmed by the team.  
**Related Planning Docs:** [.kiro/specs/seattle-asian-life/tasks.md](../.kiro/specs/seattle-asian-life/tasks.md), [.kiro/specs/seattle-asian-life/design.md](../.kiro/specs/seattle-asian-life/design.md)

Existing use-case issues `#7`–`#22` remain untouched. The four implementation issues below align with the updated Component Specification and proposed team ownership.

---

## Issue A — Data Engineering: Place, Inspection & Transportation Ingestion and Cleaning

- **Proposed Branch:** `feature/data-processing`
- **Proposed Owner (Unconfirmed):** Wentao Yan (`Yan15T`)
- **Related Use Cases & Issues:** UC4 (`#12`), plus foundational data for UC1–UC6 (`#7`, `#8`, `#9`, `#15`, `#16`, `#17`, `#18`)

### Objective
Implement reproducible data loading (`data_loader.py`) and Pandas-based cleaning, normalization, deduplication, and provenance tracking (`data_processing.py`) for OpenStreetMap places, King County inspections (`r878-4sxa`), and transportation datasets (GTFS / Seattle GIS / OSM), in coordination with David Xu on transportation schemas.

### Acceptance Criteria & Testing
- `load_places`, `load_inspections`, `load_transportation_facilities` validate required columns and raise `DataLoadError` on retrieval/schema errors.
- `clean_places`, `clean_inspections`, `clean_transportation_facilities` conform to `models.py` contracts, preserve `pd.NA` for missing prices/rates/capacities, and flag invalid/duplicate rows.
- Unit tests (`tests/test_data_loader.py`, `tests/test_data_processing.py`) pass with docstrings and clean `ruff check .`.

---

## Issue B — Food Inspection Integration

- **Proposed Branch:** `feature/inspections`
- **Proposed Owner (Unconfirmed):** Evan Fan (`EvanFan1213`)
- **Related Use Cases & Issues:** UC3 (`#8`, `#14`, `#21`, `#22`), UC1 (`#9`, `#15`), UC4 (`#12`)

### Objective
Implement safe place-to-establishment entity matching, grouped multi-violation inspection history, and availability status reporting (`inspections.py`).

### Acceptance Criteria & Testing
- `match_inspections` outputs `confirmed`, `uncertain`, or `unmatched` without auto-merging uncertain matches.
- `get_inspection_history` and `get_latest_inspection` group rows by `inspection_serial_num`, sort descending by `inspection_date`, include source attribution/disclaimers, and distinguish `unavailable` from safe status.
- Unit tests (`tests/test_inspections.py`) pass offline against `tests/fixtures/` with docstrings and clean `ruff check .`.

---

## Issue C — Place Search, Geospatial & Transportation Accessibility

- **Proposed Branch:** `feature/search-accessibility`
- **Proposed Owner (Unconfirmed):** David Xu (`dehuixu2002`)
- **Related Use Cases & Issues:** UC1 (`#9`, `#15`), UC2 (`#7`, `#16`), UC5 (`#10`, `#11`, `#13`, `#17`, `#18`), UC6 (User Stories #12, #13)

### Objective
Implement geospatial distance/radius utilities (`geospatial.py`), transit/bike/car accessibility queries (`accessibility.py`), and place search/filtering (`search.py`).

### Acceptance Criteria & Testing
- `validate_coordinates`, `calculate_distance`, and `find_nearby_facilities` handle identical coords (`0.0`), known Seattle distances, boundary `<= radius_m`, invalid/missing coords, and ascending distance sorting.
- `get_nearby_transit_stops` (P0), `get_nearby_bicycle_parking` (P1), `get_nearby_car_parking` (P1), and `get_destination_accessibility` preserve missing capacities/rates and distinguish static capacity from live availability.
- `search_places` excludes unknown prices from `max_price` filtering and returns empty DataFrames cleanly.
- Unit tests (`tests/test_geospatial.py`, `tests/test_accessibility.py`, `tests/test_search.py`) cover all 10 required geospatial/accessibility scenarios.

---

## Issue D — User Interface and Map Visualization

- **Proposed Branch:** `feature/ui`
- **Proposed Owner (Unconfirmed):** Johnson Zhang (`xinyz62`)
- **Related Use Cases & Issues:** UC1–UC3, UC5–UC6 (`#7`, `#8`, `#9`, `#14`, `#15`, `#16`, `#21`, `#22`)

### Objective
Select the UI framework with team agreement and implement `app.py` for destination search, place details, inspection histories, transportation accessibility display, map visualization with distinguishable facility markers, and external directions links.

### Acceptance Criteria & Testing
- Presentation logic (`build_place_summary` and UI components) stays decoupled from spatial/data-processing modules.
- Map visualization distinguishes destination categories, transit stops, bicycle parking, and car parking markers when feasible.
- Explicitly displays missing prices, unavailable inspections, straight-line distance caveats, static-only parking info, and retrieval errors distinct from empty results.
- Unit/integration tests (`tests/test_app.py`) pass with docstrings and clean `ruff check .`.
