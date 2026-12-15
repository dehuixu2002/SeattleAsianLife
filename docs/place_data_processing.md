# Production place data processing (Issue #28 / PR #33)

Workstream A owns place acquisition, shared file/text helpers, cleaning,
classification, quality reporting and reproducibility. Shared models, search,
inspection matching and transportation implementations are unchanged by this work.
This is Final Project functionality; HW3 tests and peer-review material are outside scope.

## Offline workflow and source ownership

```bash
python -m pip install -e '.[dev,osm]'
python examples/acquire_places.py --download
# Reuse David's local copy, with no download:
python examples/acquire_places.py --pbf data/raw/osm/Seattle.osm.pbf
# Optional manually reviewed evidence, kept outside Git:
python examples/acquire_places.py --pbf data/raw/osm/Seattle.osm.pbf \
  --curation data/curation/places.json --output-dir data/processed/places
```

The PBF path and URL follow Architecture V2: BBBike's Seattle extract at
`https://download.bbbike.org/osm/bbbike/Seattle/Seattle.osm.pbf`.
`ensure_pbf` reuses the existing file and verifies an adjacent
`Seattle.osm.pbf.manifest.json`; `--expected-sha256` can pin an external copy.
Only a missing file with explicit `--download` causes a network request.
A download is staged, checked and recorded with its URL, checksum, source header
and retrieval time. Offline extraction parses the complete file before publishing.
There is no runtime Overpass/Nominatim dependency. `osmium` and `shapely` are
optional production extras; CI installs them to run synthetic extraction tests.
David can reuse `ensure_pbf`/`sha256_file` and the same local PBF for parking;
this implementation does not acquire or resolve parking entities.

## Geometry and geographic scope

- Nodes retain their original coordinates. Closed ways and assembled
  multipolygon relations use an interior representative point, respecting holes.
  Open ways use a line midpoint. These are representative locations, not entrances
  or route endpoints. Unsupported relation types/incomplete geometry retain
  missing coordinates and are excluded from production recommendations.
- The city polygon is extracted from the **same PBF**, using Seattle's
  `boundary=administrative`, `admin_level=8` area. Missing/ambiguous/invalid city
  geometry fails explicitly. This avoids treating the BBBike bounding box or the
  earlier rectangular demonstration window as the city boundary.
- Production scope includes the polygon edge and excludes surrounding cities,
  `(0, 0)`, missing longitude signs and invalid coordinates. No surrounding-area
  exception is enabled. Generic CSV/JSON readers and `clean_places` remain
  geographically unrestricted.
- OSM boundaries are community-maintained administrative geometry, not a legal
  survey. Geometry is processed in longitude/latitude for representative points;
  distance checks still use the existing meter-based Haversine interface.

## Classification and shared cuisine contract

`classify_destination` triages **uncurated** candidates into `confirmed`,
`rejected` and `uncertain`, retaining reasons and original source tags in the
review/audit artifacts. Only supported, located, in-city candidates enter the
canonical recommendation table. `confirmed` means evidence-supported by source
or cited curation, not independently verified ownership, authenticity or operation.

Explicit regional cuisines and specialty tags include cantonese, sichuan,
szechuan, boba, matcha, teriyaki and Vietnamese bakery evidence. Bakery/dessert/tea
venues map to the existing `cafe` category, not a new shared-model enum. Asian
religious traditions can support cultural relevance, based on explicit site tags.
The geographic scope is pan-Asian, including South/West Asian cuisines already
represented by the project taxonomy. This is a declared discovery scope, not a
claim about the proprietor's ethnicity.

Missing cuisine, generic tea/coffee/bakery/dessert and names alone **do not**
establish Asian relevance. Explicit unrelated cuisine/chain evidence is rejected;
ambiguous combinations go to review. Poke alone is reviewed rather than assumed
Asian. Explicit Asian fusion and Japanese-American teriyaki are in scope. Private
access is reviewed; explicit disused/abandoned tags are excluded. Missing or
outdated OSM operation tags do not prove a venue is currently open.

The nullable `string` cuisine field is preserved. `normalize_cuisine` applies
NFKC/casefold/whitespace normalization to **each** token, converts commas to
semicolons, removes empty/repeated tokens and retains secondary tags in source
order. Spaces, underscores and hyphens inside meaningful tokens are retained.
Regional classification aliases do not silently rewrite or discard source tokens.
This agrees with David's complete-token matching in PR #34. `classify_place`
remains the compatibility helper for already-curated inputs; it is not proof of
Asian relevance and must not replace production triage.

Curation is an optional JSON map from exact OSM `source_id` to `decision`
(`include`/`exclude`). Each decision requires a nonblank `expected_name`,
`reference_url` and `reason`. A name mismatch returns the candidate to review.
A matching, cited `include` takes precedence over cuisine evidence and preserves
the source cuisine. Schema, city boundary, access, activity and duplicate checks
still apply. The CLI uses [Seattle landmark decisions](../examples/curation/seattle_places.json)
by default. Use `--curation` to supply a local replacement, which can live under
`data/curation/`. The published configuration retains evidence and its checksum.

## Shared helper and inspection handoff

- `read_csv_records(source, dtypes=None)` preserves leading-zero IDs/postal codes
  and literal `NA` strings; blank cells become `pd.NA`. Invalid structure, decode,
  IO, dtype and integer-overflow failures raise `DataLoadError` with their cause.
- `read_json_records` reads an object array. `load_places` validates place schema
  and preserves JSON booleans for row validation, instead of converting them into
  valid-looking names, IDs or optional text. Nominatim city/town/village/
  municipality variations are supported; unknown city remains missing.
- `load_places` automatically verifies an adjacent metadata checksum or an
  explicit manifest. Source acquisition/snapshot timestamps are kept separately
  from `DataFrame.attrs['loaded_at']`. Without an acquisition manifest, local
  file modification time is a documented fallback, not proof of original retrieval.
- `clean_places(raw_places)` retains its two-DataFrame return contract, exact
  `PLACES_COLUMNS`/`PLACES_DTYPES`, nullable values and stable OSM IDs. More complete
  agreeing duplicates are selected deterministically; complementary fields can
  be retained. Significant name/address/city/postal/price/website/hours/cuisine or
  location conflicts are quarantined. Source-ID and exact normalized address/name
  duplicates remain in review; no fuzzy, operator-brand or unit-number merging.
- Raw candidates retain all OSM tags, including individual address components,
  unit numbers, city variants, websites and object update times. Canonical addresses
  retain units/directions and identifiers retain casing/leading zeros. Street
  abbreviation expansion, chains, shared addresses and uncertain inspection
  matching remain Evan's responsibility; they are not resolved by this pipeline.

## Complete dataset publication and reading

```python
from SeattleAsianLife.place_snapshots import load_place_snapshot
places, manifest = load_place_snapshot('data/processed/places/places.manifest.json')
```

A refresh writes immutable, versioned clean CSV, review CSV, metadata JSON and
candidate audit JSON files. It then atomically replaces **one**
`places.manifest.json`. Readers resolve it once and verify every artifact checksum
using the existing flat-file manifest convention/public resolver. A failure in an
artifact move or the final manifest replacement leaves the complete prior dataset
readable. After replacement, a staging cleanup error reports that publication
succeeded and preserves every file referenced by the new manifest. Readers require
the top-level `file` and `sha256` to match `artifacts.clean` when present.
`load_places` also accepts legacy single-file manifests and verifies their checksum.
Old versions are retained for readers already holding an older manifest.
Full power-loss durability and automatic version garbage collection are not claimed.
The old independent replacement of `places_clean.csv`/metadata is retired.

```bash
python -m SeattleAsianLife.data_processing tests/fixtures/sample_places_raw.csv \
  --output-dir /tmp/synthetic-places
```

The generic CLI also uses atomic manifests. Its curator input contract is unchanged;
use `acquire_places.py` for uncurated, city-scoped production acquisition.

## Data policy, prices and limitations

Downloaded PBFs, source manifests, local curation overrides and generated
production datasets stay outside Git. Only small **synthetic** Final Project
fixtures are used in tests. The earlier four-record real snapshot and its generated
outputs were removed from tracking by a normal commit; history was not rewritten.
The project's MIT license covers software, not OSM data. Required data attribution
is **© OpenStreetMap contributors**, under [ODbL 1.0](https://www.openstreetmap.org/copyright).
Keep OSM and municipal raw layers separate, following the shared data policy.

No reliable, reusable numeric place price was established from the inspected OSM
extract. Menu links, payment/fee tags and dishes do not define a canonical numeric
place price. Google Places content has caching/reuse and display restrictions
([provider policy](https://developers.google.com/maps/documentation/places/web-service/policies));
price tiers/ranges are not an openly licensed replacement for this project's
numeric budget field. An API key/service agreement or explicitly licensed,
timestamped menu source would need a separate ingestion contract, currency/price
semantics and owner approval. Unknown prices remain `pd.NA`, never zero; budget
search therefore excludes them. This investigation does not block the core pipeline.

See [real validation evidence](place_data_validation.md) for actual results,
source checksums, exclusions, coverage, reproducibility and remaining coordination.
