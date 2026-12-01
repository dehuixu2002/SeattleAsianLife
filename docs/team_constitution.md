# SeattleAsianLife — Team Constitution & Development Responsibility Agreement

**Course:** CSE 583 — Software Development for Data Scientists (Autumn 2026)  
**Repository:** <https://github.com/dehuixu2002/SeattleAsianLife>  
**Status:** **APPROVED BY ALL FOUR TEAM MEMBERS** — All four members independently confirmed acceptance on December 1, 2026, in [PR #26](https://github.com/dehuixu2002/SeattleAsianLife/pull/26). The PR remains open pending merge.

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
