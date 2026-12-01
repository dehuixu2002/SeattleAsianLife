# SeattleAsianLife — Execution Plan (Kiro Tasks)

**Status:** Proposed execution plan for team review (feature tasks not yet started)  
**Requirements Reference:** [requirements.md](./requirements.md)  
**Design Reference:** [design.md](./design.md)

> Tasks below are organized into a **Pre-Feature Infrastructure Gate** followed by **four parallel workstreams** and **Integration & Delivery**. Do not check off feature tasks until implemented and verified on their branches.

---

## Phase 1 — Shared Infrastructure (Pre-Development Gate)

- [x] **TASK-001 — Package Configuration & Reproducible Environment**
  - **Related Requirements:** REQ-NF-01
  - **Owner:** Technical Lead / All team members (review)
  - **Files:** `pyproject.toml`, `environment.yaml`, `.gitignore`, `README.md`
  - **Definition of Done:** `pip install -e ".[dev]"` passes; `conda-forge` environment synchronized.

- [x] **TASK-002 — CI Workflow & Baseline Smoke Test**
  - **Related Requirements:** REQ-NF-01
  - **Owner:** Technical Lead / All team members (review)
  - **Files:** `.github/workflows/testsuite.yaml`, `tests/test_smoke.py`
  - **Definition of Done:** Local `pytest --cov` and `ruff check .` pass; GitHub Actions ready to run on PR.

- [x] **TASK-003 — Shared Schema Contracts & Synthetic Test Fixtures**
  - **Related Requirements:** REQ-D-01, REQ-D-02
  - **Owner:** Technical Lead / All team members (review)
  - **Files:** `src/SeattleAsianLife/models.py`, `tests/fixtures/sample_*.csv`
  - **Definition of Done:** Place, inspection, match, and transportation facility schemas and synthetic fixtures validated offline.

---

## Phase 2 — Four Parallel Feature Workstreams

### Workstream A — Data Engineering (`feature/data-processing`)

**Proposed Owner:** Wentao Yan (`Yan15T`) — *subject to team confirmation*

- [ ] **TASK-A1 — Implement `data_loader.py` for Places, Inspections & Transportation**
  - **Related Requirements:** REQ-F-01, REQ-D-01, REQ-D-02, REQ-E-01
  - **Related Issues:** #12, #8, #9
  - **Dependencies:** TASK-003 (coordinates with `dehuixu2002` on GTFS/GIS transportation schema)
  - **Files:** `src/SeattleAsianLife/data_loader.py`
  - **Acceptance Criteria:** `load_places`, `load_inspections`, and `load_transportation_facilities` load CSV/JSON/GeoJSON/GTFS, validate required columns, return provenance metadata, and raise `DataLoadError` on errors.
  - **Required Unit Tests:** `tests/test_data_loader.py` (valid loads, missing columns, invalid paths, mocked HTTP failures).
  - **Priority:** P0

- [ ] **TASK-A2 — Implement Cleaning, Normalization & Deduplication (`data_processing.py`)**
  - **Related Requirements:** REQ-F-02, REQ-F-12, REQ-D-02, REQ-E-01
  - **Related Issues:** #12, #7, #9
  - **Dependencies:** TASK-003
  - **Files:** `src/SeattleAsianLife/data_processing.py`
  - **Acceptance Criteria:** `clean_places`, `clean_inspections`, and `clean_transportation_facilities` normalize text/addresses, validate coordinates/numerics/dates, preserve `pd.NA`, and output flagged review DataFrames.
  - **Required Unit Tests:** `tests/test_data_processing.py` (duplicates, missing prices/rates/capacities, invalid coordinates, empty inputs).
  - **Priority:** P0

---

### Workstream B — Food Inspection Integration (`feature/inspections`)

**Proposed Owner:** Evan Fan (`EvanFan1213`) — *subject to team confirmation*

- [ ] **TASK-B1 — Implement Safe Place-to-Establishment Matching (`match_inspections`)**
  - **Related Requirements:** REQ-F-04, REQ-F-12
  - **Related Issues:** #8, #12, #14
  - **Dependencies:** TASK-003 (develops independently against `tests/fixtures/sample_places_clean.csv` and `sample_inspections_raw.csv`)
  - **Files:** `src/SeattleAsianLife/inspections.py`
  - **Acceptance Criteria:** Deterministic matches marked `"confirmed"`; ambiguous candidates marked `"uncertain"` (never auto-merged); unmatched places preserved as `"unmatched"`.
  - **Required Unit Tests:** `tests/test_inspections.py`.
  - **Priority:** P0

- [ ] **TASK-B2 — Implement Grouped Inspection History & Availability Statuses**
  - **Related Requirements:** REQ-F-03, REQ-F-06, REQ-D-02
  - **Related Issues:** #8, #14, #21, #22
  - **Dependencies:** TASK-B1 (or `tests/fixtures/sample_matches.csv`)
  - **Files:** `src/SeattleAsianLife/inspections.py`
  - **Acceptance Criteria:** Multi-violation rows grouped by `inspection_serial_num`, sorted descending by `inspection_date`, with explicit `"unavailable"` / `"uncertain"` statuses and historical disclaimers.
  - **Required Unit Tests:** `tests/test_inspections.py`.
  - **Priority:** P0

---

### Workstream C — Search, Geospatial & Transportation Accessibility (`feature/search-accessibility`)

**Proposed Owner:** David Xu (`dehuixu2002`) — *subject to team confirmation*

- [ ] **TASK-C1 — Implement Geospatial Distance & Spatial Queries (`geospatial.py`)**
  - **Related Requirements:** REQ-F-07, REQ-D-02
  - **Related Issues:** #9, #10, #11, #15, #17
  - **Dependencies:** TASK-003 (develops independently against `tests/fixtures/sample_facilities.csv`)
  - **Files:** `src/SeattleAsianLife/geospatial.py`
  - **Acceptance Criteria:** `validate_coordinates`, `calculate_distance`, and `find_nearby_facilities` handle identical coords (`0.0`), known Seattle distances, exact boundary (`<= radius_m`), invalid/missing coords, and ascending distance sorting.
  - **Required Unit Tests:** `tests/test_geospatial.py` covering all coordinate/boundary cases.
  - **Priority:** P0

- [ ] **TASK-C2 — Implement Transportation Accessibility Queries (`accessibility.py`)**
  - **Related Requirements:** REQ-F-08, REQ-F-09, REQ-F-10
  - **Related Issues:** #7, #9, #15, #16, #18 (User Stories #12, #13)
  - **Dependencies:** TASK-C1
  - **Files:** `src/SeattleAsianLife/accessibility.py`
  - **Acceptance Criteria:** `get_nearby_transit_stops` (P0), `get_nearby_bicycle_parking` (P1), `get_nearby_car_parking` (P1), and `get_destination_accessibility` filter by `facility_type`, preserve missing rates/capacities as unavailable, and return explicit unavailable statuses on empty results or missing destination coordinates.
  - **Required Unit Tests:** `tests/test_accessibility.py`.
  - **Priority:** P0 (transit) / P1 (bike & car parking)

- [ ] **TASK-C3 — Implement Place Search & Filtering (`search.py`)**
  - **Related Requirements:** REQ-F-05, REQ-F-07, REQ-E-01
  - **Related Issues:** #7, #9, #10, #11, #13, #15, #16, #17, #18
  - **Dependencies:** TASK-C1
  - **Files:** `src/SeattleAsianLife/search.py`
  - **Acceptance Criteria:** Case-insensitive keyword/category/cuisine filtering, strict `max_price` excluding unknown prices, straight-line origin distance sorting via `geospatial.py`, and clean empty DataFrames.
  - **Required Unit Tests:** `tests/test_search.py`.
  - **Priority:** P0

---

### Workstream D — User Interface & Visualization (`feature/ui`)

**Proposed Owner:** Johnson Zhang (`xinyz62`) — *subject to team confirmation*

- [ ] **TASK-D1 — Confirm UI Framework & Implement Search, Inspection & Map Views (`app.py`)**
  - **Related Requirements:** REQ-F-06, REQ-F-11, REQ-E-01
  - **Related Issues:** #7, #8, #9, #14, #15, #16, #21, #22
  - **Dependencies:** TASK-003 (develops against `tests/fixtures/` contracts in parallel)
  - **Files:** `src/SeattleAsianLife/app.py`, `pyproject.toml` (only if an approved UI dependency is added)
  - **Acceptance Criteria:** Renders search controls, place details, dated inspection history, transportation accessibility summaries, interactive map with distinguishable markers (destinations, transit, bike parking, car parking), external directions links, and explicit missing-data/static-data notices.
  - **Required Unit Tests:** `tests/test_app.py`.
  - **Priority:** P0 (core views) / P1 (map markers & combined accessibility filters)

---

## Phase 3 — Integration, Quality, and Final Delivery

- [ ] **TASK-INT-01 — End-to-End Integration, Examples & Release Readiness**
  - **Related Requirements:** REQ-F-01 through REQ-F-12, REQ-NF-01
  - **Related Issues:** #7, #8, #9, #12, #15, #16
  - **Owner:** All team members (coordinated by `dehuixu2002`)
  - **Dependencies:** Workstreams A, B, C, D merged
  - **Files:** `tests/test_integration.py`, `examples/`, `README.md`
  - **Acceptance Criteria:** End-to-end integration test exercises UC1 + UC6; reproducible examples and documentation complete; GitHub Actions CI passes on `main`.
  - **Priority:** P0
