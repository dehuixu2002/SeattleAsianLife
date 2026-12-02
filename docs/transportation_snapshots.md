# SeattleAsianLife — Transportation Snapshots & Multi-Source Parking Integration

> **Dependency & Status Note:** The baseline GTFS/SDOT snapshot acquisition script (`examples/acquire_transportation.py`) and loader (`src/SeattleAsianLife/transportation_data.py`) are implemented in open [PR #31](https://github.com/dehuixu2002/SeattleAsianLife/pull/31) (`feature/search-accessibility`) pending merge to `main`. Section 3 onward documents the **proposed Architecture V2 offline OSM PBF extraction and SDOT–OSM off-street parking integration** (`feature/offstreet-parking`), pending team approval.

---

## 1. Baseline Transportation Snapshots (PR #31)

Once PR #31 is merged, transportation snapshots are refreshed explicitly from the repository root into gitignored `data/raw/transportation/`:

```bash
python examples/acquire_transportation.py
python examples/acquire_transportation.py --source seattle_bike
python examples/acquire_transportation.py --source osm_bike
```

Each successful refresh writes an immutable, version-specific raw artifact (`<source>.<version>.<ext>`) and then atomically replaces `<source>.manifest.json` (`Path.replace` on the same filesystem), recording `version`, `file`, UTC `retrieved_at`, source URL, attribution, SHA-256 checksum, and validation counts. `load_transportation_snapshot(..., verify_checksum=True)` verifies the SHA-256 checksum before reading.

### GTFS & GIS Validation Policies

- **GTFS `stops.txt` deduplication:** Identical duplicate `stop_id` rows are deduplicated deterministically; conflicting duplicates (differing name, coordinates, `location_type`, or `parent_station`) raise `DataLoadError`; rows missing `stop_id` go to review.
- **Required GIS fields:** `seattle_bike` requires `CURRENT_STATUS`, `seattle_offstreet` requires `FAC_TYPE`, and `seattle_street` requires `PARKING_CATEGORY` (plus `OBJECTID`/`UNITID`). Missing required schema fields raise `DataLoadError`, distinct from valid empty `features: []` or inactive records (`CURRENT_STATUS: "PLANNED"`).
- **Category-level `source_availability`:** `AccessibilitySummary["source_availability"]` aggregates across `transit`, `bicycle_parking`, and `car_parking` (`available` | `empty` | `not_loaded` | `error`). If garages load while street parking fails, `car_parking` still reports `available` or `empty`; sub-source states are surfaced through `/api/v1/data-status` or manifest counts.

### Baseline Live Snapshot Counts (Observed Dec 1, 2026 on PR #31)

| Snapshot | Usable records | Review / Excluded rows |
| --- | ---: | :--- |
| Metro GTFS (`metro_gtfs`) | 6,244 bus stops | 0 |
| Sound Transit GTFS (`sound_transit_gtfs`) | 51 light rail stations | 0 |
| Seattle off-street (`seattle_offstreet`) | 20 garages, 7 surface lots | 672 review (`622` unknown type, `42` zero-stall non-facilities, `8` duplicates) + 1 out-of-service |
| Seattle street (`seattle_street`) | 36,499 curb segments | 89 invalid geometries |
| Seattle bicycle racks (`seattle_bike`) | 3,824 racks | 17 invalid/missing coordinates |

---

## 2. Offline BBBike Seattle OSM Acquisition & Extraction (Proposed V2)

Public Overpass endpoints (`overpass-api.de`, `overpass.kumi.systems`, `overpass.private.coffee`) returned `HTTP 502` or timed out during live verification, and `download.geofabrik.de` timed out under load. To ensure reproducible, zero-Overpass local builds and ordinary CI execution:

- **Primary offline source:** BBBike Seattle PBF extract (`https://download.bbbike.org/osm/bbbike/Seattle/Seattle.osm.pbf`, ~66 MB), cached locally at `data/raw/osm/Seattle.osm.pbf` (excluded via `.gitignore`; **never committed**).
- **Reproducible extraction utility (`feature/offstreet-parking`):**
  1. Reuse `data/raw/osm/Seattle.osm.pbf` when present; support explicit download into `data/raw/osm/` with versioned `.manifest.json` storing source URL, retrieval UTC timestamp, SHA-256 checksum, and verified Seattle bounding box.
  2. Parse `amenity=parking` (plus optional `amenity=parking_entrance` / `building=parking` audit flags) preserving `osm_type`, `osm_id`, centroid + polygon geometry, and tags (`parking`, `access`, `motorcar`, `capacity`, `fee`, `opening_hours`, `name`, `operator`, `addr:*`).
  3. Filter features against a verified Seattle municipal boundary / bounding box so Greater Seattle Metro records outside Seattle (e.g., Redmond/Bothell included in BBBike's rectangular bbox) are cleanly excluded before joining SDOT.
  4. Keep `pyosmium`/`shapely` extraction dependencies optional (`[project.optional-dependencies]` or dedicated script) so core `SeattleAsianLife` installation and offline unit tests remain lightweight.
  5. Coordinate shared reuse of `data/raw/osm/Seattle.osm.pbf` with Wentao's place engineering pipeline (`feature/data-processing`) without altering ownership.

---

## 3. SDOT–OSM Off-Street Parking Feasibility Study & Resolution Rules (Proposed V2)

> **PoC Disclaimer:** Counts below come from an offline exploratory feasibility study run on Dec 1–2, 2026 (`data/raw/osm/Seattle.osm.pbf`, BBBike Nov 28, 2026 extract vs. `seattle_offstreet.geojson`). Treat them as an exploratory engineering baseline, **not** verified production coverage.

### Exploratory Quantitative Baseline

- **SDOT off-street raw breakdown (`700` rows):** `27` classified (`20` garages, `7` surface lots), `1` `OUTOFSERV=Y`, `622` deduplicated candidates lacking `FAC_TYPE` (derived from Seattle business licenses `BUSLIC_ID`/`DEA_*`), `42` zero-capacity non-facilities (e.g., office suites, shuttle licenses), `8` duplicates.
- **Offline OSM extract (`Seattle.osm.pbf`):** `10,417` geolocated `amenity=parking` features (`9,992` ways, `215` nodes, `210` relations). `parking` tag present on 72.1% (`surface` 6,464, `multi-storey` 206, `underground` 124, `street_side` 513, `lane` 111, etc.), while **`access` is unset on 61.3% (6,390)** and **`fee` is unset on 76.2% (7,939)**.
- **Accepted-27 cross-check:** `6` high-confidence matches to OSM agreed `6/6` (`parking_garage` ↔ OSM `multi-storey`), while `16` (including underground mixed-use garages such as `PACIFIC PLACE`, `Convention Center`, `WAC Garage`, and `AMAZON PHASE 1A–4`) were unmatched in `amenity=parking` because building-integrated garages are often mapped only as `amenity=parking_entrance` (`1,226` nodes citywide) or unnamed footprints.
- **Strict PoC resolution on the `622` SDOT unknown candidates:**
  - **57 high-confidence PoC matches** (`33` exact normalized address, `22` polygon containment + operator brand without lot-number conflict, `2` polygon + facility ID) recovering `43 surface`, `12 multi-storey`, `1 rooftop`, `1 underground`, and `20` OSM capacity values (`5` capacity conflicts exceeding `>25%` and `>10` stalls, e.g., `U PARK 53`: SDOT `539` vs. OSM `75`).
  - **218 ambiguous matches** retained for review (`184` polygon containment/20m proximity on unnamed/generic OSM polygons — of which `72` had `contains=True` including `6` tagged `access=private`, proving containment alone is unsafe — plus `19` operator-brand-only proximity, `9` weak name proximity, `4` multi-candidate ties, `2` lot-number conflicts).
  - **347 unmatched SDOT candidates**, many being real commercial lots missing from OSM `amenity=parking`.
- **Unmatched OSM discovery inside SDOT Seattle bounding box:** `3,352` OSM `amenity=parking` inside Seattle bbox → `3,242` off-street candidates → `2,943` unmatched against SDOT candidates, including **`255` tagged `access=yes` or `access=permissive`** (`49` named, e.g., `Northgate Park-and-Ride B/D`, `IBM Building Parking`, `Century Square Garage`, `5th Avenue Garage`, `UW W10/N22/W41`), `596` tagged `access=customers`, and `1,521` with unset `access`.

### Mandatory Conservative Resolution Rules for Production (`feature/offstreet-parking`)

1. **Re-audit all 57 PoC high-confidence matches — especially the 22 `poly_plus_operator_brand` cases:** Operator brand similarity alone (`Diamond Parking`, `U-Park`, `Impark`, `Republic Parking`) caused false cross-lot collisions in initial naive matching (`IMPARK 58` colliding with `Midtown Parking Lot 61`; `U PARK 108` & `U PARK 28` sharing one polygon). Production resolution requires normalized address, specific facility name/lot-number agreement, polygon containment, and conflict-free attributes.
2. **Detect `1:N` / `N:1` collisions & multi-geometry OSM duplicates:** In the PoC, `32` OSM features were matched by `>=2` SDOT rows (`70` SDOT rows total), and large sites sometimes carry overlapping OSM node + way/relation elements. Conflicting matches must be routed to review / `conflict_flagged` rather than auto-merged.
3. **Preserve classification & access separation (`offstreet_parking_unknown`):** Never default unknown SDOT or OSM lots to `car_parking_lot` (`surface`), and never infer `public` access from missing OSM `access`, business license status, or static stall counts.

---

## 4. Manual Validation Samples (UW, U-District, Chinatown–ID)

Authoritative university, municipal, and operator checks confirm why access, pricing, and conflict provenance must remain explicit:

| Area | Facility / Sample | Verification Source | Observed Finding & Modeling Implication |
| --- | --- | --- | --- |
| **UW Campus** | `Central Plaza Garage` & `Padelford Garage` | UW Transportation Self-Serve | Absent from SDOT; weekday `$5/hr` (`$21.50` daily max), evening/Sat `$7`–`$14`, free off-hours. Demonstrates municipal dataset gap on campus visitor garages. |
| **U-District** | `University Book Store Parking` (`4315 15th Ave NE`, `95` stalls) | SDOT `OBJECTID 268104` + U Book Store | Unmatched in OSM `amenity=parking`, verified public lot (`30 min` free; `2 hrs` free w/ `$5` purchase; `<1h $5` to `5+h $35`, off-hours `$5`). Supports retaining valid unclassified SDOT lots with unverified flag. |
| **U-District** | `U Park 43` (`4259 Roosevelt Way NE`) | SDOT vs. OSM `way/1289748774` | Exact address match caught SDOT zip typo (`98015` vs. `98105`), confirming `surface`, `access=yes`, `fee=yes`. |
| **U-District** | `Diamond WX33`, `Lot 3B Manor`, `Diamond WU51` | SDOT vs. OSM containment check | SDOT points sit inside OSM polygons tagged `access=private`; must stay excluded from public parking recommendations unless verified otherwise. |
| **Chinatown–ID** | `Diamond Parking A398` (`611 S Lane St`, `24` stalls) | SDOT + Diamond Parking + OSM `way/27182913` | Confirmed active commercial `surface` lot (`access=yes`, `fee=yes`). |
| **Chinatown–ID** | `U Park 53` (`425 S Washington St`) | SDOT vs. OSM `way/27183156` | Exact address match (`U-Park System #053`) reveals `539` (SDOT) vs. `75` (OSM) stall conflict → must flag conflict with provenance. |
| **Chinatown–ID** | `Intl Dist Merchants 27` (`616 6th Ave S`) | SDOT + PermitPoint `A728` + OSM `way/27183172` | Tagged `access=customers, fee=yes` (`Merchants Parking`); must render as restricted/customer parking, never unrestricted public parking. |

---

## 5. Licensing, Attribution & Redistribution Guardrails

- **Code vs. Data Licenses:** The project's MIT license applies strictly to repository software (`src/`, `frontend/`, `tests/`), **never** overriding upstream data licenses.
- **OpenStreetMap (ODbL 1.0):** Requires visible attribution `© OpenStreetMap contributors`. Keeping raw BBBike OSM snapshots and raw SDOT GeoJSON snapshots separated with field-level provenance avoids creating an accidental ODbL Derivative Database when mixing proprietary/commercial feeds or redistributing combined raw datasets.
- **City of Seattle / SDOT & GTFS Providers:** Display required King County Metro permission text, Sound Transit terms compliance, and City of Seattle Open Data attribution with snapshot timestamps. Never commit `data/raw/` datasets to Git.
