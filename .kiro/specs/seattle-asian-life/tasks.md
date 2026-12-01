# SeattleAsianLife — Execution Plan (Kiro Tasks)

**Status:** Proposed execution plan for team review (feature tasks not yet started; assignments provisional until team approval)  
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

*(Proposed ownership below remains **provisional** until all four team members confirm the team agreement PR.)*

### Workstream A — Place Data Engineering (`feature/data-processing`)

**Proposed Owner (Provisional):** Wentao Yan (`Yan15T`)

- [ ] **TASK-A1 — Implement Shared Loaders & Place Data Acquisition (`data_loader.py`)**
  - **Related Requirements:** REQ-F-01, REQ-D-01, REQ-D-02, REQ-E-01
  - **Related Issues:** #12, #9
  - **Dependencies:** TASK-003 (`sample_places_raw.csv`)
  - **Files:** `src/SeattleAsianLife/data_loader.py`
  - **Acceptance Criteria:** Implements `read_csv_records`, shared JSON helpers, and `load_places` for reproducible local place snapshots (`data/raw/`), preserves leading zeros via `models.py` dtypes, returns `SourceMetadata`, and raises `DataLoadError` on invalid files or missing columns.
  - **Required Unit Tests:** `tests/test_data_loader.py`.
  - **Priority:** P0

- [ ] **TASK-A2 — Implement Place Cleaning, Classification & Deduplication (`data_processing.py`)**
  - **Related Requirements:** REQ-F-02, REQ-F-12, REQ-D-02, REQ-E-01
  - **Related Issues:** #12, #7, #9
  - **Dependencies:** TASK-003 (`sample_places_raw.csv`, `sample_places_clean.csv`)
  - **Files:** `src/SeattleAsianLife/data_processing.py`
  - **Acceptance Criteria:** Implements `normalize_text`, `normalize_address`, and `clean_places`; classifies Asian restaurants/cafés/groceries/cultural destinations; preserves `pd.NA` for missing prices/coordinates; flags invalid/duplicate rows into `flagged_review_df`.
  - **Required Unit Tests:** `tests/test_data_processing.py`.
  - **Priority:** P0

---

### Workstream B — Food Inspection and Entity Matching (`feature/inspections`)

**Proposed Owner (Provisional):** Evan Fan (`EvanFan1213`)

- [ ] **TASK-B1 — Implement King County Inspection Acquisition & Normalization (`inspection_processing.py`)**
  - **Related Requirements:** REQ-F-01, REQ-F-02, REQ-D-02
  - **Related Issues:** #8, #12, #14
  - **Dependencies:** TASK-003 (`sample_inspections_raw.csv`, `sample_inspections_clean.csv`; reuses `read_csv_records`/`normalize_*` when available)
  - **Files:** `src/SeattleAsianLife/inspection_processing.py`
  - **Acceptance Criteria:** `load_inspections` and `clean_inspections` preserve leading-zero IDs/parcels (`KING_COUNTY_RAW_DTYPES`), parse `inspection_date`, and output `INSPECTIONS_COLUMNS` + `flagged_review_df`.
  - **Required Unit Tests:** `tests/test_inspection_processing.py`.
  - **Priority:** P0

- [ ] **TASK-B2 — Implement Establishment Matching & Inspection History (`matching.py`, `inspections.py`)**
  - **Related Requirements:** REQ-F-03, REQ-F-04, REQ-F-06, REQ-F-12
  - **Related Issues:** #8, #12, #14, #21, #22
  - **Dependencies:** TASK-003 (`sample_places_clean.csv`, `sample_inspections_clean.csv`, `sample_matches.csv`, `expected_outputs.json`)
  - **Files:** `src/SeattleAsianLife/matching.py`, `src/SeattleAsianLife/inspections.py`
  - **Acceptance Criteria:** `match_inspections` outputs `confirmed`, `uncertain` (never auto-merged), and `unmatched`; `get_inspection_history` and `get_latest_inspection` return `InspectionHistoryResult` / `InspectionSummary`, group violations by `inspection_serial_num`, sort descending by date, attach `INSPECTION_DISCLAIMER`, and never treat `unavailable`/`uncertain` as safe.
  - **Required Unit Tests:** `tests/test_matching.py`, `tests/test_inspections.py`.
  - **Priority:** P0

---

### Workstream C — Search, Transportation Data & Geospatial Accessibility (`feature/search-accessibility`)

**Proposed Owner (Provisional):** David Xu (`dehuixu2002`)

- [ ] **TASK-C1 — Implement Transportation Acquisition & Normalization (`transportation_data.py`)**
  - **Related Requirements:** REQ-F-01, REQ-F-02, REQ-D-01, REQ-D-02
  - **Related Issues:** #7, #9, #15, #16, #18 (User Stories #12, #13)
  - **Dependencies:** TASK-003 (`sample_facilities.csv`)
  - **Files:** `src/SeattleAsianLife/transportation_data.py`
  - **Acceptance Criteria:** `load_transportation_facilities` and `clean_transportation_facilities` load GTFS/Seattle GIS/OSM local snapshots (`FACILITIES_COLUMNS`, `FACILITIES_DTYPES`), preserve `pd.NA` for missing capacities/rates and leading zeros in `route_ids`, and flag invalid coordinates.
  - **Required Unit Tests:** `tests/test_transportation_data.py`.
  - **Priority:** P0 (transit) / P1 (bike & car parking)

- [ ] **TASK-C2 — Implement Geospatial Distance & Accessibility Queries (`geospatial.py`, `accessibility.py`)**
  - **Related Requirements:** REQ-F-07, REQ-F-08, REQ-F-09, REQ-F-10
  - **Related Issues:** #7, #9, #10, #11, #15, #16, #17, #18 (User Stories #12, #13)
  - **Dependencies:** TASK-003 (`sample_facilities.csv`, `expected_outputs.json`)
  - **Files:** `src/SeattleAsianLife/geospatial.py`, `src/SeattleAsianLife/accessibility.py`
  - **Acceptance Criteria:** `calculate_distance` (meters), `find_nearby_facilities`, `get_nearby_transit_stops` (P0), `get_nearby_bicycle_parking` (P1), `get_nearby_car_parking` (P1), and `get_destination_accessibility` return `NearbyFacilitiesResult` / `AccessibilitySummary`; handle identical coords (`0.0` m), boundary `<= radius_m`, invalid/missing coords, empty results, and ascending distance sort.
  - **Required Unit Tests:** `tests/test_geospatial.py`, `tests/test_accessibility.py`.
  - **Priority:** P0 (distance & transit) / P1 (bike & car parking)

- [x] **TASK-C3 — Implement Place Search & Filtering (`search.py`)**
  - **Related Requirements:** REQ-F-05, REQ-F-07, REQ-E-01
  - **Related Issues:** #7, #9, #10, #11, #13, #15, #16, #17, #18
  - **Dependencies:** TASK-C2 (`geospatial.py`), TASK-003 (`sample_places_clean.csv`, `expected_outputs.json`)
  - **Files:** `src/SeattleAsianLife/search.py`
  - **Acceptance Criteria:** `search_places` returns `SearchResult` (`status` = `"results"` | `"empty"` | `"invalid_origin"` | `"error"`), enforces `max_price` strictly on non-null prices, and computes `distance_m` via `geospatial.py`.
  - **Required Unit Tests:** `tests/test_search.py`.
  - **Priority:** P0

---

### Workstream D — Application and Visualization (`feature/ui`)

**Proposed Owner (Provisional):** Johnson Zhang (`xinyz62`)

- [ ] **TASK-D1 — Confirm Framework & Implement App & Map Visualization (`app.py`, `visualization.py`)**
  - **Related Requirements:** REQ-F-06, REQ-F-11, REQ-E-01
  - **Related Issues:** #7, #8, #9, #14, #15, #16, #21, #22
  - **Dependencies:** TASK-003 (`tests/fixtures/` and `models.py` contracts; uses mock services until integration)
  - **Files:** `src/SeattleAsianLife/app.py`, `src/SeattleAsianLife/visualization.py`, `pyproject.toml` (only if an approved UI dependency is added)
  - **Acceptance Criteria:** `build_place_summary` returns `PlaceDetailSummary`; UI renders search filters, results, place details, inspection histories, transportation accessibility, map markers (destinations, transit, bike parking, car parking), directions links, and explicit missing-data/static-data notices; includes startup documentation.
  - **Required Unit Tests:** `tests/test_app.py`.
  - **Priority:** P0 (core views) / P1 (map markers & combined accessibility filters)

---

## Phase 3 — Integration, Quality, and Final Delivery

- [ ] **TASK-INT-01 — End-to-End Integration, Examples & Release Readiness**
  - **Related Requirements:** REQ-F-01 through REQ-F-12, REQ-NF-01
  - **Related Issues:** #7, #8, #9, #12, #15, #16
  - **Owner:** All team members (coordinated by `dehuixu2002`, pending confirmation)
  - **Dependencies:** Workstreams A, B, C, D merged
  - **Files:** `tests/test_integration.py`, `examples/`, `README.md`
  - **Acceptance Criteria:** End-to-end integration test exercises UC1 + UC6; reproducible examples and documentation complete; GitHub Actions CI passes on `main`.
  - **Priority:** P0
