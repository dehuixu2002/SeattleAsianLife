# FastAPI v1 development

The API loads configured local snapshots once at startup. Use the synthetic Final Project fixtures for offline development.

```bash
python -m pip install -e '.[api,dev]'
SEATTLEASIANLIFE_PLACES_CSV=tests/fixtures/sample_places_clean.csv \
SEATTLEASIANLIFE_FACILITIES_CSV=tests/fixtures/sample_facilities.csv \
python -m uvicorn SeattleAsianLife.api.app:app --host 127.0.0.1 --port 8000
```

Open `/docs` for OpenAPI or start with `GET /api/v1/places?category=restaurant`. Use a returned `place_id` to request detail, inspections and accessibility. The development frontend can use the Vite proxy with `VITE_USE_MOCK_API=false` and an empty `VITE_API_BASE_URL`. Run `python -m pytest tests/test_api.py` for the offline contract tests.

## Data integration

- **Places.** Set `SEATTLEASIANLIFE_PLACES_MANIFEST` to a published `places.manifest.json` (using `place_snapshots.load_place_snapshot`) to preserve verified checksums, `retrieved_at`, `snapshot_timestamp`, `license`, and `attribution` in `/api/v1/data-status`; `SEATTLEASIANLIFE_PLACES_CSV` remains supported for canonical offline CSV fixtures. API search delegates directly to `search.search_places`, including multi-valued semicolon cuisine tokens from PR #34.
- **Inspections.** `SEATTLEASIANLIFE_INSPECTIONS_CSV` and `SEATTLEASIANLIFE_MATCHES_CSV` serve as the handoff for canonical offline data. The runtime binds `get_inspection_history` and `get_latest_inspection` when the #36 module becomes available. Missing inspection data returns `unavailable` with the disclaimer. The contract suite uses an injected inspection reader until the #36 attribution and serialization fixes land.
- **Transportation.** `SEATTLEASIANLIFE_FACILITIES_CSV` provides normalized facilities. The compiled table alone gives incomplete information about which individual transportation sources were loaded. Wire the verified feed manifests before presenting their freshness or availability. Accessibility continues to use the existing Python geographic calculations.
- **Parking V2.** The starter treats legacy facilities' access and verification as unknown and exposes those candidates only with `include_unverified_parking=true`. No parking eligibility fields are emitted from legacy inputs. Once enriched data is available, the adapter must apply both flags, exclude private and prohibited facilities, and retain source provenance per field.

| Field | Evidence needed for the Parking V2 adapter |
| --- | --- |
| `access_status` | Explicit public, permissive, restricted or denied access from municipal records, OSM tags, or independently verified signage. Facility type and capacity alone leave access unknown. |
| `verification_status` | Source verification, corroborated entity matches, or documented review. Retain unverified or conflicting findings. |
| `pricing_status` | Trusted fee or rate data with applicable hours or validation conditions. Treat missing fees as unknown. |
| `source_provenance` | Original SDOT/OSM identifiers, source timestamps and conflicting field values. Static capacity describes recorded stalls. |

`TASK-API-01/02` remain open for the production integrations and the enriched parking contract.
