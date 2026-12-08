# Production place validation evidence

Validation date: December 3, 2026 (America/Los_Angeles).
This report describes an actual local OSM extraction, not synthetic production data
or a claim that every accepted venue was independently verified.

## Input and reproducibility

- Source: [BBBike Seattle PBF](https://download.bbbike.org/osm/bbbike/Seattle/Seattle.osm.pbf).
- Actual complete download: **69,708,191 bytes**. The first transfer timed out;
  the transfer was resumed and the complete PBF was subsequently parsed twice.
- PBF header source timestamp: **2026-11-28T00:00:00Z**.
- Actual retrieval completion: **2026-12-03T21:47:21.224025+00:00**.
- PBF SHA-256: `c465b5537e41a59fd72a965de5f9fce9350798953bee533c983eedae489005f7`.
- Environment: Python 3.10.12, osmium 4.3.2, Shapely 2.1.2, Pandas 2.3.3.
- Two explicit local curation decisions were used: Uwajimaya Seattle, supported by
  its [official Asian specialty store page](https://www.uwajimaya.com/visit/seattle/),
  and Wing Luke Museum, supported by its [official cultural program page](https://www.wingluke.org/).
  The decisions are keyed by source ID with expected-name checks, reasons, URLs
  and checked date. Inputs remain in gitignored `data/curation/places.json`; the
  exact supplied decisions are also retained in published configuration metadata.
- Curation input SHA-256: `1d47a1b20a9470054aeb4e155c7563d8e3acd160483bf8266cb25612e00722fd`.

Two full PBF extraction/processing runs produced identical clean, review and
candidate-audit bytes despite different publication versions/timestamps:

| Artifact | SHA-256 |
| --- | --- |
| Clean CSV | `75365343c4b728cc6d9c96e2b6295e229f54efc04f3552f0c2b38bc43dd03c15` |
| Review CSV | `adc3b085f60881f5f167fa61893e754398b11b45a21073e0b57205a2c94ac4f8` |
| Candidate audit JSON | `46b23f5f008505c0235aff86ccfe0f5b763253506393e2edd76d5f2a364e6012` |

Retain the PBF and curation locally to reproduce these results. A moving download
URL does not guarantee historical availability; `--expected-sha256` detects a
changed upstream snapshot. Metadata records configuration/dependency versions,
source time, acquisition time and extraction time separately. Missing original
retrieval time for a supplied unmanifested copy is explicitly unknown.

## Dataset results

| Metric | Previous committed demonstration | New production-oriented local run |
| --- | ---: | ---: |
| Raw candidates | 4 | 8,843 |
| Accepted destinations | 3 | 718 |
| Rejected candidates | 1 | 5,345 |
| Uncertain candidates retained for review | 0 | 2,780 |
| Restaurants | 1 | 606 |
| Cafes / bakeries / desserts | 0 | 86 |
| Groceries | 1 | 5 |
| Cultural destinations | 1 | 21 |
| UW vicinity | 0 | 88 |
| CID diagnostic area | 3 | 92 |

The two columns use different source coverage and are not an accuracy benchmark.
The old three venues were hand-selected; the new output uses declared source-tag
and curated evidence rules. Acceptance is not a guarantee of current operation,
Asian ownership or independent verification. Grocery coverage remains conservative:
many plausible markets with insufficient evidence stay in the review dataset.

Raw candidates contain **5,460 nodes, 3,323 ways and 60 relations**. Geometry methods
are 5,460 original points, 3,381 polygon interior representative points and 2 open
way midpoints. There were **0 source/address duplicates and 0 identity conflicts**
in this particular extract; synthetic regression tests explicitly exercise both.

| Missing field | Raw count / 8,843 | Accepted count / 718 | Accepted rate |
| --- | ---: | ---: | ---: |
| Numeric price | 8,843 | 718 | 100% |
| Address | 2,585 | 42 | 5.85% |
| Cuisine | 4,334 | 22 | 3.06% |
| Latitude or longitude | 0 | 0 | 0% |
| City | 2,949 | 59 | 8.22% |

A missing city is not fabricated from a restaurant name or a rectangular box.
Original OSM address/unit/direction tags remain in the raw audit artifact for
Evan's matching work. Generic address normalization does not expand abbreviations
or resolve chains/shared addresses. Prices remain nullable: a numeric budget
filter returns no confirmed price matches for this dataset.

## Geographic findings

- BBBike extract bounds: west/south/east/north
  `[-122.462, 47.394, -122.005, 47.831]`; these include surrounding municipalities.
- The actual OSM Seattle administrative area is **relation 237385**, admin level 8,
  extracted from the same PBF. Its geometry bounds are
  `[-122.459696, 47.4810022, -122.224433, 47.7341503]`.
- Boundary geometry/configuration SHA-256:
  `2dd89fc22c634785e5d2fc5a55b37de75afa9a9c95541b91e2b0e71fdd5c23c1`.
- **4,611** raw candidates lie outside the city polygon and are excluded. None
  of the accepted records are outside it. The earlier rectangle contains 4,577
  candidates, including **345 outside the actual city polygon**. In this sample,
  no in-city candidate lies outside the old rectangle. No surrounding-area
  exception was introduced.
- Invalid/missing WGS84 coordinates in this actual extract: **0**. Synthetic
  tests reject `(0, 0)`, missing negative longitude signs, missing coordinates,
  out-of-range coordinates and outside-polygon points; polygon edges are included.
- UW diagnostic coverage is a **2,000 m straight-line radius** from Red Square
  `(47.6559, -122.3095)`: 65 restaurants, 20 cafes, 2 cultural venues and 1 grocery.
- CID diagnostic coverage uses the explicitly recorded rectangle
  `[-122.335, 47.587, -122.312, 47.606]`: 75 restaurants, 12 cafes, 4 cultural venues
  and 1 grocery. This is a diagnostic window, not an official neighborhood boundary.

## Classification findings

| Diagnostic example | Actual outcome | Recorded evidence / limitation |
| --- | --- | --- |
| Boba Up | Accepted | `cuisine=boba` |
| Homestyle Dim Sum | Accepted | `cuisine=cantonese` |
| Atulea, Greenwood | Accepted | `cuisine=matcha;tea`, both tokens retained |
| Atulea, Capitol Hill | Uncertain | Only `tea;coffee`; the similar name is not proof |
| Anh Ơi Bake Shop | Accepted as cafe/bakery | `cuisine=vietnamese` and bakery category |
| Uwajimaya Seattle | Accepted as grocery | Exact-object cited curation; no invented cuisine |
| Wing Luke Museum | Accepted as cultural | Exact-object cited curation; no invented cuisine |
| Ordinary Starbucks | None accepted | 52 in-city candidates: 50 explicitly rejected, 2 uncertain |

Review reasons in this run: 4,611 outside city; 807 ambiguous cuisines; 1,964 missing
Asian evidence; 631 explicit unrelated cuisines; 101 unrelated-chain exclusions;
9 restricted-access candidates; 2 missing required names. These sum to 8,125 review
rows, partitioned into 5,345 rejected and 2,780 uncertain. All retain source identity,
classification reason, geographic outcome and supporting source tags.

## Public interface and review validation

- `PLACES_COLUMNS`, nullable dtypes, source IDs and public helper signatures remain
  compatible. Multi-valued cuisine is a single nullable string with canonical
  semicolons; commas are normalized before publication and secondary tags survive.
- The existing public search interface returns all 718 records without filters;
  the UW radius search returns 88 and a known-price budget query returns 0.
- At the time of this validation, main's old exact-string cuisine implementation
  returns 47 `sushi` results; complete-token matching should return 67. David's
  PR #34 implementation at `15408ba` returns all 67 against the real output. Its
  13 search tests passed in an isolated checkout, and a non-approval review comment
  was posted. This branch does not alter David's search code. Sync main after #34
  is merged; until then the missing 20 matches are a recorded upstream dependency.
- Accessibility responses were exercised for every accepted place using the
  existing **synthetic facility fixture**: 112 `available`, 606 `empty`; all results
  serialized with strict JSON. This validates interface compatibility, not actual
  citywide transit/parking coverage or live vacancy.
- All five inline PR #33 findings are addressed by regression coverage: injected
  artifact/manifest publication failures retain the previous whole dataset;
  JSON booleans remain invalid across all text fields; checksums and original
  retrieval times survive loading; duplicate resolution is deterministic and
  quarantines significant conflicts; integer overflow raises chained DataLoadError.

Local verification on Python 3.10.12, 3.12.16 and 3.13.18: **270 tests passed on
each**, **93% total coverage**, Ruff passed, package build/install with
`--no-deps --no-build-isolation` passed, and `git diff --check` passed. Tests use
synthetic inputs only, with no skips/xfails/network data acquisition. CI now
installs the optional OSM extra so the generated-PBF tests run in every matrix job.
For remote status of the exact pushed commit, consult [PR #33 checks](https://github.com/dehuixu2002/SeattleAsianLife/pull/33/checks).

Remaining coordination: David owns PR #34 and downstream parking reuse; Evan owns
inspection matching, abbreviation/chain/shared-address resolution; the reviewer
owns approval of the five fixes. PR #33 remains open for review and is not merged
or self-approved. OSM data uses ODbL 1.0 with **© OpenStreetMap contributors**;
MIT applies to software. Raw/processed production data and curation remain ignored,
and the old real snapshots were removed through a normal commit, not history rewrite.
