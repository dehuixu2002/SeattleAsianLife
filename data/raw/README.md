# Seattle place snapshot (Issue #28)

`places_seattle.json` is a **real, small OpenStreetMap snapshot**, acquired on
December 1, 2026 (America/Los_Angeles), separate from synthetic `tests/fixtures/`.
Attribution: **© OpenStreetMap contributors**. License:
[ODbL 1.0](https://www.openstreetmap.org/copyright).

`places_seattle.metadata.json` records exact query URLs, UTC acquisition times,
bounding box, per-query offsets/counts, scope and SHA-256 checksum.
West/south/east/north bounds are `[-122.46, 47.49, -122.22, 47.74]`: a Seattle-area
rectangle, not a city boundary polygon. Four finite named searches were cached
sequentially:

| Search | Raw results | Cleaning finding |
| --- | ---: | --- |
| Uwajimaya Seattle | 2 | Supermarket → grocery; retail landuse → review |
| Wing Luke Museum Seattle | 1 | Museum → cultural |
| Jade Garden Seattle | 1 | Chinese restaurant → restaurant |
| Matcha Cafe Maiko Seattle | 0 | Empty result retained in manifest |

All three retained places have coordinates/source IDs and lack reliable numeric
prices. Missing prices/cuisines/update timestamps remain blank (`pd.NA` on
import). Hours/websites are source observations, not independently verified
current operating information. The curator selected the museum and market for
Asian destination scope; affiliation is not inferred from names or fabricated
as cuisine. This is not a complete Seattle inventory; absence does not imply
a business is absent or closed.

## Reproduce processing offline

From the repository root after the README development installation:

```bash
python -m SeattleAsianLife.data_processing data/raw/places_seattle.json --output-dir data/processed
```

Outputs: `places_clean.csv` (3 rows), `places_review.csv` (1 excluded raw row with
`invalid_category`), and `places_metadata.json` (provenance/counts/missing-data
findings). Tables reproduce exactly; metadata `retrieved_at` is local load time.
Original acquisition times are in the raw manifest. No network is required.
Missing/malformed files, missing schema and imports with no valid rows fail
before existing processed files are replaced.

## Refresh deliberately

Follow the [Nominatim usage policy](https://operations.osmfoundation.org/policies/nominatim/):
identify the application, send at most one request per second from one machine
and thread, cache results, and do not systematically enumerate an area's POIs.
These four bounded named searches do not provide a generic geocoder or bulk
Seattle inventory. Do not fetch during tests or application searches. For wider
coverage use a local curated OSM extract; public Overpass remains unreliable in
[the source contracts](../../docs/data_sources_and_contracts.md).

For an intentional refresh use a new staging directory. Run this once per
listed name, replacing query/output filename and waiting at least one second
between requests. Keep an empty successful array as evidence; HTTP errors or
malformed responses must not replace validated snapshots.

```bash
curl --fail --silent --show-error --location --max-time 30 --get \
  --user-agent 'SeattleAsianLife/0.1 (CSE583; https://github.com/dehuixu2002/SeattleAsianLife)' \
  --data-urlencode 'q=Uwajimaya Seattle' \
  --data-urlencode 'format=jsonv2' \
  --data-urlencode 'addressdetails=1' \
  --data-urlencode 'extratags=1' \
  --data-urlencode 'limit=3' \
  --data-urlencode 'viewbox=-122.46,47.74,-122.22,47.49' \
  --data-urlencode 'bounded=1' \
  --output /tmp/uwajimaya-refresh.json \
  https://nominatim.openstreetmap.org/search
```

Repeat only the other three explicitly listed names for this sample. Concatenate
the four successful JSON arrays in table order without changing their objects;
retain original responses in staging. Record each URL, UTC time, count/offset
in a new manifest and compute the combined file's SHA-256. Process the staged
JSON into a staged output directory, inspect scope/review rows, then replace
the raw snapshot, manifest and processed outputs together. Existing validated
files remain until review succeeds. Live results may change; the checked-in
snapshot is the reproducible input.
