# SeattleAsianLife — Execution Plan (Kiro Tasks)

**Status:** Proposed execution plan for team review (feature tasks not yet started; ownership on hold)  
**Requirements Reference:** [requirements.md](./requirements.md)  
**Design Reference:** [design.md](./design.md)

> Tasks below are organized into a **Pre-Feature Infrastructure Gate** followed by **four parallel component workstreams** and **Integration & Delivery**. Do not check off feature tasks until implemented and verified on their branches.

---

## Phase 1 — Shared Infrastructure (Pre-Development Gate)

- [x] **TASK-001 — Package Configuration & Reproducible Environment**
  - **Related Requirements:** REQ-NF-01
  - **Files:** `pyproject.toml`, `environment.yaml`, `.gitignore`, `README.md`
  - **Definition of Done:** Editable install passes; `conda-forge` environment synchronized including build dependencies for `--no-build-isolation`.

- [x] **TASK-002 — CI Workflow & Baseline Contract Tests**
  - **Related Requirements:** REQ-NF-01
  - **Files:** `.github/workflows/testsuite.yaml`, `tests/test_smoke.py`
  - **Definition of Done:** Local `pytest --cov` and `ruff check .` pass; GitHub Actions configured for Python 3.10, 3.12, and 3.13.

- [x] **TASK-003 — Shared Schema Contracts, Dtypes & Synthetic Fixtures**
  - **Related Requirements:** REQ-D-01, REQ-D-02
  - **Files:** `src/SeattleAsianLife/models.py`, `tests/fixtures/sample_*.csv`, `tests/fixtures/expected_outputs.json`
  - **Definition of Done:** Canonical dtypes, TypedDict return structures, coordinate/column validators, synthetic fixtures, and expected outputs validated offline.

---

## Phase 2 — Four Parallel Component Workstreams

*(Proposed ownership below is **on hold pending team confirmation**.)*

### Workstream A — General Data Processing (`feature/data-processing`)

**Proposed Owner (On Hold):** Wentao Yan (`Yan15T`)

- [ ] **TASK-A1 — Implement Shared Loaders & Place/Transportation Acquisition (`data_loader.py`)**
  - **Related Requirements:** REQ-F-01, REQ-D-01, REQ-D-02, REQ-E-01
  - **Related Issues:** #12, #9
  - **Dependencies:** TASK-003
  - **Files:** `src/SeattleAsianLife/data_loader.py`
  - **Acceptance Criteria:** Implements `read_csv_records`, `load_places`, and `load_transportation_facilities` for reproducible local snapshots (`data/raw/`), preserves leading zeros via `models.py` dtypes, returns `SourceMetadata`, and raises `DataLoadError` on invalid files or missing columns.
  - **Required Unit Tests:** `tests/test_data_loader.py`.
  - **Priority:** P0

- [ ] **TASK-A2 — Implement Shared Normalizers & Place/Transportation Cleaning (`data_processing.py`)**
  - **Related Requirements:** REQ-F-02, REQ-F-12, REQ-D-02, REQ-E-01
  - **Related Issues:** #12, #7, #9
  - **Dependencies:** TASK-003
  - **Files:** `src/SeattleAsianLife/data_processing.py`
  - **Acceptance Criteria:** Implements `normalize_text`, `normalize_address`, `clean_places`, and `clean_transportation_facilities`; preserves `pd.NA` for missing prices/capacities/rates; flags invalid coordinates/duplicates into `flagged_review_df`.
  - **Required Unit Tests:** `tests/test_data_processing.py`.
  - **Priority:** P0

---

### Workstream B — Food Inspection Integration (`feature/inspections`)

**Proposed Owner (On Hold):** Evan Fan (`EvanFan1213`)

- [ ] **TASK-B1 — Implement Inspection Acquisition, Normalization & Matching (`inspections.py`)**
  - **Related Requirements:** REQ-F-01, REQ-F-02, REQ-F-04, REQ-F-12
  - **Related Issues:** #8, #12, #14
  - **Dependencies:** TASK-003 (reuses shared `read_csv_records` / `normalize_*` helpers when available, or tests offline with `sample_inspections_raw.csv` & `sample_places_clean.csv`)
  - **Files:** `src/SeattleAsianLife/inspections.py`
  - **Acceptance Criteria:** `load_inspections` and `clean_inspections` preserve leading-zero IDs/parcels and parse `inspection_date`; `match_inspections` outputs `confirmed`, `uncertain` (never auto-merged), and `unmatched`.
  - **Required Unit Tests:** `tests/test_inspections.py`.
  - **Priority:** P0

- [ ] **TASK-B2 — Implement Multi-Violation Grouping & History Contracts (`inspections.py`)**
  - **Related Requirements:** REQ-F-03, REQ-F-06, REQ-D-02
  - **Related Issues:** #8, #14, #21, #22
  - **Dependencies:** TASK-003 (`sample_inspections_clean.csv`, `sample_matches.csv`, `expected_outputs.json`)
  - **Files:** `src/SeattleAsianLife/inspections.py`
  - **Acceptance Criteria:** `get_inspection_history` and `get_latest_inspection` return `InspectionHistoryResult` / `InspectionSummary`, group violations by `inspection_serial_num`, sort descending by date, attach `INSPECTION_DISCLAIMER`, and never treat `unavailable`/`uncertain` as safe.
  - **Required Unit Tests:** `tests/test_inspections.py`.
  - **Priority:** P0

---

### Workstream C — Search & Geospatial Accessibility (`feature/search-accessibility`)

**Proposed Owner (On Hold):** David Xu (`dehuixu2002`)

- [ ] **TASK-C1 — Implement Geospatial Distance & Spatial Queries (`geospatial.py`)**
  - **Related Requirements:** REQ-F-07, REQ-D-02
  - **Related Issues:** #9, #10, #11, #15, #17
  - **Dependencies:** TASK-003 (`sample_facilities.csv`, `expected_outputs.json`)
  - **Files:** `src/SeattleAsianLife/geospatial.py`
  - **Acceptance Criteria:** Implements `calculate_distance` (meters) and `find_nearby_facilities` returning `NearbyFacilitiesResult`; handles identical coords (`0.0` m), known distances, exact boundary (`<= radius_m`), invalid/missing coords, and ascending sort.
  - **Required Unit Tests:** `tests/test_geospatial.py`.
  - **Priority:** P0

- [ ] **TASK-C2 — Implement Transportation Accessibility Queries (`accessibility.py`)**
  - **Related Requirements:** REQ-F-08, REQ-F-09, REQ-F-10
  - **Related Issues:** #7, #9, #15, #16, #18 (User Stories #12, #13)
  - **Dependencies:** TASK-C1
  - **Files:** `src/SeattleAsianLife/accessibility.py`
  - **Acceptance Criteria:** `get_nearby_transit_stops` (P0), `get_nearby_bicycle_parking` (P1), `get_nearby_car_parking` (P1), and `get_destination_accessibility` return `NearbyFacilitiesResult` / `AccessibilitySummary` with explicit `available`/`empty`/`invalid_coordinates`/`unavailable` statuses.
  - **Required Unit Tests:** `tests/test_accessibility.py`.
  - **Priority:** P0 (transit) / P1 (bike & car parking)

- [ ] **TASK-C3 — Implement Place Search & Filtering (`search.py`)**
  - **Related Requirements:** REQ-F-05, REQ-F-07, REQ-E-01
  - **Related Issues:** #7, #9, #10, #11, #13, #15, #16, #17, #18
  - **Dependencies:** TASK-C1
  - **Files:** `src/SeattleAsianLife/search.py`
  - **Acceptance Criteria:** `search_places` returns `SearchResult` (`status` = `"results"` | `"empty"` | `"invalid_origin"` | `"error"`), enforces `max_price` strictly on non-null prices, and computes `distance_m` via `geospatial.py`.
  - **Required Unit Tests:** `tests/test_search.py`.
  - **Priority:** P0

---

### Workstream D — User Interface & Visualization (`feature/ui`)

**Proposed Owner (On Hold):** Johnson Zhang (`xinyz62`)

- [ ] **TASK-D1 — Confirm UI Framework & Implement Views (`app.py`)**
  - **Related Requirements:** REQ-F-06, REQ-F-11, REQ-E-01
  - **Related Issues:** #7, #8, #9, #14, #15, #16, #21, #22
  - **Dependencies:** TASK-003 (`tests/fixtures/` and `models.py` contracts)
  - **Files:** `src/SeattleAsianLife/app.py`, `pyproject.toml` (only if an approved UI dependency is added)
  - **Acceptance Criteria:** `build_place_summary` returns `PlaceDetailSummary`; UI renders search results, inspection histories, transportation accessibility, map markers, directions links, and explicit missing-data/static-data notices.
  - **Required Unit Tests:** `tests/test_app.py`.
  - **Priority:** P0 (core views) / P1 (map markers & combined accessibility filters)

---

## Phase 3 — Integration, Quality, and Final Delivery

- [ ] **TASK-INT-01 — End-to-End Integration, Examples & Release Readiness**
  - **Related Requirements:** REQ-F-01 through REQ-F-12, REQ-NF-01
  - **Related Issues:** #7, #8, #9, #12, #15, #16
  - **Owner:** All team members (pending confirmation)
  - **Dependencies:** Workstreams A, B, C, D merged
  - **Files:** `tests/test_integration.py`, `examples/`, `README.md`
  - **Acceptance Criteria:** End-to-end integration test exercises UC1 + UC6; reproducible examples and documentation complete; GitHub Actions CI passes on `main`.
  - **Priority:** P0
