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
python examples/acquire_osm_parking.py \
  --sdot-manifest data/raw/transportation/seattle_offstreet.manifest.json
python examples/prepare_live_data.py \
  --places-manifest data/processed/places/places.manifest.json \
  --inspection-csv data/raw/inspections/king_county_seattle.csv \
  --transport-dir data/raw/transportation \
  --parking-csv data/processed/parking/offstreet_parking_v2.csv \
  --output-dir data/processed/live

(cd frontend && npm ci && VITE_USE_MOCK_API=false VITE_API_BASE_URL='' npm run build)
SEATTLEASIANLIFE_PLACES_MANIFEST=data/processed/places/places.manifest.json \
SEATTLEASIANLIFE_FACILITIES_CSV=data/processed/live/facilities.csv \
SEATTLEASIANLIFE_INSPECTIONS_CSV=data/processed/live/inspections.csv \
SEATTLEASIANLIFE_MATCHES_CSV=data/processed/live/matches.csv \
SEATTLEASIANLIFE_DATA_REPORT=data/processed/live/report.json \
python -m uvicorn SeattleAsianLife.api.app:app --host 127.0.0.1 --port 8000
```

Open `http://127.0.0.1:8000/`. The API serves the React build made before startup.
Use a new output directory when refreshing an existing bundle. The local report records
input hashes, field gaps, inspection match counts, and traffic source retrieval times.
The production inputs and generated data stay in gitignored directories.

## Data integration

- **Places.** Set `SEATTLEASIANLIFE_PLACES_MANIFEST` to a published `places.manifest.json` (using `place_snapshots.load_place_snapshot`) to preserve verified checksums, `retrieved_at`, `snapshot_timestamp`, `license`, and `attribution` in `/api/v1/data-status`; `SEATTLEASIANLIFE_PLACES_CSV` remains supported for canonical offline CSV fixtures. API search delegates directly to `search.search_places`, including multi-valued semicolon cuisine tokens from PR #34.
- **Inspections.** `SEATTLEASIANLIFE_INSPECTIONS_CSV` and `SEATTLEASIANLIFE_MATCHES_CSV` serve as the handoff for canonical offline data, binding `get_inspection_history` and `get_latest_inspection` from `SeattleAsianLife.inspections`. Missing inspection data returns `unavailable` with the disclaimer.
- **Transportation.** `SEATTLEASIANLIFE_FACILITIES_CSV` provides normalized facilities. `/api/v1/data-status` derives per-source counts from loaded records and keeps `seattle_bike` at `not_loaded` when only the OSM fallback is present. A matching `SEATTLEASIANLIFE_DATA_REPORT` supplies verified retrieval times for the bundled transit, bike and street feeds.
- **Parking V2.** The live bundle combines enriched off-street records with the existing transit, bike and street feeds. Both parking switches apply to enriched data and maintain provenance. The API excludes private and prohibited parking. Legacy entries lacking eligibility data require `include_unverified_parking=true`.

| Field | Evidence needed for the Parking V2 adapter |
| --- | --- |
| `access_status` | Explicit public, permissive, restricted or denied access from municipal records, OSM tags, or independently verified signage. Facility type and capacity alone leave access unknown. |
| `verification_status` | Source verification, corroborated entity matches, or documented review. Retain unverified or conflicting findings. |
| `pricing_status` | Trusted fee or rate data with applicable hours or validation conditions. Treat missing fees as unknown. |
| `source_provenance` | Original SDOT/OSM identifiers, source timestamps and conflicting field values. Static capacity describes recorded stalls. |

`TASK-API-01/02` remain open for the production integrations and the enriched parking contract.
