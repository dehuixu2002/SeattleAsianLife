# SeattleAsianLife

A searchable guide to Asian restaurants, cafés, grocery stores, and cultural destinations in Seattle, integrating place information with Public Health – Seattle & King County food establishment inspection records and regional transit, bicycle, and parking accessibility data.

> **Project Status:**
> - **Implemented on `main`:** Core repository layout, CI workflow, shared data schemas (`src/SeattleAsianLife/models.py`), synthetic fixtures, place search (`search.py`), meter-based Haversine geospatial math (`geospatial.py`), GTFS/SDOT transportation acquisition & normalization (`transportation_data.py`), and destination accessibility summaries (`accessibility.py`, merged via [PR #31](https://github.com/dehuixu2002/SeattleAsianLife/pull/31)).
> - **Architecture V2 (`main`, merged via [PR #32](https://github.com/dehuixu2002/SeattleAsianLife/pull/32)):** Unified local **React + TypeScript + Vite + React Leaflet** web frontend backed by a planned **FastAPI + Uvicorn** REST API wrapping `SeattleAsianLife`, alongside **offline BBBike OSM + SDOT off-street parking enrichment**.
> - **Web Foundation (`feature/web-foundation`, [Issue #35](https://github.com/dehuixu2002/SeattleAsianLife/issues/35)):** Runnable React + TypeScript + Vite scaffold (`frontend/`) with shared API/component TypeScript contracts, deterministic mock client (`VITE_USE_MOCK_API=true`), Vitest + RTL tests, typed placeholders for Johnson's `feature/ui` panels, and `.github/workflows/frontend.yaml`. Live FastAPI endpoints (`feature/api`) and multi-valued live cuisine search ([PR #34](https://github.com/dehuixu2002/SeattleAsianLife/pull/34)) remain separate workstreams.

## Contributors

- [dehuixu2002](https://github.com/dehuixu2002) — David Xu
- [EvanFan1213](https://github.com/EvanFan1213) — Evan Fan
- [xinyz62](https://github.com/xinyz62) — Johnson Zhang
- [Yan15T](https://github.com/Yan15T) — Wentao Yan

## Documentation & Specifications

- [User Stories](./user_stories.md)
- [Use Cases](./use_cases.md)
- [Functional Specification](./docs/functional_specification.md)
- [Component Specification](./docs/component_specification.md)
- [Team Constitution & Amendment 1 (Pending Approval)](./docs/team_constitution.md)
- [Data Sources & Contracts](./docs/data_sources_and_contracts.md)
- [Place Processing & Shared Helper Handoff](./docs/place_data_processing.md)
- [Place Acquisition & Local Data Policy](./data/raw/README.md)
- [Transportation Snapshots & Parking Integration](./docs/transportation_snapshots.md)
- [Technology Review Summary](./docs/technology_review.md)
- [Implementation Issues & Branch Plan](./docs/implementation_issues.md)
- Kiro Specs:
  - [requirements.md](./.kiro/specs/seattle-asian-life/requirements.md)
  - [design.md](./.kiro/specs/seattle-asian-life/design.md)
  - [tasks.md](./.kiro/specs/seattle-asian-life/tasks.md)

## Installation & Development Setup (Current Python Package)

### Option A: Conda (`conda-forge`)

```bash
conda env create -f environment.yaml
conda activate seattle-asian-life
python -m pip install --no-build-isolation -e ".[dev,osm]"
```

### Option B: Existing Python (`>=3.10`) Virtual Environment

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -e ".[dev,osm]"
```

### Web Frontend Development (`frontend/`, Node.js 22.12+)

The React + TypeScript + Vite web foundation defaults to deterministic offline mock data (`VITE_USE_MOCK_API=true` in `frontend/.env.example`) so UI development runs without a live FastAPI server.

```bash
cd frontend
nvm use               # selects the same Node 22 version as Frontend CI
npm ci
cp .env.example .env.local  # optional
npm run dev
```

Frontend verification commands (also enforced by `.github/workflows/frontend.yaml`):

```bash
cd frontend
npm run typecheck
npm run lint
npm test
npm run build
```

For HTTP development, set `VITE_USE_MOCK_API=false` and leave `VITE_API_BASE_URL` empty to use the Vite proxy. The handoff guide documents supported backend origins, the shared component props, and offline development. [Frontend Handoff Guide](./docs/frontend_handoff.md)

See the project record for how AI was used in the web foundation review and remediation. [AI assistance disclosure](./docs/ai_assistance.md)

## Running Tests and Linting

```bash
python -m pytest
python -m pytest --cov=SeattleAsianLife --cov-report=term-missing
ruff check .
```

## Search and transportation example (Implemented on `main`)

Run the offline example from the repository root after installing the package:

```bash
python examples/search_accessibility.py --keyword Chinese --category restaurant \
  --max-price 20 --origin 47.6578 -122.3131 --search-radius 500 --facility-radius 500
```

The example reads synthetic place and facility fixtures, filters normalized places,
and reports nearby transit and parking for the first result. Distances are straight-line
meters. Unknown prices stay unknown and are excluded by a maximum-price filter. Real
place sources may have sparse price coverage.

Applications can call `search.search_places` and `accessibility.get_destination_accessibility`
directly with the shared DataFrame schemas and receive `SearchResult` and `AccessibilitySummary`.
The accessibility summary groups results by transit, bicycle parking and car parking, and
includes per-category `source_availability` (`available`, `empty`, `not_loaded`, `error`) so UI
callers can distinguish partial snapshot loads from zero nearby facilities or failed sources
(category-level granularity; sub-sources within a category such as garages vs. street parking
share the `car_parking` status). Invalid `destination` or `radius_m` error fields normalize to
JSON `null`. Transit, cycling and driving modes select the matching group. Walking or no mode
shows all nearby groups. Pass `None` for an unavailable transportation snapshot. An empty result
describes the provided snapshot and search radius. Parking capacity and rates are static snapshot
data.

See [Transportation snapshots](docs/transportation_snapshots.md) for acquisition commands,
field mappings and verified coverage.

## Planned Local Architecture V2 Overview (Proposed — Pending Approval)

- **Python Core (`src/SeattleAsianLife/`):** Independently importable and testable Pandas-based place cleaning, King County food inspection matching/history, search, geospatial distance (canonical **meters**), and transportation accessibility modules.
- **REST API (`src/SeattleAsianLife/api/`, planned):** FastAPI + Uvicorn wrapping the core Python package under `/api/v1/` with Pydantic validation, OpenAPI docs, and strict JSON output (`null` for missing values).
- **Web Frontend (`frontend/`, planned):** Single React + TypeScript + Vite + React Leaflet interface organized by clear component ownership (`api`, `types`, `hooks`, `search`, `results` owned by David; `map`, `details`, `inspections`, `accessibility`, `parking` owned by Johnson).

## Data Sources & Attribution

See [Data sources and releases](DATA_SOURCES.md) for source terms and how to reproduce a live snapshot.

Software code in this repository is licensed under the MIT License; upstream datasets retain their own licenses and must not be committed under `data/raw/`.

- **OpenStreetMap** (<https://www.openstreetmap.org/> & BBBike Seattle PBF extract) — Open Database License (**ODbL 1.0**), `© OpenStreetMap contributors`.
- **Public Health – Seattle & King County, Food Establishment Inspection Data** (`r878-4sxa`, <https://data.kingcounty.gov/Health-Wellness/Food-Establishment-Inspection-Data/r878-4sxa>) — Public Domain, attributed to `Public Health - Seattle & King County`.
- **King County Metro GTFS** — Static bus stops and routes; `"Transit scheduling, geographic, and real-time data provided by permission of King County."`
- **Sound Transit GTFS & Link Light Rail Stations** — Follow Sound Transit Open Transit Data Terms of Use.
- **City of Seattle GIS / SDOT Open Data** (<https://data-seattlecitygis.opendata.arcgis.com/>) — Bicycle racks, garages, parking lots, and street parking layers.

## License

This project's source code is licensed under the MIT License — see [LICENSE](./LICENSE). Third-party datasets follow their respective terms above.

## UW discovery prototype

Use Python 3.10 or newer. From the repository root, install the package and export the browser demo.

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e .
python -m SeattleAsianLife.guide_export uw-discovery.html
```

The packaged demo uses copies of the team's cleaned place, inspection, and match CSVs
from `tests/fixtures`. Records are synthetic. Confirmed establishment matches link
inspection histories to places. Unknown prices and coordinates remain unavailable.
Open `uw-discovery.html` to browse the snapshot or run `SAL` for live filtering.

### Open the local website

After installation, run `SAL`. To run directly from the repository in Ubuntu without installing, use `PYTHONPATH=src python3 -m SeattleAsianLife.web_server`. The command opens your browser and prints the local address. Press Ctrl+C in the terminal to stop the server.

To open the guide with a published place snapshot, use:

```bash
./SAL --places-manifest data/processed/places/places.manifest.json
```

The guide verifies the snapshot before opening and uses the shared search filters.
Inspection and nearby facility data are unavailable in snapshot mode.
When run from the project directory, `SAL` checks for a local UW or Seattle snapshot before using the bundled demo. Use `SAL --demo` to open the demo explicitly.

This standalone Python and Leaflet guide is a prototype. TASK-D1 tracks the React UI and API integration.

To run the browser regressions locally:

```bash
python -m pip install -e '.[dev,browser]'
python -m playwright install chromium
python -m pytest tests/browser
```

The browser tests use synthetic fixture data. They download the same version of
Leaflet used by the guide and block map tile requests during the tests.
