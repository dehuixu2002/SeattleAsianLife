# SeattleAsianLife

A searchable Python guide to Asian restaurants, cafés, grocery stores, and cultural destinations in Seattle, integrating place information with Public Health – Seattle & King County food establishment inspection records.

> **Project Status:** Pre-development setup and specification phase (CSE 583 Autumn 2026). Feature modules are currently being planned and built across parallel team workstreams.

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
- [Team Constitution (Proposed Draft)](./docs/team_constitution.md)
- [Data Sources & Contracts](./docs/data_sources_and_contracts.md)
- [Place Processing & Shared Helper Handoff](./docs/place_data_processing.md)
- [Real Seattle Place Snapshot & Reproduction](./data/raw/README.md)
- [Technology Review Summary](./docs/technology_review.md)
- [Implementation Issue Drafts](./docs/implementation_issues.md)
- Kiro Specs:
  - [requirements.md](./.kiro/specs/seattle-asian-life/requirements.md)
  - [design.md](./.kiro/specs/seattle-asian-life/design.md)
  - [tasks.md](./.kiro/specs/seattle-asian-life/tasks.md)

## Installation & Development Setup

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

## Running Tests and Linting

```bash
python -m pytest
python -m pytest --cov=SeattleAsianLife --cov-report=term-missing
ruff check .
```

## Search and transportation example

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

## Data Sources & Attribution

- **OpenStreetMap** (<https://www.openstreetmap.org/>) — Open Database License (ODbL 1.0), `© OpenStreetMap contributors`.
- **Public Health – Seattle & King County, Food Establishment Inspection Data** (`r878-4sxa`, <https://data.kingcounty.gov/Health-Wellness/Food-Establishment-Inspection-Data/r878-4sxa>) — Public Domain, attributed to `Public Health - Seattle & King County`.
- **King County Metro GTFS & Sound Transit GTFS** — Bus stops, Link light rail stations, and route metadata.
- **City of Seattle GIS Open Data** (<https://data-seattlecitygis.opendata.arcgis.com/>) — Public garages, parking lots, and station point layers.

## License

This project is licensed under the MIT License — see [LICENSE](./LICENSE).
