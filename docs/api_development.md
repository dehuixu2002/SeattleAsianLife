# FastAPI v1 development

The API loads configured local snapshots once at startup. Use the synthetic Final Project fixtures for offline development.

```bash
python -m pip install -e '.[api,dev]'
SEATTLEASIANLIFE_PLACES_CSV=tests/fixtures/sample_places_clean.csv \
SEATTLEASIANLIFE_FACILITIES_CSV=tests/fixtures/sample_facilities.csv \
python -m uvicorn SeattleAsianLife.api.app:app --host 127.0.0.1 --port 8000
```

Open `/docs` for OpenAPI or start with `GET /api/v1/places?category=restaurant`. Use a returned `place_id` to request detail, inspections and accessibility. The development frontend can use the Vite proxy with `VITE_USE_MOCK_API=false` and an empty `VITE_API_BASE_URL`. Run `python -m pytest tests/test_api.py` for the offline contract tests.

## Run the live map from local snapshots

From the repository root, install `.[api,osm]`, acquire the local inputs documented in
[Data Sources & Contracts](data_sources_and_contracts.md), and build the runtime bundle.
Download the county's raw Seattle inspection rows first. The cleaned release CSV
uses different field names. Run this Python snippet from the repository root:

```python
from io import BytesIO
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import urlopen

import pandas as pd
from SeattleAsianLife.models import INSPECTIONS_REQUIRED_RAW_COLUMNS

endpoint = "https://data.kingcounty.gov/resource/r878-4sxa.csv"
pages = []
offset = 0
while True:
    query = urlencode({"$where": "upper(city) = 'SEATTLE'", "$order": ":id",
                       "$limit": 10000, "$offset": offset})
    with urlopen(f"{endpoint}?{query}", timeout=120) as response:
        page = pd.read_csv(BytesIO(response.read()), dtype=str, keep_default_na=False)
    if missing := set(INSPECTIONS_REQUIRED_RAW_COLUMNS) - set(page.columns):
        raise ValueError(f"Missing raw inspection columns: {sorted(missing)}")
    pages.append(page)
    offset += len(page)
    if len(page) < 10000:
        break
if not offset:
    raise ValueError("The county returned no Seattle records")
target = Path("data/raw/inspections/king_county_seattle.csv")
target.parent.mkdir(parents=True, exist_ok=True)
pd.concat(pages, ignore_index=True).to_csv(target, index=False)
print(f"Saved {offset} raw rows to {target}")
```

Keep the CSV to reproduce a particular run. The county updates this feed.

```bash
python examples/acquire_places.py --download
python examples/acquire_transportation.py
python examples/acquire_osm_parking.py \
  --sdot-manifest data/raw/transportation/seattle_offstreet.manifest.json
python examples/prepare_live_data.py \
  --places-manifest data/processed/places/places.manifest.json \
  --inspection-csv data/raw/inspections/king_county_seattle.csv \
  --transport-dir data/raw/transportation \
  --parking-csv data/processed/parking/offstreet_parking_v2.csv \
  --output-dir data/processed/live

(cd frontend && npm ci && VITE_USE_MOCK_API=false VITE_API_BASE_URL='' npm run build)
SEATTLEASIANLIFE_LIVE_BUNDLE=data/processed/live \
python -m uvicorn SeattleAsianLife.api.app:app --host 127.0.0.1 --port 8000
```

Open `http://127.0.0.1:8000/`. The API serves the React build made before startup.
Use a new output directory when refreshing a bundle, then point the server at that directory.
The bundle includes an integrity-checked copy of the place snapshot and hashes of all
runtime inputs in `report.json`. The server checks those hashes at startup and refuses a
bundle with missing or changed inputs. Startup reads local files only.
The report also records field gaps, inspection match counts and transportation provenance.
Refresh Sound Transit from the official feed before rebuilding a deployment bundle.
The individual snapshot environment variables remain available for offline development.
Production inputs and generated outputs stay in gitignored directories.
See [Data sources and releases](../DATA_SOURCES.md) for redistribution terms.

The place and parking acquisition CLIs include small, cited curation lists in
`examples/curation/`. Use `--curation` to supply a replacement list.
Parking evidence checks the facility ID and expected name. Conditional access
goes into the opt-in layer and conflicting records stay subject to review.
Conditional prices appear as variable. The parking detail links to an operator
when a reviewed row has an evidence URL.

## Data integration

- **Places.** Set `SEATTLEASIANLIFE_PLACES_MANIFEST` to a published `places.manifest.json` (using `place_snapshots.load_place_snapshot`) to preserve verified checksums, `retrieved_at`, `snapshot_timestamp`, `license`, and `attribution` in `/api/v1/data-status`; `SEATTLEASIANLIFE_PLACES_CSV` remains supported for canonical offline CSV fixtures. API search delegates directly to `search.search_places`, including multi-valued semicolon cuisine tokens from PR #34.
- **Inspections.** `SEATTLEASIANLIFE_INSPECTIONS_CSV` and `SEATTLEASIANLIFE_MATCHES_CSV` serve as the handoff for canonical offline data, binding `get_inspection_history` and `get_latest_inspection` from `SeattleAsianLife.inspections`. Missing inspection data returns `unavailable` with the disclaimer.
- **Transportation.** `SEATTLEASIANLIFE_FACILITIES_CSV` provides normalized facilities. `/api/v1/data-status` derives per-source counts from loaded records and keeps `seattle_bike` at `not_loaded` when only the OSM fallback is present. A matching `SEATTLEASIANLIFE_DATA_REPORT` supplies verified retrieval times for the bundled transit, bike and street feeds.
- **Parking V2.** The live bundle combines enriched off-street records with the existing transit, bike and street feeds. Use `include_street_parking=true` for static curb restrictions and `false` for off-street options only. Omitting it preserves the combined legacy opt-in via `include_unverified_parking`. Street segments never imply current availability. The API excludes private and prohibited parking. Legacy entries lacking eligibility data require `include_unverified_parking=true`.

| Field | Evidence needed for the Parking V2 adapter |
| --- | --- |
| `access_status` | Explicit public, permissive, restricted or denied access from municipal records, OSM tags, or independently verified signage. Facility type and capacity alone leave access unknown. |
| `verification_status` | Source verification, corroborated entity matches, or documented review. Retain unverified or conflicting findings. |
| `pricing_status` | Trusted fee or rate data with applicable hours or validation conditions. Treat missing fees as unknown. |
| `source_provenance` | Original SDOT/OSM identifiers, source timestamps and conflicting field values. Static capacity describes recorded stalls. |

## Runtime and data protection

Use `SAL --no-browser` after a local build. The launcher binds to loopback and
discovers `data/processed/live/report.json`. A configured live bundle takes precedence
over loose CSVs. For an update, build a new directory, set
`SEATTLEASIANLIFE_LIVE_BUNDLE` to its path, start a new process and check
`GET /api/v1/ready` plus `GET /api/v1/data-status`. Roll back by restarting against
the prior directory. Keep the previous bundle until the new one passes. Readiness
requires records from all eight sources and returns 503 on partial data. Health alone
cannot verify completeness or freshness. Unknown retrieval dates stay null.

For search text and coordinates use `POST /api/v1/places/search` with a JSON body.
It uses the same filters and pagination as GET. Avoid sensitive data in URLs.
The `collection` values are market, books, stationery, homeware, museum, garden,
community, tea, dessert and bakery. The current evidence and limitations are
[documented here](../design/demo.md). Set `include_street_parking=true` to inspect
curb rules. `street_offset` starts at 0, `street_limit` defaults to 100 and cannot
exceed 200. Use `street_total` to page. Other facilities repeat across street pages.

## Optional OpenRouter search

On macOS, use a private local checkout with an empty or dedicated credential path.

```sh
python -m pip install -e '.[api,secure]'
python -m SeattleAsianLife.credentials
SAL --encrypted-env --no-browser
```

The first command after installation prompts without echo. It encrypts one key in
an owner-only `.env` under the current working directory. The wrapping secret is
separate in the macOS login keychain. Repeat the credential command after rotation.
The launcher decrypts only with the explicit flag in live mode. It ignores credentials
in demo mode. Other deployments can inject `OPENROUTER_API_KEY` at server startup.
Keep credentials out of Vite, Git, logs, examples, screenshots and issue reports.

Sample buttons and supported two-landmark questions resolve locally. For other
questions the user can select **Send to OpenRouter** after reviewing the exact text.
`POST /api/v1/search-suggestion` accepts up to 300 characters. It sends the question and
a fixed classification task to an allowlisted free model, by default
`meta/muse-ember-1.1:free`. The provider policy requests `data_collection=deny`.
No retention guarantee is assumed. Only an allowed cuisine or category can affect
the local search. No device coordinates are attached. Ordinary search still works
when the provider fails. Never enter identifying details.

The separate experimental `/api/v1/ai-search` endpoint uses its own explicit
`SAL_AI_API_KEY`, `SAL_AI_BASE_URL` and `SAL_AI_MODEL` settings. It can send query text,
prior filters and origin flags. Leave it unconfigured for the free guide.
The web UI uses only the suggestion endpoint. See [security boundaries](../SECURITY.md).

### Local checks and review tools

From the guide checkout with the API dependencies installed, run
`python -m SeattleAsianLife.cli validate` and
`python -m SeattleAsianLife.cli coverage` before serving. With no explicit
source settings, these commands prefer the checked `data/processed/live`
bundle. The same settings apply to `serve` and `mcp`. Run
`python -m SeattleAsianLife.cli serve --port 8000` after building the frontend.
The service uses this checkout's compiled assets.

- `python -m SeattleAsianLife.cli alias-review` lists uncertain branches whose
  trade names may agree at a unique address. Verify the operator and county
  identity independently before adding a reviewed alias.
- `python -m SeattleAsianLife.cli menu-review menu.html --url https://example.org/menu`
  parses an existing local HTML file. JSON-LD items and numeric range estimates
  are proposals. Verify each branch, item, currency and date against the source
  before adding a dated menu example. Both review commands only print JSON.

### Verify and export a local deployment

Run in a clean checkout with the API dependencies installed and a complete bundle.
Choose a new output filename outside the repository.

```sh
python -m SeattleAsianLife.cli validate --require-ready
python -m SeattleAsianLife.cli coverage
python examples/export_deployment.py ../SeattleAsianLife-runtime.zip
```

The strict check uses the same eight sources as /api/v1/ready. Plain validate
also supports offline subsets and reports missing datasets. Check coverage for
the next menu expiry and examples expiring in the next 14 days. Review menu
evidence and refresh official feeds before rebuilding with prepare_live_data.py.

The ZIP contains a checksummed runtime manifest, normalized tables, attribution,
revision and deployment instructions. Keep the original review artifacts and
raw inputs in the maintainer checkout. Use the ZIP only with a revision that
supports sal-runtime-v1. Review DATA_SOURCES.md before granting access.

### Facility search

Use required_facility for the main filter and additional_facilities for up to
two other requirements. All must match before pagination. For example, POST
this body to /api/v1/places/search for verified free parking and transit.

```json
{"required_facility":"verified_parking","free_parking":true,"additional_facilities":["transit"],"facility_radius_m":500}
```

Search includes verified public and permissive off-street lots by default.
Set include_restricted_parking to true to accept customer or permit lots.
Free parking requires explicit free pricing without validation or conditional
rates. Static records cannot establish current availability. POST requires
typed JSON fields and rejects unknown search keys. GET accepts query strings.
