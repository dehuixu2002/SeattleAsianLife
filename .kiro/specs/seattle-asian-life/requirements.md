# SeattleAsianLife — Requirements Specification (Kiro Spec)

**Status:** Architecture V2 update proposed for team review
**Primary Course Document:** [Functional Specification](../../../docs/functional_specification.md)
**Source Inputs:** [user_stories.md](../../../user_stories.md), [use_cases.md](../../../use_cases.md), [GitHub Issues #7–#22](https://github.com/dehuixu2002/SeattleAsianLife/issues)

> This document extends [docs/functional_specification.md](../../../docs/functional_specification.md) into structured, testable requirements with EARS-style acceptance criteria and traceability. Existing requirement identifiers (`REQ-F-01`..`REQ-F-13`, `REQ-FW-01`..`03`, `REQ-D-01`..`02`, `REQ-E-01`, `REQ-NF-01`) are preserved; new Architecture V2 and Parking V2 requirements append new IDs below.

---

## 1. Project Background

SeattleAsianLife is a Python-based searchable guide to Asian restaurants, cafés, grocery stores, and cultural destinations in Seattle. It integrates open place information, official Public Health – Seattle & King County food establishment inspection records, and regional transportation accessibility data so users can evaluate destinations across **place details**, **budget**, **food safety**, **geographic proximity**, and **transportation convenience** (walking, cycling, public transit, and driving).

## 2. Target Users

- **Primary Users:** UW students walking from campus, student/resident bicycle commuters, King County Metro and Link light rail riders, drivers seeking public lots/garages/street parking, and newcomers/visitors unfamiliar with Seattle's neighborhoods and transit network.
- **Secondary Users:** Project maintainers and data curators importing, validating, matching, and updating place, inspection, and transportation datasets.

---

## 3. Prioritized Requirements (MVP Scope)

Priorities follow the proposed **P0 / P1 / P2 / Future Work** breakdown (subject to team confirmation):

### 3.1 Functional Requirements

#### P0 — Core Features

- **REQ-F-01 — Load Place, Inspection, and Transportation Data**
  - *Related Issues:* #12, #9, #8
  - *Acceptance Criteria (EARS):*
    - `WHEN` a valid local fixture or supported dataset endpoint is supplied, `THE SYSTEM SHALL` return raw tabular records with source provenance metadata.
    - `WHEN` a required column is missing or retrieval fails, `THE SYSTEM SHALL` raise `DataLoadError` explicitly rather than returning partial schemas or silent empty data.

- **REQ-F-02 — Clean, Normalize, and Deduplicate Datasets**
  - *Related Issues:* #12, #7, #9
  - *Acceptance Criteria (EARS):*
    - `WHEN` raw place, inspection, or transportation records contain inconsistent casing, whitespace, invalid coordinates, or duplicate entries, `THE SYSTEM SHALL` normalize valid fields, flag invalid/duplicate rows for review, and preserve missing optional attributes as `NA`/`None`.

- **REQ-F-03 — Clean Inspection Records and Group Multi-Violation Inspections**
  - *Related Issues:* #8, #14, #21, #22
  - *Acceptance Criteria (EARS):*
    - `WHEN` a single inspection (`inspection_serial_num`) spans multiple raw violation rows, `THE SYSTEM SHALL` group all violations under that inspection event and sort history descending by `inspection_date`.

- **REQ-F-04 — Safe Place-to-Establishment Matching**
  - *Related Issues:* #8, #9, #12, #14
  - *Acceptance Criteria (EARS):*
    - `WHEN` a place and establishment match deterministically, `THE SYSTEM SHALL` record `match_status = "confirmed"`.
    - `WHEN` a candidate match is ambiguous, `THE SYSTEM SHALL` record `match_status = "uncertain"` and `SHALL NOT` auto-merge or display it as confirmed.

- **REQ-F-05 — Keyword, Category, Cuisine, and Budget Search**
  - *Related Issues:* #7, #9, #10, #11, #13, #15, #16, #17, #18
  - *Acceptance Criteria (EARS):*
    - `WHEN` a user supplies a keyword, category, cuisine, or `max_price`, `THE SYSTEM SHALL` filter case-insensitively (matching complete semicolon-delimited cuisine tokens when stored place `cuisine` holds multiple values) and exclude places with unknown prices from confirmed budget matches.
    - `WHEN` price information is absent in real-world datasets, `THE SYSTEM SHALL NOT` invent prices and `THE SYSTEM SHALL` communicate limited real-world price coverage as a known data limitation.
    - `WHEN` no places match, `THE SYSTEM SHALL` return an empty `SearchResult` (`status="empty"`) cleanly without errors.

- **REQ-F-06 — Display Place Details and Official Inspection History**
  - *Related Issues:* #8, #9, #14, #15, #21, #22
  - *Acceptance Criteria (EARS):*
    - `WHEN` a user selects a place with confirmed inspections, `THE SYSTEM SHALL` display dated, source-attributed findings with a historical-date disclaimer.
    - `WHEN` inspection history is unavailable or unmatched, `THE SYSTEM SHALL` explicitly report unavailability and `SHALL NOT` interpret missing records as satisfactory safety.

- **REQ-F-07 — Geographic Distance Calculation & Proximity Filtering**
  - *Related Issues:* #9, #10, #11, #15, #17 (User Story #12)
  - *Acceptance Criteria (EARS):*
    - `WHEN` valid origin and destination coordinates are provided, `THE SYSTEM SHALL` compute straight-line geographic distance accurately (`0.0` for identical coordinates) and support proximity filtering/sorting (including predefined UW campus origins).
    - `WHEN` coordinates are missing or invalid, `THE SYSTEM SHALL` handle them gracefully without crashing and exclude unlocated rows from distance-confirmed results.
    - `WHILE` displaying geographic distances, `THE SYSTEM SHALL` label them as straight-line geographic distance rather than actual walking distance or travel time.

- **REQ-F-08 — Nearby Public Transit Accessibility (Bus Stops & Light Rail)**
  - *Related Issues:* #7, #9, #15 (User Story #12)
  - *Acceptance Criteria (EARS):*
    - `WHEN` a user inspects accessibility for a destination with valid coordinates, `THE SYSTEM SHALL` return nearby `bus_stop` and `light_rail_station` facilities within `radius_m` (including exact boundary matches `distance <= radius_m`), sorted by ascending distance, with route IDs and source attribution when available.

#### P1 — Extended Features

- **REQ-F-09 — Bicycle Parking Facility Discovery**
  - *Related Issues:* User Story #12
  - *Acceptance Criteria (EARS):*
    - `WHEN` bicycle parking data is queried around a destination, `THE SYSTEM SHALL` return nearby `bicycle_rack` facilities sorted by distance and display static `capacity` when available without claiming real-time rack occupancy.

- **REQ-F-10 — Automobile Parking Discovery (Lots, Garages & Street Parking)**
  - *Related Issues:* #16, #18 (User Story #13)
  - *Acceptance Criteria (EARS):*
    - `WHEN` automobile parking is queried around a destination, `THE SYSTEM SHALL` return nearby `car_parking_lot`, `parking_garage`, and `street_parking` facilities sorted by distance with `parking_rate`, `operating_hours`, `restrictions`, and static `capacity` where available.
    - `WHILE` displaying parking facilities, `THE SYSTEM SHALL` preserve missing rates/capacities as unavailable and `SHALL NOT` present static capacity as real-time vacant spaces.

- **REQ-F-11 — Map Visualization, Distinguishable Markers & Combined Filtering**
  - *Related Issues:* #7, #9, #16
  - *Acceptance Criteria (EARS):*
    - `WHEN` rendering map views where feasible, `THE SYSTEM SHALL` distinguish destinations (restaurants, cafés, groceries, cultural venues) from transit stops, bicycle parking, and car parking markers, and provide external directions links when coordinates or addresses exist.

- **REQ-F-12 — Curator Validation Summary**
  - *Related Issues:* #12
  - *Acceptance Criteria (EARS):*
    - `WHEN` cleaning completes, `THE SYSTEM SHALL` output a review table listing invalid records, duplicates, missing coordinates, and `uncertain` matches.

#### P0 / P1 — Architecture V2 & Multi-Source Parking Extensions (Proposed — Pending Approval)

- **REQ-F-14 — Unified React + FastAPI Web Interface & Interactive Map Layers**
  - *Related Issues:* #7, #8, #9, #14, #15, #16, #30
  - *Acceptance Criteria (EARS):*
    - `WHEN` running locally, `THE SYSTEM SHALL` serve a single React + TypeScript + React Leaflet web interface backed by a FastAPI REST API wrapping `SeattleAsianLife` without duplicating search, geospatial, inspection, or accessibility algorithms in TypeScript.
    - `WHEN` displaying search results and destination context, `THE SYSTEM SHALL` synchronize list and map selections and render distinguishable layers for destinations, transit stops, bicycle parking, and automobile parking groups.

- **REQ-F-15 — Off-Street Parking Access Separation & Three-Group Visualization**
  - *Related Issues:* #16, #18, #30 (User Story #13)
  - *Acceptance Criteria (EARS):*
    - `THE SYSTEM SHALL` separate physical facility type (`car_parking_lot`, `parking_garage`, `street_parking`, `offstreet_parking_unknown`), access permission (`public`, `permissive`, `customers`, `permit`, `private`, `prohibited`, `unknown`), and verification status (`source_verified`, `cross_source_matched`, `manually_verified`, `unverified`, `conflict_flagged`).
    - `THE SYSTEM SHALL NOT` recommend `private` or `prohibited` facilities as public parking, `SHALL` label `customers`-only lots separately, and `SHALL` hide `unverified` parking by default in frontend map/panel views.
    - `WHEN` `parking_rate` is absent, `THE SYSTEM SHALL` label pricing as `unknown` rather than free, and `SHALL` label `capacity` as static snapshot capacity rather than real-time availability.

#### P2 — Optional Features

- **REQ-F-13 — Network Routing, Travel Times & Detailed Schedules:** Pedestrian/bicycle street-network routing, estimated travel times, detailed GTFS schedule lookups, advanced parking filters, and multi-destination outing planning (#20).

#### Future Work

- **REQ-FW-01 — Real-Time Parking Vacancy & Real-Time Transit Arrivals** (unconfirmed real-time feeds).
- **REQ-FW-02 — Dynamic Multimodal Route Optimization**.
- **REQ-FW-03 — Community User Reviews and Ratings** (Issue #19).

---

### 3.2 Data, API, Error-Handling & Non-Functional Requirements

- **REQ-D-01 — Practical Local-Snapshot Multi-Source Integration:** Prioritize reproducible local snapshots of verified accessible sources (OpenStreetMap Nominatim/extracts, King County `r878-4sxa`, King County Metro GTFS, Sound Transit GTFS/GIS stations, Seattle City GIS `Bicycle_Racks_CDL`, `Public_Garages_and_Parking_Lots`, and `Parking_Features`), with optional OSM bicycle parking fallback (`osm_bike`), separating confirmed sources from candidate/unreliable sources.
- **REQ-D-02 — Provenance & No Fabricated Defaults:** Every place, inspection, and facility record preserves `source` and `source_id`; missing prices, rates, capacities, and coordinates remain `NA`/`None`.
- **REQ-D-03 — Offline BBBike OSM Extraction & Conservative Resolution (Proposed V2):** Support reproducible offline BBBike Seattle OSM PBF extraction (`data/raw/osm/Seattle.osm.pbf`) with SHA-256 and Seattle boundary metadata without requiring live Overpass in CI or startup; re-audit cross-source matches conservatively without matching on operator brand alone, quarantine `1:N`/`N:1` and attribute conflicts, and keep `osmium`/`shapely` optional.
- **REQ-D-04 — Licensing Isolation & ODbL Attribution (Proposed V2):** Keep raw SDOT and OSM snapshots separated with field provenance; display `© OpenStreetMap contributors` (ODbL 1.0), King County Metro permission text, and Seattle Open Data attribution; never commit raw third-party datasets or conflate MIT software licensing with third-party data licenses.
- **REQ-API-01 — REST API Contract & Strict JSON Compatibility (Proposed V2):** Expose versioned `/api/v1/` REST endpoints validated with Pydantic, returning strict JSON (`null` for missing values, zero `NaN`/`Infinity`), HTTP `422`/`404`/`503` error envelopes where appropriate, canonical meter distances, and `AccessibilitySummary["source_availability"]` alongside `/api/v1/data-status`.
- **REQ-E-01 — Error & Boundary Distinction:** Distinguish `DataLoadError` retrieval failures from empty searches; failed imports never overwrite validated datasets.
- **REQ-NF-01 — Package & CI Quality:** `src`-layout package (`SeattleAsianLife`), Python `>=3.10`, `pandas>=2.2`, docstrings, Ruff linting, and offline `pytest` suite covering all geospatial/accessibility edge cases.
- **REQ-NF-02 — Frontend Build & API Test Quality (Proposed V2):** Preserve Python 3.10/3.12/3.13 CI while adding lockfile-backed frontend dependency install, TypeScript check, lint, Vitest + React Testing Library component tests, Vite production build verification, and FastAPI Pytest + HTTPX tests without live external network dependencies.

---

## 4. Traceability Matrix

| Requirement ID | Priority | Course Spec Use Case | GitHub Issue(s) / User Stories |
| --- | --- | --- | --- |
| REQ-F-01, REQ-F-02, REQ-F-12 | P0 / P1 | UC4 | #12, #28 |
| REQ-F-03, REQ-F-04, REQ-F-06 | P0 | UC3 | #8, #14, #21, #22, #29 |
| REQ-F-05, REQ-F-07 | P0 | UC1, UC5 | #9, #10, #11, #13, #15, #17, #18, #27 |
| REQ-F-08, REQ-F-09, REQ-F-10, REQ-F-11 | P0 / P1 | UC2, UC5, UC6 | #7, #9, #15, #16, #27, #30; User Stories #12, #13 |
| REQ-F-14, REQ-F-15, REQ-D-03, REQ-D-04, REQ-API-01, REQ-NF-02 | P0 / P1 (V2) | UC1–UC6 | #27, #30 + Proposed Issues E–H |
| REQ-F-13, REQ-FW-01..03 | P2 / Future | Extended / Future | #19, #20 |
