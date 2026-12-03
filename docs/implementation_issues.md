# SeattleAsianLife — Implementation Issues & Architecture V2 Branch Plan

**Status:** **ARCHITECTURE V2 SYNC PROPOSAL (PENDING FULL TEAM APPROVAL)** — Live GitHub Issues `#28`–`#30` and new workstream issues must only be synchronized on GitHub **after** all four team members confirm Architecture V2 ([PR #32](https://github.com/dehuixu2002/SeattleAsianLife/pull/32)). Original use-case issues `#7`–`#22` remain untouched.
**Related Planning Docs:** [team_constitution.md](./team_constitution.md), [component_specification.md](./component_specification.md), [.kiro/specs/seattle-asian-life/tasks.md](../.kiro/specs/seattle-asian-life/tasks.md), [.kiro/specs/seattle-asian-life/design.md](../.kiro/specs/seattle-asian-life/design.md)

---

## Existing vs. Proposed Issue Synchronization Plan

| GitHub Issue | Current State | Proposed Architecture V2 Scope & Branch | Owner | Sync Action After Approval |
| --- | --- | --- | --- | --- |
| `#7`–`#22` | Open `[Use Case]` issues | Preserved unchanged as functional trace targets | Team | Keep untouched |
| `#27` | `[Implementation] Search, Geospatial and Transportation Accessibility` | Core search, geospatial, GTFS/SDOT acquisition & accessibility (**merged into `main` via PR #31**, `4a986c9`) | `dehuixu2002` | Close / mark completed from PR #31 |
| `#28` | `[Implementation] Place Data Acquisition and Processing` | Unchanged: `data_loader.py` & `data_processing.py` on `feature/data-processing` | `Yan15T` | Unchanged (add optional BBBike OSM PBF reuse note) |
| `#29` | `[Implementation] Food Inspection Integration and Entity Matching` | Unchanged: `inspection_processing.py`, `matching.py`, `inspections.py` on `feature/inspections` | `EvanFan1213` | Unchanged |
| `#30` | `[Implementation] Application Interface and Visualization` | React Leaflet map, place details, inspection history, accessibility panels, and 3-group parking visualization on `feature/ui` (consumes `feature/web-foundation` contracts & mock API) | `xinyz62` | Unblocked by `#35`; implement owned UI components on `feature/ui` |
| *(New)* Issue E | Not yet created | `[Implementation] Offline OSM Extraction & Off-Street Parking Integration` (`feature/offstreet-parking`) | `dehuixu2002` | Create for Parking V2 pipeline |
| `#35` | Open (`[Implementation] Shared React Web Foundation, TypeScript Contracts, and Mock API`) | Implemented on `feature/web-foundation` (`frontend/`, TypeScript contracts, mock/HTTP API client, hooks, typed placeholders, Frontend CI) | `dehuixu2002` | PR in review (do not merge until approved) |
| *(New)* Issue G | Not yet created | `[Implementation] FastAPI REST API Backend` (`feature/api`) | `dehuixu2002` | Create after Amendment 1 approval |
| *(New)* Issue H | Not yet created | `[Implementation] React Search Core, State & Full-Stack Integration` (`feature/frontend-core`) | `dehuixu2002` | Create after Amendment 1 approval |

---

## Issue A (`#28`) — Place Data Engineering (Unchanged)

- **Branch:** `feature/data-processing` (existing branch at `a7543a3`)
- **Owner:** Wentao Yan (`Yan15T`)
- **Related Use Cases & Issues:** UC4 (`#12`), plus foundational place snapshots for UC1–UC6 (`#7`, `#9`, `#15`, `#16`, `#17`, `#18`)

### Objective
Implement general-purpose file-loading utilities (`data_loader.py`) and reproducible place acquisition, Asian destination classification, cleaning, normalization, deduplication, and quality validation (`data_processing.py`). Coordinate optional reuse of `data/raw/osm/Seattle.osm.pbf` where helpful.

### Acceptance Criteria & Testing
- `read_csv_records`, shared JSON helpers, and `load_places` preserve leading-zero dtypes from `models.py`, return `SourceMetadata`, and raise `DataLoadError` on retrieval/schema errors.
- `normalize_text`, `normalize_address`, and `clean_places` preserve `pd.NA` for missing prices/coordinates and flag invalid/duplicate rows into `flagged_review_df`.
- Unit tests (`tests/test_data_loader.py`, `tests/test_data_processing.py`) pass with docstrings and clean `ruff check .`.

---

## Issue B (`#29`) — Food Inspection and Entity Matching (Unchanged)

- **Branch:** `feature/inspections` (existing branch at `a7543a3`)
- **Owner:** Evan Fan (`EvanFan1213`)
- **Related Use Cases & Issues:** UC3 (`#8`, `#14`, `#21`, `#22`), UC1 (`#9`, `#15`), UC4 (`#12`)

### Objective
Implement King County inspection snapshot loading and normalization (`inspection_processing.py`), safe establishment-to-place entity matching (`matching.py`), multi-violation grouping, and inspection history retrieval (`inspections.py`).

### Acceptance Criteria & Testing
- Reuses shared CSV/text helpers where available while keeping inspection-specific rules encapsulated.
- `match_inspections` outputs `confirmed`, `uncertain` (never auto-merged), or `unmatched`.
- `get_inspection_history` and `get_latest_inspection` return `InspectionHistoryResult` / `InspectionSummary`, group violations by `inspection_serial_num`, sort descending by date, and never present missing/unmatched records as satisfactory safety.
- Unit tests (`tests/test_inspection_processing.py`, `tests/test_matching.py`, `tests/test_inspections.py`) pass offline against `tests/fixtures/` and `expected_outputs.json`.

---

## Issue C (`#27`) — Search, Transportation Data, and Geospatial Accessibility (Completed & Merged)

- **Branch:** `feature/search-accessibility` (merged into `main` via [PR #31](https://github.com/dehuixu2002/SeattleAsianLife/pull/31) at `4a986c9`)
- **Owner:** David Xu (`dehuixu2002`)
- **Related Use Cases & Issues:** UC1 (`#9`, `#15`), UC2 (`#7`, `#16`), UC5 (`#10`, `#11`, `#13`, `#17`, `#18`), UC6 (User Stories #12, #13)

### Objective & Completed Scope
Implemented transportation snapshot acquisition & normalization (`transportation_data.py`), canonical meter-based geospatial calculations (`geospatial.py`), transit/bike/car accessibility queries (`accessibility.py`), and destination search/filtering (`search.py`):
- `load_transportation_snapshot`, `resolve_manifest_snapshot`, `load_transportation_facilities`, and `clean_transportation_facilities` normalize GTFS/Seattle GIS/OSM snapshots into `FACILITIES_COLUMNS`/`FACILITIES_DTYPES`.
- `calculate_distance` (meters) and `find_nearby_facilities` return JSON-safe `NearbyFacilitiesResult` handling identical coords (`0.0` m), known distances, exact boundary (`<= radius_m`), invalid/missing coords, and ascending distance sorting.
- `get_nearby_transit_stops` (P0), `get_nearby_bicycle_parking` (P1), `get_nearby_car_parking` (P1), and `get_destination_accessibility` return JSON-safe `NearbyFacilitiesResult` / `AccessibilitySummary` (`None` for invalid coords/radius, explicit `available`/`empty`/`invalid_coordinates`/`unavailable`/`error` statuses, and per-category `source_availability`).
- `search_places` returns `SearchResult`, excludes unknown prices from `max_price` filtering, and uses `max_distance_m` in meters.
- Regression and integration test suites (`tests/test_transportation_data.py`, `tests/test_geospatial.py`, `tests/test_accessibility.py`, `tests/test_search.py`, `tests/test_search_accessibility_integration.py`) verified and merged into `main`.

---

## Issue D (`#30` Update) — React Visualization and User Experience

- **Branch:** `feature/ui` (existing branch at `a7543a3` — retained)
- **Owner:** Johnson Zhang (`xinyz62`)
- **Related Use Cases & Issues:** UC1–UC3, UC5–UC6 (`#7`, `#8`, `#9`, `#14`, `#15`, `#16`, `#21`, `#22`)

### Objective (Updated for Architecture V2)
Replace the tentative Streamlit plan with substantive React component ownership in `frontend/src/components/{map,details,inspections,accessibility,parking}/`: interactive React Leaflet map, distinguishable place & transit/bike/parking layers, place detail views, food inspection history & violation displays, accessibility panels with `source_availability` notices (noting category-level aggregation across garages vs. street parking), and three-group parking visualization (`public/permissive`, `restricted/customer`, `unverified` hidden by default).

### Acceptance Criteria & Testing
- Starts immediately on top of `feature/web-foundation` typed TypeScript contracts and mock responses without waiting for FastAPI completion.
- Converts internal meters (`distance_m`, `radius_m`) to `km`/`mi` for display only while preserving `DISTANCE_CAVEAT`, `INSPECTION_DISCLAIMER`, static-capacity notices, unknown-pricing disclaimers, and explicit `error` vs. `empty` notices.
- Vitest + React Testing Library component tests pass for owned components alongside responsive/a11y checks.

---

## New Issues Proposed After Amendment 1 Approval

### Issue E — Offline OSM Extraction & Off-Street Parking Integration (`feature/offstreet-parking`, `dehuixu2002`)
- **Scope:** Reproducible BBBike Seattle PBF extraction + Seattle boundary filtering + SHA-256 manifest; Parking Contract V2 extension (`offstreet_parking_unknown`, `access_status`, `verification_status`, `pricing_status`, field provenance); strict conservative SDOT–OSM resolution (re-auditing all 57 PoC high-confidence and 22 brand+polygon cases, flagging 1:N/N:1 and stall conflicts, keeping private/prohibited excluded from public parking); offline tests without Overpass.

### Issue F (`#35`) — Shared React Web Foundation, TypeScript Contracts & Mock API (`feature/web-foundation`, `dehuixu2002`)
- **Scope:** Implemented `frontend/` (React 19, TypeScript, Vite, React Leaflet, Vitest, React Testing Library), strict `frontend/src/types/` matching `models.py` + Architecture V2 extensions, switchable `MockPlacesApiClient` / `HttpPlacesApiClient` (`frontend/src/api/`), hooks (`frontend/src/hooks/`), minimal runnable shell (`components/{common,search,results}/`), typed placeholders for `xinyz62` (`components/{map,details,inspections,accessibility,parking}/`), and `.github/workflows/frontend.yaml` (`Node 22`).
- **Pending cross-PR note:** Open [PR #34](https://github.com/dehuixu2002/SeattleAsianLife/pull/34) (`fix/cuisine-search`) updates Python `search_places` to match individual semicolon-separated `cuisine` tokens (`"chinese;noodles"`). Frontend mock mode already mirrors token matching; live backend search with multi-valued cuisine tags depends on PR #34 merging into `main`.

### CI Audit Note — Python Conda Matrix vs Frontend Workflow
- In the Python 3.13 job for PR #32, `Setup Miniconda` recorded a **300491 ms timeout** while downloading the Conda-forge `pytest-cov` repodata shard. The job was subsequently cancelled. Attempt 2 passed. The repository runs both `push` and `pull_request` workflows, which may increase runner usage. The log identifies the dependency download timeout as the direct cause of the delay. [Attempt 1, job 144601223241](https://github.com/dehuixu2002/SeattleAsianLife/actions/runs/47203491543/job/144601223241) · [Attempt 2](https://github.com/dehuixu2002/SeattleAsianLife/actions/runs/47203491543/attempts/2)
- As verified on 2026-12-03, `main` requires `Testing (ubuntu-latest, Python 3.10)`, `Testing (ubuntu-latest, Python 3.12)`, and `Testing (ubuntu-latest, Python 3.13)`. Frontend CI runs for frontend changes and is currently optional in branch protection. For a follow-up, review an always-reported frontend gate before making it required, so docs-only PRs can still satisfy the protection rule. Keep the existing Python job names.

### Issue G — FastAPI REST API Backend (`feature/api`, `dehuixu2002`)
- **Scope:** Implement `src/SeattleAsianLife/api/` (`GET /api/v1/places`, `/places/{place_id}`, `/places/{place_id}/inspections`, `/places/{place_id}/accessibility`, `/health`, `/data-status`), Pydantic schemas, startup snapshot caching, strict JSON (`allow_nan=False`), OpenAPI schema, and Pytest + HTTPX tests (`422`/`404`/`503`/partial `source_availability`).

### Issue H — React Search Core, State & End-to-End Integration (`feature/frontend-core`, `dehuixu2002`)
- **Scope:** Implement `frontend/src/hooks/`, `frontend/src/components/search/`, `frontend/src/components/results/`, root search-to-map selection coordination, swap mocks for local FastAPI backend, and verify full end-to-end UC1–UC6 flows.
