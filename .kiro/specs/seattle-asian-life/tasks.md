# SeattleAsianLife — Execution Plan (Kiro Tasks — Architecture V2)

**Status:** Architecture V2 update proposed for team review. Completed baseline tasks and PR #31 core search/accessibility tasks (`TASK-C1..C3`) are checked `[x]` on `main`; React, FastAPI, and Parking V2 tasks remain `[ ]` until approved, implemented, and tested.
**Requirements Reference:** [requirements.md](./requirements.md)
**Design Reference:** [design.md](./design.md)

---

## Phase 1 — Shared Infrastructure (Completed on `main`)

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

## Phase 2A — Architecture Amendment Gate (Current Phase)

- [ ] **TASK-ARCH-01 — Approve Architecture V2, Parking V2 Contract & Synchronize Issues**
  - **Related Requirements:** REQ-F-14, REQ-F-15, REQ-API-01, REQ-D-03, REQ-D-04, REQ-NF-02
  - **Owner:** All four members (proposed & coordinated by `dehuixu2002`)
  - **Files:** `docs/team_constitution.md`, `docs/functional_specification.md`, `docs/component_specification.md`, `docs/data_sources_and_contracts.md`, `docs/transportation_snapshots.md`, `docs/implementation_issues.md`, `.kiro/specs/seattle-asian-life/*`, `README.md`
  - **Definition of Done:** Architecture PR reviewed and explicitly confirmed by Johnson, Evan, Wentao, and David. Update issue #30 and open the workstream issues and branches. The architecture document is merged. The PR has yet to record a complete set of four confirmations. [PR #32](https://github.com/dehuixu2002/SeattleAsianLife/pull/32)

---

## Phase 2B — Core Python Data & Search Workstreams

### Workstream A — Place Data Engineering (`feature/data-processing` — Unchanged)

**Owner:** Wentao Yan (`Yan15T`)

- [x] **TASK-A1 — Implement Shared Loaders & Place Data Acquisition (`data_loader.py`)**
  - **Related Requirements:** REQ-F-01, REQ-D-01, REQ-D-02, REQ-E-01
  - **Related Issues:** #12, #9, #28
  - **Files:** `src/SeattleAsianLife/data_loader.py`, `tests/test_data_loader.py`
  - **Acceptance Criteria:** Implements `read_csv_records`, shared JSON helpers, and `load_places` (optionally reusing `data/raw/osm/Seattle.osm.pbf`), preserving leading zeros and raising `DataLoadError` on invalid inputs.

- [x] **TASK-A2 — Implement Place Cleaning, Classification & Deduplication (`data_processing.py`)**
  - **Related Requirements:** REQ-F-02, REQ-F-12, REQ-D-02, REQ-E-01
  - **Related Issues:** #12, #7, #9, #28
  - **Files:** `src/SeattleAsianLife/data_processing.py`, `tests/test_data_processing.py`
  - **Acceptance Criteria:** Implements `normalize_text`, `normalize_address`, and `clean_places`; preserves `pd.NA`; flags invalid/duplicate rows into `flagged_review_df`.

**Production enhancement evidence (PR #33):** Shared loaders now retain invalid
JSON booleans for review, verify snapshot checksums/provenance and wrap conversion
overflow. Place publication uses one atomic manifest; duplicate selection is
deterministic with conflict quarantine. Optional offline PBF extraction, explicit
Asian-evidence triage, actual Seattle-boundary validation and synthetic regression
tests are implemented. See [pipeline](../../../docs/place_data_processing.md) and
[real-data validation](../../../docs/place_data_validation.md). Parking resolution,
inspection entity matching and search implementation remain with their owners.

### Workstream B — Food Inspection and Entity Matching (`feature/inspections` — Unchanged)

**Owner:** Evan Fan (`EvanFan1213`)

- [ ] **TASK-B1 — Implement King County Inspection Acquisition & Normalization (`inspection_processing.py`)**
  - **Related Requirements:** REQ-F-01, REQ-F-02, REQ-D-02
  - **Related Issues:** #8, #12, #14, #29
  - **Files:** `src/SeattleAsianLife/inspection_processing.py`, `tests/test_inspection_processing.py`
  - **Acceptance Criteria:** Preserves `KING_COUNTY_RAW_DTYPES`, parses `inspection_date`, and outputs `INSPECTIONS_COLUMNS` + `flagged_review_df`.

- [ ] **TASK-B2 — Implement Establishment Matching & Inspection History (`matching.py`, `inspections.py`)**
  - **Related Requirements:** REQ-F-03, REQ-F-04, REQ-F-06, REQ-F-12
  - **Related Issues:** #8, #12, #14, #21, #22, #29
  - **Files:** `src/SeattleAsianLife/matching.py`, `src/SeattleAsianLife/inspections.py`, `tests/test_matching.py`, `tests/test_inspections.py`
  - **Acceptance Criteria:** Conservative `confirmed` / `uncertain` / `unmatched` matching; multi-violation grouping by `inspection_serial_num`; descending date sort; `INSPECTION_DISCLAIMER` included.

### Workstream C — Search, Transportation Data & Accessibility (`feature/search-accessibility`, Merged in PR #31)

**Owner:** David Xu (`dehuixu2002`)
*(Implemented, tested with regression coverage, and merged into `main` via PR #31 at `4a986c9`.)*

- [x] **TASK-C1 — Implement Transportation Acquisition & Normalization (`transportation_data.py`)**
  - **Related Requirements:** REQ-F-01, REQ-F-02, REQ-D-01, REQ-D-02
  - **Related Issues:** #7, #9, #15, #16, #18, #27

- [x] **TASK-C2 — Implement Geospatial Distance & Accessibility Queries (`geospatial.py`, `accessibility.py`)**
  - **Related Requirements:** REQ-F-07, REQ-F-08, REQ-F-09, REQ-F-10
  - **Related Issues:** #7, #9, #10, #11, #15, #16, #17, #18, #27

- [x] **TASK-C3 — Implement Place Search & Filtering (`search.py`)**
  - **Related Requirements:** REQ-F-05, REQ-F-07, REQ-E-01
  - **Related Issues:** #7, #9, #10, #11, #13, #15, #16, #17, #18, #27

---

## Phase 2C — Architecture V2 & Parking Integration Workstreams (Proposed — After Gate Approval)

### Workstream E — Offline OSM Extraction & Off-Street Parking Integration (`feature/offstreet-parking`)

**Proposed Owner:** David Xu (`dehuixu2002`)

- [ ] **TASK-PARK-01 — Reproducible BBBike OSM PBF Acquisition & Extended Parking Contract**
  - **Related Requirements:** REQ-F-15, REQ-D-03, REQ-D-04
  - **Files:** `src/SeattleAsianLife/models.py`, `src/SeattleAsianLife/parking_enrichment.py`, `examples/acquire_osm_parking.py`
  - **Acceptance Criteria:** Reuses/downloads BBBike Seattle PBF into gitignored `data/raw/osm/` with SHA-256 + bounding-box manifest; adds `offstreet_parking_unknown` + separated `access_status`, `verification_status`, `pricing_status`, and provenance metadata; keeps `osmium`/`shapely` optional.

- [ ] **TASK-PARK-02 — Conservative SDOT–OSM Resolution, Conflict Quarantine & Tests**
  - **Related Requirements:** REQ-F-15, REQ-D-03, REQ-D-04
  - **Files:** `src/SeattleAsianLife/parking_enrichment.py`, `tests/test_parking_enrichment.py`
  - **Acceptance Criteria:** Re-audits all 57 high-confidence PoC matches (and 22 operator-brand+polygon matches), rejects operator-only matching, detects 1:N/N:1 and capacity/access conflicts, excludes `private`/`prohibited` from public parking recommendations, separates raw SDOT vs. OSM ODbL layers, passes offline tests without Overpass.

### Workstream F — Shared React Web Foundation & Mock Contracts (`feature/web-foundation`, [Issue #35](https://github.com/dehuixu2002/SeattleAsianLife/issues/35))

**Owner:** David Xu (`dehuixu2002`)

- [x] **TASK-WEB-01 — Initialize React + TypeScript + Vite Skeleton, Shared Types, Mock Client & Frontend CI**
  - **Related Requirements:** REQ-F-14, REQ-NF-02
  - **Files:** `frontend/package.json`, `frontend/package-lock.json`, `frontend/src/types/`, `frontend/src/api/`, `frontend/src/mocks/data.ts`, `frontend/src/hooks/`, `frontend/src/components/`, `frontend/tests/`, `.github/workflows/frontend.yaml`, `docs/frontend_handoff.md`
  - **Acceptance Criteria:** Minimal runnable React 19 + Vite + React Leaflet shell with strict TypeScript DTOs matching `models.py` + Architecture V2 extensions, switchable `MockPlacesApiClient` / `HttpPlacesApiClient` unblocking Johnson (`#30`) without FastAPI, offline Vitest + RTL tests, and lockfile-backed Node 22 CI (`npm ci`, `typecheck`, `lint`, `test`, `build`).
  - **Verification:** Vitest covers the HTTP boundary (including explicit `null` Pydantic fields and serialized Python outputs), numeric input validation/debouncing, request races, and selection. Isolated headless Chrome exercised Mock and controlled proxied/absolute HTTP modes in development and production builds. [PR #37](https://github.com/dehuixu2002/SeattleAsianLife/pull/37)

### Workstream G — FastAPI REST Backend (`feature/api`)

**Proposed Owner:** David Xu (`dehuixu2002`)

The local API starter exposes the v1 routes and runs against canonical fixtures. Production
snapshot and inspection integrations, plus evidence-backed Parking V2 fields, remain open.
[API startup and data handoff](../../../docs/api_development.md)

- [ ] **TASK-API-01 — Implement FastAPI Endpoints, Pydantic Validation & Startup Snapshot Cache**
  - **Related Requirements:** REQ-API-01, REQ-E-01
  - **Files:** `src/SeattleAsianLife/api/app.py`, `src/SeattleAsianLife/api/dependencies.py`, `src/SeattleAsianLife/api/schemas.py`, `pyproject.toml`
  - **Acceptance Criteria:** Implements `GET /api/v1/places`, `/places/{place_id}`, `/places/{place_id}/inspections`, `/places/{place_id}/accessibility`, `/health`, `/data-status` wrapping Python modules cleanly with strict JSON (`allow_nan=False`), explicit `null` tolerance matching Pydantic models, OpenAPI schema, and zero business-logic duplication. **Legacy parking adapter rule:** provide evidence-based `access_status`, `verification_status`, `pricing_status`, and applicable `source_provenance` for legacy parking records only where supported by upstream attributes (`FAC_TYPE`, `PARKING_CATEGORY`, `RPZ_ZONE`, rate fields); unsupported values must remain `unknown` or `unverified`, and facilities must never be marked unrestricted `public` merely for appearing in an upstream dataset. Meaningful default public-parking coverage depends on Parking V2 (`TASK-PARK-01`/`TASK-PARK-02`).

- [ ] **TASK-API-02 — FastAPI & Error-Boundary Test Suite (`Pytest + HTTPX`)**
  - **Related Requirements:** REQ-API-01, REQ-NF-02
  - **Files:** `tests/test_api.py`
  - **Acceptance Criteria:** Verifies validation errors (`422`), unknown `place_id` (`404`), unloaded snapshot (`503`), partial `source_availability`, strict JSON compliance, explicit `null` optional fields matching `frontend/src/api/responseValidation.ts`, and evidence-based legacy parking metadata mapping offline.

### Workstream D — React Visualization & UX (`feature/ui` — Updated)

**Owner:** Johnson Zhang (`xinyz62`)

- [ ] **TASK-D1 — Implement React Leaflet Map, Details, Inspection, Accessibility & Parking Components**
  - **Related Requirements:** REQ-F-06, REQ-F-11, REQ-F-14, REQ-F-15, REQ-E-01
  - **Related Issues:** #7, #8, #9, #14, #15, #16, #21, #22, #30
  - **Dependencies:** `feature/web-foundation` shared types + mock API client (starts without waiting for FastAPI)
  - **Files:** `frontend/src/components/map/`, `frontend/src/components/details/`, `frontend/src/components/inspections/`, `frontend/src/components/accessibility/`, `frontend/src/components/parking/`
  - **Acceptance Criteria:** Interactive React Leaflet map with distinguishable place/transit/bike/parking layers, 3 parking visibility groups (`Unverified` hidden by default), meter-to-km/mi display with `DISTANCE_CAVEAT`, `INSPECTION_DISCLAIMER`, `source_availability` & static-capacity/unknown-price warnings, responsive a11y layout, and Vitest + React Testing Library tests.

### Workstream H — React Search Core & State Coordination (`feature/frontend-core`)

**Proposed Owner:** David Xu (`dehuixu2002`)

- [ ] **TASK-FE-01 — Implement Search Controls, Result List, Hooks & Root Selection Coordination**
  - **Related Requirements:** REQ-F-05, REQ-F-14
  - **Dependencies:** `feature/web-foundation`
  - **Files:** `frontend/src/hooks/`, `frontend/src/components/search/`, `frontend/src/components/results/`, `frontend/src/App.tsx`
  - **Acceptance Criteria:** Connects search filters, UW campus origin presets, sorted results, selection state synchronization with Johnson's map/detail components, and frontend component tests.

---

## Phase 3 — End-to-End Full-Stack Integration (`TASK-INT-01`)

- [ ] **TASK-INT-01 — Full-Stack Local Integration, Real Snapshots & Final Delivery**
  - **Related Requirements:** REQ-F-01 through REQ-F-15, REQ-API-01, REQ-D-03, REQ-D-04, REQ-NF-01, REQ-NF-02
  - **Related Issues:** #7, #8, #9, #12, #15, #16, #27–#30
  - **Owner:** All team members (integration coordinated by `dehuixu2002`)
  - **Dependencies:** Workstreams A, B, C, D, E, F, G, H merged
  - **Files:** `tests/test_integration.py`, `frontend/`, `README.md`, `examples/`
  - **Acceptance Criteria:** Replaces mock API responses with live local FastAPI endpoints wired to real place, inspection, GTFS, SDOT, and conservative OSM parking snapshots; passes local E2E UC1–UC6 checks, Python + Frontend CI, and startup documentation verification.
