# SeattleAsianLife

A searchable guide to Asian restaurants, cafés, grocery stores, and cultural destinations in Seattle, integrating place information with Public Health – Seattle & King County food establishment inspection records and regional transit, bicycle, and parking accessibility data.

> **Project Status:**
> - **Implemented on `main`:** Core repository layout, CI workflow, shared data schemas (`src/SeattleAsianLife/models.py`), synthetic fixtures, place search (`search.py`), meter-based Haversine geospatial math (`geospatial.py`), GTFS/SDOT transportation acquisition & normalization (`transportation_data.py`), and destination accessibility summaries (`accessibility.py`, merged via [PR #31](https://github.com/dehuixu2002/SeattleAsianLife/pull/31)).
> - **Proposed Architecture V2 (`docs/architecture-update`, pending team approval in [PR #32](https://github.com/dehuixu2002/SeattleAsianLife/pull/32)):** Transition from the tentative Streamlit UI concept to a unified local **React + TypeScript + Vite + React Leaflet** web frontend backed by a **FastAPI + Uvicorn** REST API wrapping `SeattleAsianLife`, alongside **offline BBBike OSM + SDOT off-street parking enrichment**. React and FastAPI components are **not yet implemented** until the architecture amendment is confirmed by all four team members.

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
python -m pip install --no-deps --no-build-isolation -e .
```

### Option B: Existing Python (`>=3.10`) Virtual Environment

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -e ".[dev]"
```

*(Local startup commands for the planned FastAPI backend (`uvicorn`) and React Vite frontend (`frontend/`) will be added once `feature/web-foundation` and `feature/api` are implemented after Architecture V2 approval.)*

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
python -m SeattleAsianLife.discovery uw-discovery.html
```

Open `uw-discovery.html` in your browser. Try Chinese cuisine and a $15 budget, then select the result to see the unmatched-inspection state. Clear the budget to compare two branches with the same name and different inspection histories.

The sample listings, prices, and inspections are fictional. The package joins the two included CSV files by normalized name and address during export. The page filters the resulting listings in the browser. The interactive map loads Leaflet and OpenStreetMap online.

### Open the local website

After installation, run `SAL`. To run directly from the repository in Ubuntu without installing, use `PYTHONPATH=src python3 -m SeattleAsianLife.app`. The command opens your browser and prints the local address. Press Ctrl+C in the terminal to stop the server.
