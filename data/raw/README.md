# Local production data

Do not commit downloaded third-party data, source manifests, manual production
curation or generated outputs. This directory's documentation is tracked; data is
ignored. Final Project tests use only synthetic records under `tests/fixtures/`
and generated synthetic PBFs in pytest temporary directories.

For the common OSM input, reuse `data/raw/osm/Seattle.osm.pbf`, the BBBike Seattle
source used by the Architecture V2 parking workstream. Supply a local file or
explicitly download a missing one:

```bash
python -m pip install -e '.[dev,osm]'
python examples/acquire_places.py --download
python examples/acquire_places.py --pbf data/raw/osm/Seattle.osm.pbf \
  --expected-sha256 YOUR_RECORDED_SHA256 \
  --curation data/curation/places.json --output-dir data/processed/places
```

`--curation` is optional. Its cited, exact-identity decisions are retained in the
published configuration and checksum. Keep this input with the PBF to reproduce
that validation run. The moving BBBike URL may contain a newer snapshot later;
checksums detect that change rather than pretending a newer file is identical.

The source PBF and acquisition sidecar record URL, retrieval/source timestamps,
SHA-256 and extract bounds. The processed dataset records the Seattle boundary,
configuration/dependency versions, triage evidence and all artifact checksums.
Load through `places.manifest.json`; do not guess a versioned filename or mix
artifacts from different refreshes. Ordinary startup/reading/tests do not download.

OSM attribution: **© OpenStreetMap contributors**. Data license:
[ODbL 1.0](https://www.openstreetmap.org/copyright), separate from the MIT software
license. Detailed commands, contracts and caveats are in
[the production pipeline documentation](../../docs/place_data_processing.md).
