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
Use a canonical King County raw CSV for the inspection input.

```bash
python examples/acquire_places.py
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

`TASK-API-01/02` remain open for the production integrations and the enriched parking contract.

### Optional OpenRouter search

Run the integrated guide with `OPENROUTER_API_KEY` in the server environment.
Keep the key out of Vite, Git and browser storage. The default model is
`meta/muse-ember-1.1:free`. Set `SAL_OPENROUTER_MODEL=openrouter/free` to try
automatic free routing. Availability depends on provider limits and privacy settings.
Only free model IDs on the server allowlist are accepted. The request excludes
providers flagged for training on the submitted content. This does not promise
zero retention.

The Ask button posts a question (up to 300 characters) to
`POST /api/v1/search-suggestion`. Only the entered text and a fixed classification
instruction/schema go to OpenRouter. Never include personal data in the question.
The browser immediately searches the returned category or cuisine. It recognizes
U District (Sound Transit station N07), UW Red Square, Allen Center, Odegaard and HUB.
For two landmarks the browser ranks all located matches by the larger straight-line
distance, breaking ties by total distance and ID before pagination. A manual distance
limit applies to both. Example buttons are local presets even when connected.
Without a key or in demo mode the guide offers examples only.

Use this on loopback. Before exposing the endpoint on a public host, add access
controls and rate limits to protect the account quota.
