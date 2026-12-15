# Seattle Asian Life

Find Asian restaurants, cafés, shops and cultural venues in Seattle. Pick a
starting point to see what’s nearby, or compare where two friends could meet.
Open a place to check county food inspections, transit stops and parking.

[Run the guide](#run-the-guide) · [Try a search](#find-a-meeting-place) · [Use Python](#use-the-python-package) · [Run tests](#development-checks)

![Seattle Asian Life with a Seattle map, a list of 754 places and an arrow pointing to AI search](docs/screenshots/seattle-map.png)

*The screenshots use a Seattle snapshot with 754 places. The map shows one page
of results at a time. Map © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright).*

## Run the guide

Use **Python 3.10 or later**, **Node.js 22** and **npm**. Run these commands
in a terminal on macOS, Linux or Ubuntu on Windows (WSL). If you already
have the repository open, start at the virtual environment step.

```sh
git clone https://github.com/dehuixu2002/SeattleAsianLife.git
cd SeattleAsianLife
```

Create a virtual environment, install the Python package and build the website.

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e '.[api]'
npm --prefix frontend ci
npm --prefix frontend run build
```

### Try the built-in demo

```sh
SAL --demo
```

The browser opens automatically. If it doesn’t, copy the local URL from the
terminal. Search for **Noodle House** and click a result. The demo includes
synthetic records and needs no API key. The map background needs internet
access, but you can still search and open records offline.

Keep the terminal open while using the guide. Press **Ctrl+C** to stop it.
Next time, activate the environment and run `SAL --demo` again. Rebuild
the frontend after pulling changes to the website.

### Use the Seattle data

The Seattle dataset comes separately. If you have the runtime ZIP, extract it
and copy its entire `data/processed/live/` folder into the same location in
your clone. You should see `data/processed/live/report.json`. To keep the
files elsewhere, set `SEATTLEASIANLIFE_LIVE_BUNDLE` to the absolute path of
the extracted `live` folder instead.

```sh
python -m SeattleAsianLife.cli validate --require-ready
```

When the report shows `"ready": true`, run `SAL` to open the Seattle guide.
If validation fails, check the bundle’s `REVISION.txt` and the folder location.
See [how to build a snapshot](docs/api_development.md) or
[how to deploy a runtime bundle](docs/deployment_prompt.md).

## Find a meeting place

**1. Ask a question.** One friend is at U District Station and the other is
at UW Red Square. Open **AI search** as shown above, enter the question below
and click **Ask**. This example runs locally.

> Vietnamese food between U District and UW Red Square

For a simple search, type a name or cuisine in **Search places**. Use
**Set starting point** to choose a spot on the map, or **Use my location**
to start from your device’s location.

**2. Compare the two distances.** The guide ranks each restaurant by the
longer of the two straight-line distances, shortest first. In this snapshot,
Sizzle & Crunch is 234 m from the station and 406 m from Red Square. It ranks
ahead of Saigon Deli, where the longer distance is 431 m.

![The meeting search highlights Sizzle and Crunch as the first result and shows the distance from each starting point](docs/screenshots/meeting.png)

Select **Sizzle & Crunch** in the list or click its map pin. The details
panel shows the address, opening hours and directions.

![Sizzle and Crunch selected on the map with numbered arrows pointing to Food inspections and Transit, biking and parking](docs/screenshots/venue.png)

**3. Check food inspections.** Expand **Food inspections** to see past visits.
The guide shows a history only when it can link the place to a county record.
A missing match tells you nothing about the restaurant’s current food safety.

**4. Plan the trip.** Expand **Transit, biking and parking** to see facilities
near the restaurant. The 500 m radius starts at the restaurant. The counts
describe recorded facilities and cannot tell you whether a parking space is open.

| Food inspections | Transit, biking and parking |
| --- | --- |
| ![County record with nine visits and a satisfactory inspection on July 10, 2026](docs/screenshots/inspections.png) | ![Within 500 m of the restaurant, the guide lists 36 transit stops, 97 bike racks and 19 parking records](docs/screenshots/travel.png) |

**Reading the results.** Distances are straight-line estimates. Use the
directions links for routes. A budget filter excludes listings without prices.
A [menu example](examples/curation/seattle_menu_prices.json) covers one item,
so check its date and source before planning a meal. Online classification is
optional and requires confirmation for each question.
[Privacy controls](SECURITY.md) · [Field demo and limitations](design/demo.md)

## Use the Python package

For Python-only use, run `python -m pip install .` from the project root
in an active virtual environment. You can skip Node.js and the website build.
This example uses the synthetic records included in the package.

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

The [public data snapshots](data/releases/2026-12-15/README.md) include nine CSV
tables and an offline example that joins Seattle places to county inspections.

- **OpenStreetMap** (<https://www.openstreetmap.org/> & BBBike Seattle PBF extract) — Open Database License (**ODbL 1.0**), `© OpenStreetMap contributors`.
- **Public Health – Seattle & King County, Food Establishment Inspection Data** (`r878-4sxa`, <https://data.kingcounty.gov/Health-Wellness/Food-Establishment-Inspection-Data/r878-4sxa>) — Public Domain, attributed to `Public Health - Seattle & King County`.
- **King County Metro GTFS** — Static bus stops and routes; `"Transit scheduling, geographic, and real-time data provided by permission of King County."`
- **Sound Transit GTFS & Link Light Rail Stations** — Follow Sound Transit Open Transit Data Terms of Use.
- **City of Seattle GIS / SDOT Open Data** (<https://data-seattlecitygis.opendata.arcgis.com/>) — Bicycle racks, garages, parking lots, and street parking layers.

## License

This project's source code is licensed under the MIT License — see [LICENSE](./LICENSE). Third-party datasets follow their respective terms above.
