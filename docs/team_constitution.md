# SeattleAsianLife — Team Constitution & Development Responsibility Agreement

**Course:** CSE 583 — Software Development for Data Scientists (Autumn 2026)  
**Repository:** <https://github.com/dehuixu2002/SeattleAsianLife>  
**Status:** Original baseline **APPROVED BY ALL FOUR TEAM MEMBERS** in [PR #26](https://github.com/dehuixu2002/SeattleAsianLife/pull/26) (merged `a7543a3`). **Amendment 1 (Section 10 — Architecture V2, Parking Integration & Updated Responsibilities)** is **PROPOSED — PENDING TEAM APPROVAL**.

> **Dependency note:** David Xu's core search, geospatial, GTFS/SDOT acquisition, and accessibility implementation was merged into `main` via [PR #31](https://github.com/dehuixu2002/SeattleAsianLife/pull/31) (`4a986c9`). Section 10 below records Architecture V2 and updated responsibilities separately pending team confirmation in [PR #32](https://github.com/dehuixu2002/SeattleAsianLife/pull/32).

---

## 1. Agreed Team Responsibilities

### David Xu — Technical Lead and Core Developer (`dehuixu2002`)

**Primary responsibilities:**
- System architecture and shared interface contracts (`models.py`)
- Spec-driven development coordination
- Repository and branch management
- GitHub Actions and continuous integration
- Python package configuration and dependency management
- Search and filtering
- Geographic distance calculations and spatial proximity queries
- Transportation data acquisition and normalization
- Public transit accessibility, bicycle parking discovery, and automobile parking discovery
- Cross-component integration, end-to-end testing, and release preparation

**Proposed modules:** `search.py`, `geospatial.py`, `accessibility.py`, `transportation_data.py`

David will also maintain shared infrastructure and coordinate changes to public interfaces.

### Wentao Yan — Place Data Engineering (`Yan15T`)

**Primary responsibilities:**
- Real-world place data acquisition and reproducible data snapshots
- General-purpose data-loading utilities
- Place data cleaning and normalization
- Asian business and destination classification
- Address and coordinate normalization
- Duplicate detection and missing-value handling
- Data provenance, attribution, and place data quality validation
- Unit tests, docstrings, and relevant documentation

**Proposed modules:** `data_loader.py`, `data_processing.py`

**Primary deliverable:** A reproducible pipeline transforming raw place records into validated records conforming to the shared place-data contract.

### Evan Fan — Food Inspection and Entity Matching (`EvanFan1213`)

**Primary responsibilities:**
- Acquisition of official King County food inspection data
- Inspection-specific cleaning and normalization
- Establishment name and address normalization
- Place-to-establishment entity matching
- `confirmed`, `uncertain`, and `unmatched` relationship handling
- Grouping multiple violations associated with one inspection
- Latest inspection retrieval and historical inspection retrieval
- Validation of matching quality
- Unit tests, docstrings, and relevant documentation

**Proposed modules:** `inspection_processing.py`, `matching.py`, `inspections.py`

**Primary deliverable:** A reliable inspection subsystem providing source-attributed inspection information for selected places. Missing or unmatched inspection records must never be presented as evidence of satisfactory food safety.

### Johnson Zhang — Application and Visualization (`xinyz62`)

**Primary responsibilities:**
- Application framework selection, subject to team agreement (Streamlit is a candidate, not a mandatory framework; prefer a lightweight architecture suited to the course project)
- Search interface and category, budget, and distance filter controls
- Search results presentation and place detail views
- Food inspection history and transportation accessibility presentation
- Map visualization and transit, bicycle parking, and automobile parking markers
- Empty-result and unavailable-information states
- Application startup documentation
- UI and application-level testing

**Proposed modules:** `app.py`, `visualization.py`

**Primary deliverable:** A usable application allowing users to discover destinations and understand available food safety and transportation information.

---

## 2. Workload Balance

- David will take additional responsibility for technical leadership, shared infrastructure, transportation functionality, and final integration.
- The other three team members have approximately balanced workloads and independently own meaningful technical deliverables.
- The team does not establish rigid contribution percentages or grading allocations.
- Workload should be reassessed if a data source, technical dependency, or implementation task becomes unexpectedly difficult.
- No team member is expected to complete another member's entire assigned component.
- All members are responsible for understanding, reviewing, testing, and documenting their own contributions.

---

## 3. Contract-First Parallel Development

The team will follow contract-first development:

1. Agree on shared data schemas and public function interfaces (`src/SeattleAsianLife/models.py`).
2. Use shared synthetic fixtures and expected outputs (`tests/fixtures/`).
3. Implement components independently on feature branches.
4. Use mock services where another component is not yet available.
5. Integrate real implementations incrementally.
6. Verify the integrated application using automated tests.

### Independent Development Inputs

- **Wentao (`Yan15T`):** Develops using raw place fixtures (`sample_places_raw.csv`) and the normalized place contract (`PLACES_COLUMNS`, `PLACES_DTYPES`).
- **Evan (`EvanFan1213`):** Develops using normalized place fixtures (`sample_places_clean.csv`), raw/normalized inspection fixtures (`sample_inspections_raw.csv`, `sample_inspections_clean.csv`), match fixtures (`sample_matches.csv`), and `expected_outputs.json`.
- **David (`dehuixu2002`):** Develops search, transportation acquisition/normalization, and spatial accessibility functions using normalized place and transportation fixtures (`sample_places_clean.csv`, `sample_facilities.csv`, `expected_outputs.json`).
- **Johnson (`xinyz62`):** Develops the application using mock search, inspection, and accessibility services conforming to `SearchResult`, `InspectionSummary`, `InspectionHistoryResult`, `AccessibilitySummary`, and `PlaceDetailSummary`.

No developer needs to wait for another developer to finish an entire component before starting work. Mock services must be clearly labeled as development or testing infrastructure and must never be misrepresented as functioning production integrations.

---

## 4. Shared Interface Change Policy

Shared models, schemas, function signatures, and output contracts in `src/SeattleAsianLife/models.py` are team-wide dependencies. When a developer needs to change a public interface:

1. Explain the reason for the change.
2. Identify affected components.
3. Discuss the proposed change with affected developers.
4. Update the relevant specification, type definitions, and fixtures.
5. Update affected tests.
6. Coordinate integration before merging incompatible changes.

Unilateral breaking changes to shared interfaces should be avoided. David coordinates shared interface changes, with affected component owners participating in the decision.

---

## 5. Git and Collaboration Agreement

The team follows a lightweight GitHub Flow:

- The `main` branch remains stable.
- Development takes place in dedicated feature branches.
- Changes are submitted through reasonably small, independently reviewable Pull Requests.
- Developers regularly synchronize their feature branches with the latest `main`.
- Each developer owns their component's implementation, unit tests, and docstrings.
- Automated checks (`.github/workflows/testsuite.yaml`) should pass before merging.
- At least one other team member should review each Pull Request before merging whenever practical.
- David coordinates integration, merge conflicts, and repository maintenance; David's own Pull Requests should also be reviewed by another team member.
- Never force-push, rewrite shared Git history, or overwrite unrelated team contributions.

**Proposed future feature branches (not yet created):**
- `feature/search-accessibility`
- `feature/data-processing`
- `feature/inspections`
- `feature/ui`

---

## 6. Definition of Done

A development task is complete when:

- The implementation satisfies its agreed requirements.
- Public interfaces conform to the shared contracts.
- Relevant unit tests have been added and existing tests continue to pass.
- Code follows the agreed Ruff linting standards.
- Public functions and modules have appropriate docstrings.
- Data limitations and error behavior are documented.
- The implementation does not contain unreported mock behavior.
- The developer has reviewed and understands the submitted code.
- The Pull Request has been reviewed and integrated as appropriate.

Each member should provide meaningful code contributions rather than only administrative or presentation work.

---

## 7. Communication and Progress Tracking

Team members should:

- Communicate progress and blockers regularly.
- Notify affected developers before changing shared interfaces.
- Keep relevant GitHub issues and Pull Requests updated.
- Ask for assistance when a dependency or implementation problem blocks progress.
- Participate in integration testing and final presentation preparation.

GitHub serves as the primary durable record for technical decisions, tasks, code review, and contributions. Meeting frequency, messaging channels, and response-time expectations remain open for team discussion and are not fixed in advance.

---

## 8. Scope and Priorities

- Preserve the existing P0, P1, P2, and Future Work distinctions.
- Prioritize a working end-to-end application before optional functionality.
- Advanced routing, real-time transit arrivals, and real-time parking availability must not delay the core project.
- When implementation difficulties arise, prioritize correctness, testing, reproducibility, and integration over adding more features.

---

## 9. Team Approval Record

All four members independently confirmed acceptance of this agreement, their assigned responsibilities, and the collaboration workflow through explicit comments on [PR #26](https://github.com/dehuixu2002/SeattleAsianLife/pull/26). These are comment-based confirmations, not formal GitHub review approvals. Confirmation dates below use America/Los_Angeles time (PST, UTC−08:00).

| Team Member | GitHub Username | Approval Status | Confirmation Date | Evidence |
| --- | --- | --- | --- | --- |
| David Xu | `dehuixu2002` | Confirmed by explicit comment | 2026-12-01 | [Confirmation](https://github.com/dehuixu2002/SeattleAsianLife/pull/26#issuecomment-7327545319) |
| Evan Fan | `EvanFan1213` | Confirmed by explicit comment | 2026-12-01 | [Confirmation](https://github.com/dehuixu2002/SeattleAsianLife/pull/26#issuecomment-7327566828) |
| Johnson Zhang | `xinyz62` | Confirmed by explicit comment | 2026-12-01 | [Confirmation](https://github.com/dehuixu2002/SeattleAsianLife/pull/26#issuecomment-7327569127) |
| Wentao Yan | `Yan15T` | Confirmed by explicit comment | 2026-12-01 | [Confirmation](https://github.com/dehuixu2002/SeattleAsianLife/pull/26#issuecomment-7327568601) |

---

## 10. Amendment 1 — Architecture V2, Parking Integration & Updated Responsibilities (Pending Team Approval)

**Status:** **PENDING TEAM APPROVAL** — Proposed via `docs/architecture-update` on December 2, 2026. Historical baseline Sections 1–9 and PR #26 confirmations remain unchanged as the historical project record. No implementation of Amendment 1 shared contracts, FastAPI backend, or React frontend may bypass team review.

### 10.1 Architectural Upgrade Summary (V1 → V2)

1. **Single Official Web Architecture (React + FastAPI):** Replaces the previously tentative Streamlit candidate (`app.py`, `visualization.py`) with a local-first **React + TypeScript + Vite + React Leaflet** frontend backed by a **FastAPI + Uvicorn + Pydantic** REST API wrapping the existing `SeattleAsianLife` Python package (`Pandas`-based logic).
2. **Core Python Library Preserved:** All existing `src/SeattleAsianLife/` business modules remain independently importable, testable, and usable without running FastAPI or React.
3. **Reusable Streamlit Work Check:** Inspection of `feature/ui` (`a7543a3`) confirmed that no Streamlit UI code has been committed yet; therefore, migrating to React preserves all teammate work cleanly without discarding code.
4. **Multi-Source Parking Data Integration:** Adopts offline BBBike Seattle OSM PBF extraction (`data/raw/osm/Seattle.osm.pbf`) alongside SDOT (`Public_Garages_and_Parking_Lots`, `Parking_Features`) using strict conservative entity resolution and an extended parking contract (`offstreet_parking_unknown`, explicit `access_status`, `verification_status`, and field-level provenance).

### 10.2 Amended Team Responsibilities (Pending Confirmation)

- **David Xu — Technical Lead, Backend, Frontend Core, Transportation & Parking (`dehuixu2002`)**
  - *Retained:* Search & filtering, geospatial meter math, GTFS/SDOT acquisition, transportation accessibility, repo/branch management, CI, and integration.
  - *Added:* FastAPI backend architecture and REST API (`GET /api/v1/places`, `/places/{place_id}`, `/places/{place_id}/inspections`, `/places/{place_id}/accessibility`, `/health`, `/data-status`), Pydantic validation & strict JSON serialization, snapshot startup loading/caching, API Pytest+HTTPX tests, React/Vite/TypeScript foundation, shared TS types (`frontend/src/types/`), API client & mock providers (`frontend/src/api/`), hooks (`frontend/src/hooks/`), search controls (`frontend/src/components/search/`), result list (`frontend/src/components/results/`), global selection state, SDOT–OSM off-street parking enrichment & conservative entity resolution, and final end-to-end validation.
- **Johnson Zhang — React Visualization and User Experience (`xinyz62`)**
  - *Replaces Streamlit workstream with substantive React ownership:* Interactive React Leaflet map (`frontend/src/components/map/`), distinguishable place and transit/bike/car parking map layers, place detail panels (`frontend/src/components/details/`), food inspection history & violation displays (`frontend/src/components/inspections/`), transportation accessibility panels (`frontend/src/components/accessibility/`), parking access restriction & verification indicators across the 3 display groups (`frontend/src/components/parking/`), source-availability and data-quality warnings, responsive UI/UX & accessibility, and Vitest + React Testing Library component tests for owned components.
  - *Parallel unblock guarantee:* Uses typed mock API responses and mock fixtures provided by `feature/web-foundation` (`frontend/src/api/`) so React component development and testing can proceed immediately without waiting for the production FastAPI backend.
- **Wentao Yan — Place Data Engineering (`Yan15T`) — UNCHANGED**
  - Retains full ownership of real-world place acquisition (`data_loader.py`), cleaning/normalization (`data_processing.py`), Asian destination classification, data quality, unit tests, and documentation. Coordinates optional reuse of `data/raw/osm/Seattle.osm.pbf` where helpful without changing ownership.
- **Evan Fan — Food Inspection and Entity Matching (`EvanFan1213`) — UNCHANGED**
  - Retains full ownership of King County `r878-4sxa` acquisition and cleaning (`inspection_processing.py`), entity matching (`matching.py`), multi-violation grouping & inspection history (`inspections.py`), quality/uncertainty handling, unit tests, and documentation.

### 10.3 Proposed New Shared Contracts & Branch Plan

- **REST API v1 Contract:** Strict JSON (`null` for missing values, `meters` internal unit, `source_availability` preserved) documented in [component_specification.md](./component_specification.md) and [design.md](../.kiro/specs/seattle-asian-life/design.md).
- **Parking Contract V2 Extension:** Preserves the 6 `FACILITY_TYPES` in `models.py` and proposes adding `offstreet_parking_unknown` plus separated `access_status`, `verification_status`, `pricing_status`, and provenance metadata documented in [data_sources_and_contracts.md](./data_sources_and_contracts.md) and [transportation_snapshots.md](./transportation_snapshots.md).
- **Proposed Active/Future Development Branches (created/synchronized after Amendment 1 approval):**
  - `feature/web-foundation` (David) — Shared React skeleton, TypeScript types, API client interfaces, and mock fixtures
  - `feature/api` (David) — FastAPI REST backend wrapping `SeattleAsianLife`
  - `feature/frontend-core` (David) — Search UI, state coordination, and backend integration
  - `feature/ui` (Johnson — existing branch retained) — React Leaflet map, detail/inspection/accessibility/parking visualization components
  - `feature/offstreet-parking` (David) — Offline OSM PBF extraction and conservative SDOT–OSM parking resolution
  - `feature/data-processing` (Wentao — existing branch retained) — Place data pipeline
  - `feature/inspections` (Evan — existing branch retained) — Food inspection pipeline

### 10.4 Amendment 1 Team Approval Record (Pending Full Confirmation)

| Team Member | GitHub Username | Amendment 1 Status | Confirmation Date | Evidence |
| --- | --- | --- | --- | --- |
| David Xu | `dehuixu2002` | Pending review (author) | — | Awaiting full team confirmation on [PR #32](https://github.com/dehuixu2002/SeattleAsianLife/pull/32) |
| Evan Fan | `EvanFan1213` | Pending review | — | Awaiting Architecture PR confirmation |
| Johnson Zhang | `xinyz62` | Pending review | — | Awaiting Architecture PR confirmation |
| Wentao Yan | `Yan15T` | Approved (`fd2321b` prior to `origin/main` merge) | 2026-12-03 | [PR #32 Review](https://github.com/dehuixu2002/SeattleAsianLife/pull/32) (`PRR_kwDOVcKj0M8AAAABcERmTQ`; re-review may be required after conflict-resolution push) |
