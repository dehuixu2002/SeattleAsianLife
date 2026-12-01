# SeattleAsianLife — Team Constitution (Proposed Draft)

**Course:** CSE 583 — Software Development for Data Scientists (Autumn 2026)  
**Repository:** <https://github.com/dehuixu2002/SeattleAsianLife>  
**Status:** **PROPOSED DRAFT (ON HOLD) — Ownership and working agreements are on hold pending review and explicit approval by all four team members.**

> No team member is bound by these arrangements until reviewed, adjusted if needed, and approved by the team.

---

## 1. Team Members & Proposed Ownership (Unconfirmed)

| Name | GitHub Username | Proposed Role & Workstream (Unconfirmed) |
| --- | --- | --- |
| David Xu | `dehuixu2002` | Technical Lead & Core Developer: architecture, shared contracts, CI/package setup, Place Search & Filtering (`search.py`), Geospatial & Transportation Accessibility (`geospatial.py`, `accessibility.py`), integration |
| Wentao Yan | `Yan15T` | Data Engineering: place & transportation data acquisition (in coordination with David), cleaning, standardization, deduplication, provenance (`data_loader.py`, `data_processing.py`) |
| Evan Fan | `EvanFan1213` | Food Inspection Integration: food inspection acquisition/processing, entity matching, inspection history & availability statuses (`inspections.py`) |
| Johnson Zhang | `xinyz62` | User Interface & Visualization: search UI, destination details, inspection display, transportation accessibility display, map visualization & facility markers (`app.py`) |

---

## 2. Communication Expectations (Proposed)

- **Primary asynchronous channel:** Team group chat / Slack / Discord (to be confirmed by the team) for daily blockers, PR review pings, and coordination.
- **GitHub Issues & PRs:** All technical decisions, schema changes, and task status updates are documented on the relevant GitHub Issue or Pull Request so progress remains traceable.
- **Response time:** Team members aim to respond to direct PR review requests or blocking questions within 24 hours (or notify the team in advance during busy exam/assignment weeks).

---

## 3. Meeting and Stand-Up Arrangements (Proposed)

- **Weekly sync:** One scheduled 30-minute team sync per week (in person or video) to review milestone progress, unblock dependencies, and align on integration interfaces.
- **Lightweight async check-in:** Brief status update mid-week covering: (1) completed work, (2) next task, and (3) any blockers.

---

## 4. Individual Responsibilities & Task Assignment (Proposed)

- Each member owns their proposed primary workstream while sharing responsibility for shared data contracts, code quality, unit/integration tests, docstrings, and final presentation preparation.
- Transportation data acquisition (`data_loader.py`/`data_processing.py`), spatial calculations (`geospatial.py`/`accessibility.py`), and map rendering (`app.py`) remain clearly separated responsibilities across owners.
- Task assignments in `.kiro/specs/seattle-asian-life/tasks.md` and GitHub Issues are **provisional** until confirmed by the team.
- Any team member proposing a change to shared interfaces (`src/SeattleAsianLife/models.py` or `tests/fixtures/`) must notify the other three owners before merging.

---

## 5. Git Workflow (Proposed)

- **`main` branch protection:** Never commit directly to `main` once parallel feature development begins; never force-push or rewrite history on shared branches.
- **Feature branches:** Develop in dedicated branches off `main` (e.g., `feature/data-processing`, `feature/inspections`, `feature/search-accessibility`, `feature/ui`, `chore/...`, `docs/...`).
- **Small, focused commits:** Write clear, descriptive commit messages attributed to the actual author so individual contributions remain traceable in `git log`.

---

## 6. Pull Request and Code Review Expectations (Proposed)

- Every PR should reference its corresponding GitHub Issue(s) and include a concise summary of changes and local validation run.
- Automated CI checks (`.github/workflows/testsuite.yaml`: `pytest`, coverage reporting, and `ruff check .`) must pass before merging.
- Each PR should receive at least **one teammate review** before merging into `main`. Reviewers check correctness, docstrings, edge-case tests, and adherence to shared contracts.

---

## 7. Conflict Resolution & Handling Blocked Tasks (Proposed)

- **Technical disagreements:** Discuss options on the relevant GitHub Issue or weekly sync using objective criteria (course requirements, scope feasibility, testability). If needed, vote as a team of four; if tied, prioritize the simplest approach that satisfies the MVP.
- **Blocked tasks:** If blocked for more than 24 hours (e.g., upstream dataset outage or unclear schema), flag the blocker in the team channel immediately and proceed using the shared synthetic fixtures (`tests/fixtures/`) until resolved.
- **Scope management:** If a feature cannot be completed reliably before course deadlines, move it transparently to Future Work rather than shipping fabricated data or fragile hacks.

---

## 8. Contribution Tracking

- Individual contributions are tracked transparently through Git commits, Pull Requests, code reviews, and documented issue ownership.
- Team members are personally responsible for reviewing, understanding, and testing any code they commit.

---

## Approval Record (Pending)

- [ ] David Xu (`dehuixu2002`)
- [ ] Evan Fan (`EvanFan1213`)
- [ ] Johnson Zhang (`xinyz62`)
- [ ] Wentao Yan (`Yan15T`)
