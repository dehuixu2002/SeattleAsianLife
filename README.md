# Seattle Asian Life

Where can two friends meet for a meal, and what public information can they check
before going? This Python package and local map help UW students, Seattle residents
and visitors compare restaurants, cafés, shops and cultural destinations. Developers
can query the same records without starting a browser.

## Install and run an offline example

From a clone with Python 3.10 or later, create an environment and install the package.

```sh
python -m venv .venv
source .venv/bin/activate
python -m pip install .
```

The wheel includes synthetic places, inspection rows, establishment links and
transportation fixtures. Run this Python example without downloading data or
setting an API key.

```python
from importlib.resources import files
import pandas as pd
from SeattleAsianLife.search import search_places
from SeattleAsianLife.inspections import get_inspection_history

demo = files("SeattleAsianLife").joinpath("demo")
places = pd.read_csv(demo.joinpath("places.csv"))
place = search_places(places, keyword="Noodle House")["places"][0]
history = get_inspection_history(
    place["place_id"],
    pd.read_csv(demo.joinpath("inspections.csv"), parse_dates=["inspection_date"]),
    pd.read_csv(demo.joinpath("matches.csv")),
)
print(place["name"], history["match_status"])
```

Expected output is `SYNTHETIC: U-District Noodle House confirmed`.
The link refers to the synthetic establishment's identity. A historical inspection
cannot establish current food safety.

## Run the interactive guide

Use Node 22 and npm from the project root. The integrated guide uses React,
Leaflet and a local FastAPI server. Map tiles require internet access. Search
and listing details work from the packaged data without a tile connection.

```sh
python -m pip install -e '.[api]'
npm --prefix frontend ci
npm --prefix frontend run build
SAL --demo
```

To use Seattle data, follow the [snapshot instructions](docs/api_development.md)
and start `SAL` without the demo flag. Try the collections menu or ask
“Which Vietnamese restaurant is closest for both of us between UD and UW Red Square?”
The guide minimizes the longer straight-line distance. Travel times, current
parking availability and final bills require separate verification. A live
budget search covers only places with prices. Open a result to see the specific
[menu example](examples/curation/seattle_menu_prices.json), date and source.
See the [field demo and limitations](design/demo.md), [data policy](DATA_SOURCES.md)
and [privacy controls](SECURITY.md). Optional online classification requires explicit
confirmation for each question. The core library needs no model.

## AI Search & Optional API Key Setup

The guide includes a bilingual (English / Chinese) **`✦ AI search`** bar next to the search
input. It works **out of the box without any API key** for structured local queries, and
optionally supports your own LLM API key for free-form intent classification or backend
agent calls.

### 1. Built-in local AI Search (no API key required)

Local parsing runs in the browser and converts constraints directly into verified backend
filters:

- **Cuisines, categories & Chinese aliases**: e.g. `sushi`, `korean`, `dim sum`, `中超` / `grocery`
- **Radius, budget & hours**: e.g. `within 1 km`, `500米以内`, `under $20`, `open now` / `现在营业`
- **Verified facilities & negation**: e.g. `with verified parking`, `public parking`,
  `bike parking` / `bike racks`, `transit`, or `no parking needed` / `不需要停车场`
- **Two-origin meeting points**: e.g. `Vietnamese food between U District and UW Red Square`

### 2. Connect your own API key (optional)

Never commit `.env` or any API key to Git (`.env` is gitignored).

- **Option A — Environment variable for the UI `✦ AI search` OpenRouter fallback (`POST /api/v1/search-suggestion`)**:

  ```sh
  export OPENROUTER_API_KEY="<your-openrouter-key>"
  # Optional model override (default: meta/muse-ember-1.1:free)
  export SAL_OPENROUTER_MODEL="meta/muse-ember-1.1:free"
  python -m SeattleAsianLife.cli serve
  ```

  On macOS, you can store the OpenRouter key encrypted with macOS Keychain instead of
  keeping a plaintext shell export:

  ```sh
  python -m pip install -e '.[api,secure]'
  python -m SeattleAsianLife.credentials
  python -m SeattleAsianLife.cli serve
  ```

  When `OPENROUTER_API_KEY` is active, unrecognized queries still prompt for explicit
  per-question confirmation (`Send to OpenRouter`) and reject addresses, phone numbers,
  and coordinates before any external call.

- **Option B — Backend AI Search agent endpoint (`POST /api/v1/ai-search`)**:

  Set `SAL_AI_API_KEY` (or `OPENAI_API_KEY` / `GEMINI_API_KEY`) along with optional
  `SAL_AI_BASE_URL` (OpenAI-compatible or OpenRouter URL) and `SAL_AI_MODEL`:

  ```sh
  export SAL_AI_API_KEY="<your-api-key>"
  export SAL_AI_BASE_URL="https://openrouter.ai/api/v1"
  export SAL_AI_MODEL="openai/gpt-4o-mini"
  python -m SeattleAsianLife.cli serve
  ```

## Development checks

```sh
python -m pip install -e '.[api,dev,osm,browser,secure]'
python -m playwright install chromium
ruff check .
python -m pytest --cov=SeattleAsianLife
npm --prefix frontend run typecheck
npm --prefix frontend run lint
npm --prefix frontend test
npm --prefix frontend run build
```

For the React browser tests, run `VITE_USE_MOCK_API=true npm --prefix frontend run dev -- --host 127.0.0.1 --strictPort`
in a separate terminal. In the test terminal run
`SEATTLEASIANLIFE_MOCK_UI_URL=http://127.0.0.1:5173 python -m pytest tests/browser`.
The [test workflow](.github/workflows/testsuite.yaml) covers Python 3.10, 3.12 and
3.13 with browser checks on 3.12. The [frontend workflow](.github/workflows/frontend.yaml)
runs Node checks.

## Contributors and AI assistance

| Contributor | Main contributions |
| --- | --- |
| [David Xu](https://github.com/dehuixu2002) | Place search, distance and travel queries, FastAPI, web foundation and data integration |
| [Evan Fan](https://github.com/EvanFan1213) | County inspection processing, establishment matching, inspection histories and tests |
| [Johnson Zhang](https://github.com/xinyz62) | Map and user interface, local guide launcher, place filters and UI tests |
| [Wentao Yan](https://github.com/Yan15T) | Place ingestion, normalization, classification, publication and tests |

ChatGPT and coding agents helped draft synthetic fixtures, compare libraries, write
and review Python and TypeScript, investigate data gaps, test browser behavior and
prepare documentation and presentation materials. Source-specific evidence remains
in the [curation records](examples/curation/). The optional classifier proposes a
filter. The local dataset supplies the results. See the [AI disclosure](docs/ai_assistance.md).

## Design and project records

- [30 user stories](design/user_stories.md), [use cases](design/use_cases.md) and [component design](design/component_specification.md)
- [Technology review](design/technology_review_slides.pdf), [experiment](examples/technology_review/) and [final presentation](design/final_presentation.pdf)
- [Functional specification](docs/functional_specification.md), [team agreement](docs/team_constitution.md) and [implementation issues](docs/implementation_issues.md)
- [Place processing](docs/place_data_processing.md), [data contracts](docs/data_sources_and_contracts.md) and [transport snapshots](docs/transportation_snapshots.md)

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
