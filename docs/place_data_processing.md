# Place data processing: Issue #28 handoff

Workstream A implements shared file/text utilities, place acquisition,
classification, cleaning, deduplication and quality reporting. Inspection,
transportation, search and UI remain with their owners. Authoritative
`models.py` schemas and synthetic fixtures are unchanged.

## Shared helper contract for Evan and David

| Helper | Stable behavior |
| --- | --- |
| `read_csv_records(source, dtypes=None)` | Local UTF-8/BOM CSV; unspecified columns use nullable `string`. Empty cells → `pd.NA`; literal `NA` and leading zeros survive. Explicit mappings such as `KING_COUNTY_RAW_DTYPES` convert present columns. Malformed rows/headers, unreadable files, decoding/conversion errors raise `DataLoadError`. No dataset-specific schema is imposed. |
| `read_json_records(source)` | Local array of objects → DataFrame. JSON numeric tokens remain strings to protect IDs; nested objects remain available to adapters. Invalid syntax/root/rows raise `DataLoadError`; `[]` returns a columnless empty table. Does not interpret GeoJSON or inspection schemas. |
| `load_places(source)` | Canonical CSV/JSON or cached Nominatim `jsonv2` array → `(raw_df, SourceMetadata)`. Requires `PLACES_REQUIRED_RAW_COLUMNS`. Raw fields remain nullable strings so bad numeric values reach review. Empty schema-less JSON fails; a required-header CSV with zero rows succeeds. Unsupported formats raise `DataLoadError`. |
| `normalize_text(value)` | NFKC Unicode normalization, casefolding, collapsed whitespace; `None`, `pd.NA`, NaN and NaT → `""`. |
| `normalize_address(value)` | Same normalization plus periods/commas replaced by spaces; street/unit numbers retained. No inferred abbreviations/fuzzy matches. |
| `classify_place(category, cuisine=None)` | Canonical categories plus OSM aliases: `fast_food`, `food_court`, `café`, `coffee_shop`, `tea_shop`, `supermarket`, `convenience`, `museum`, `arts_centre`, `community_centre`. Explicit non-Asian cuisine without an Asian tag is excluded. Missing/neutral cuisine requires curator-established scope; names never establish affiliation. |
| `clean_places(raw_places)` | Returns `(clean_df, flagged_review_df)` without mutating input. Exact `PLACES_COLUMNS` order and `PLACES_DTYPES`, including empty results. Review rows retain original values plus semicolon-delimited nullable-string `review_reason`. |

Keep source-specific acquisition, matching and facility rules in their owning
component. This document publishes the shared helper contract for Evan and
David to review. Coordinate future behavior/schema changes with the affected
owners before integration.

## IDs, validation and deduplication

- Preserve existing nonblank `place_id`. Otherwise OSM `osm:node/0007` becomes
  `sal_osm_node_0007`, matching shared fixtures; generic sources use deterministic
  UUID5 from source and exact source ID. IDs do not depend on row order. Opaque
  source IDs preserve casing and leading zeros.
- Normalize name/address/cuisine/city/category; preserve provenance and case of
  URLs/hours. Optional missing values stay `pd.NA`; prices, coordinates and update
  timestamps are never inferred. Undocumented OSM price tags are not treated as
  reliable numeric prices.
- Exclude/report missing required fields, invalid categories, explicit non-Asian
  cuisines, malformed/boolean/infinite numbers, negative prices and coordinates
  beyond WGS84 bounds. Bounds are inclusive; zero is valid. An invalid coordinate
  is rejected even when its partner is missing.
- Keep/report valid records missing either coordinate as `missing_coordinates`.
  Missing prices alone are allowed. Downstream budget search must enforce
  `price.notna()`; search is outside this workstream.
- Keep the first valid source identity; reject/report duplicate `(normalized
  source, exact source_id)`, conflicting `place_id`, or exact normalized
  `(name, category, nonempty address, city, zip_code)`. No fuzzy merges. Missing
  addresses/different units are not collapsed by name. Excluded duplicates
  retain original provenance in review rows.

Core reasons: `missing_required:<column>`, `invalid_required:<column>`,
`invalid_category`, `non_asian_cuisine`, `invalid_latitude`, `invalid_longitude`,
`invalid_coordinates`, `invalid_price`, `duplicate_source_id`, `duplicate_place_id`,
`duplicate_name_address`, `missing_coordinates`. Uncertain inspection matches
belong to Workstream B and are not fabricated here.

## Evidence and remaining delivery gates

- Synthetic fixture: 8 raw → 7 clean; 2 review rows (duplicate/missing
  coordinates); 3 missing prices. Full values/dtypes and selected
  `expected_outputs.json` IDs are checked offline. Shared fixture display text
  is normalized for comparison; the fixture remains unchanged.
- Real snapshot: 4 raw → 3 clean; 1 retail landuse review row; all 3 prices
  missing. Raw SHA-256, provenance/policy, refresh steps and limitations are in
  [data/raw/README.md](../data/raw/README.md).
- Tests cover malformed/missing/unreadable inputs, required columns, metadata,
  leading zeros, Unicode, classification, invalid/missing numbers, duplicates,
  stable IDs, immutability and failed imports retaining all outputs byte-for-byte.
- Verify acceptance first, then place tests, full suite and existing
  Ruff/package/coverage CI checks. No type checker is configured.
- Another member's PR approval, GitHub-hosted CI and reviewed integration remain
  delivery gates. The shared helper contract above is included for downstream
  owner review; creating a PR does not imply approval or merge this work.

## Local verification (December 1, 2026, America/Los_Angeles)

Checks ran in this order; no tests were skipped, disabled or marked xfail:

| Stage | Actual check | Result |
| --- | --- | --- |
| Issue acceptance | `pytest tests/test_data_loader.py tests/test_data_processing.py -q -k 'matches_shared_fixture or raw_ids_postal or shared_reader_supports or real_snapshot_provenance or destination_classification or numeric_validation or missing_required_values or stable_ids or duplicate_name_address or missing_coordinates or failed_import'` | 55 passed; the other 78 cases ran at the next stage |
| Related tests | `python -m pytest tests/test_data_loader.py tests/test_data_processing.py -q` | 133 passed on each Python version |
| Full suite | `python -m pytest -q` | 138 passed on each Python version |
| Configured CI checks | `ruff check .`; package installation with `--no-deps --no-build-isolation`; `python -m pytest --cov=SeattleAsianLife --cov-report=term-missing` | All passed on each Python version; 138 passed with 99% package coverage |

The local CI matrix used Python **3.10.12 / 3.12.16 / 3.13.18**, with the built
package installed into separate virtual environments. Python 3.10 used Pandas
2.3.3; Python 3.12/3.13 used Pandas 3.1.2. The raw real snapshot was also processed
through `python -m SeattleAsianLife.data_processing ...`, producing the checked-in
3 clean / 1 review rows. Acceptance evidence covers every local A1/A2 deliverable;
the remaining human/remote delivery gates above are still open.

## Verification against updated main (December 3, 2026)

The branch was updated to `main` at `4a986c9` before publishing. The PR adds only
Workstream A changes; the already-merged search/transportation modules and their
tests are retained. The full suite now includes those components:

- Python 3.10.12, 3.12.16 and 3.13.18: package installation with
  `--no-deps --no-build-isolation` passed, followed by all **196 tests passing**
  with **96% overall package coverage**. Place modules remain at **99%** each.
- `ruff check .` and `git diff --check` passed.
- The 133 place tests remain passing; no tests were skipped or weakened.

The earlier 138-test/99%-overall result above records the original baseline;
the latest 196-test result includes the additional upstream components.
