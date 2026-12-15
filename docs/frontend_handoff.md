# Frontend Handoff Guide (`feature/web-foundation` -> `feature/ui`)

This guide explains how **Johnson Zhang (`xinyz62`)** can build UI components immediately on `feature/ui` using the shared React + TypeScript + Vite foundation established for [Issue #35](https://github.com/dehuixu2002/SeattleAsianLife/issues/35), without waiting for the FastAPI backend (`feature/api`) or place pipeline (`PR #33` / `PR #34`).

---

## 1. Local Startup (Node.js 22 LTS)

Use Node 22.12 or later in the Node 22 series. Vite 8.4.1 and its React plugin require at least 22.12 on this series. Use `nvm use` to select the same version as CI (22.23.5).

```bash
cd frontend
nvm use
npm ci
cp .env.example .env.local  # optional
npm run dev
```

Required checks (identical to `.github/workflows/frontend.yaml`):

```bash
cd frontend
npm run typecheck
npm run lint
npm test
npm run build
```

---

## 2. Environment Modes & Synthetic Fixtures

Mock mode is the default. It runs from `src/mocks/data.ts` without a backend and displays the synthetic-data banner. The fixtures cover independent snapshot failures, an unavailable accessibility summary, and unknown parking fields.

Set `VITE_USE_MOCK_API=false` to use HTTP. Every request appends its endpoint under `/api/v1`.

| `VITE_API_BASE_URL` | Example request for place search |
| --- | --- |
| Unset | `http://127.0.0.1:8000/api/v1/places` |
| Empty, `/`, `/api`, or `/api/v1/` | `/api/v1/places` through the current origin |
| `https://backend.example.org` or `https://backend.example.org/api/v1/` | `https://backend.example.org/api/v1/places` |
| `/gateway` | `/gateway/api/v1/places` when the deployment serves that mount |

Vite proxies `/api` to `http://127.0.0.1:8000` in development (`server.proxy`), and `vite preview` inherits `server.proxy` as its default `preview.proxy` in Vite `8.4.1` for local production-bundle previews. For actual static production hosting (Nginx, CDN, or standalone static server without Vite), configure a compatible reverse proxy under `/api/v1` or set an explicit `VITE_API_BASE_URL` origin at build time. Direct requests to another origin need backend CORS. Use an HTTP(S) origin or a slash-prefixed mount, optionally ending with one `/api` or `/api/v1` and trailing slashes. Use a mount without a reserved API suffix or duplicate API segments. Query strings, fragments, credentials, scheme-relative URLs, and paths without a leading slash are unsupported. Git ignores frontend local environment files and tracks `.env.example`. Values in `VITE_` variables ship to the browser, so keep credentials in server-side configuration.

Mock cuisine filters accept a single normalized token in a semicolon-separated tag. They use NFKC, trimmed/collapsed whitespace and JavaScript lowercase. The Python change in PR #34 uses Unicode casefolding, so uncommon casefold expansions can differ. Mock keyword matching checks fields independently and includes city. Search preserves fixture order without an origin and stable fixture order for equal-distance records. Mock facility distances come from synthetic fixtures. Compare distances before rounding. The Python core can return an `invalid_origin` or `error` result; invalid REST queries instead use HTTP 422. Live multi-valued cuisine filtering depends on the Python change. [PR #34](https://github.com/dehuixu2002/SeattleAsianLife/pull/34)

---

## 3. Directory Ownership Boundaries

To avoid merge conflicts between `feature/ui` and `feature/frontend-core` / `feature/api`:

| Directory / File | Owner | Notes for `feature/ui` |
| --- | --- | --- |
| `frontend/src/types/` | David Xu (`dehuixu2002`) | Consume exported contracts; request changes before editing |
| `frontend/src/api/`, `mocks/`, `hooks/` | David Xu (`dehuixu2002`) | Do not bypass `PlacesApiClient` or compute distances in UI components |
| `frontend/src/components/{common,search,results}/`, `App.tsx`, `main.tsx` | David Xu (`dehuixu2002`) | Foundation shell and search/result orchestration |
| `frontend/src/components/map/` | **Johnson Zhang (`xinyz62`)** | React Leaflet map, origin selection and facility layers |
| `frontend/src/components/details/` | **Johnson Zhang (`xinyz62`)** | Place metadata and directions |
| `frontend/src/components/inspections/` | **Johnson Zhang (`xinyz62`)** | Inspection history, match status and violations |
| `frontend/src/components/accessibility/` | **Johnson Zhang (`xinyz62`)** | Nearby facilities and source availability |
| `frontend/src/components/parking/` | **Johnson Zhang (`xinyz62`)** | Parking groups and selected facility provenance |

## 4. Component interfaces and selection

Consume the props from `frontend/src/types/components.ts`. The shell owns requests, selection, and layer state.

| Panel | Inputs and interactions |
| --- | --- |
| Map | `searchResult`, `selectedPlace`, `selectedPlaceId`, `selectedFacilityId`, `radiusM`, `originCoords`, `visibleFacilities`, `onSelectPlace`, `onSelectFacility`, `onSelectOrigin` |
| Place details | `selectedPlaceId`, `detailState: AsyncState<PlaceDetailSummary>`, `onRetry` |
| Inspection history | `selectedPlaceId`, `inspectionState: AsyncState<InspectionHistoryResult>`, `onRetry` |
| Accessibility | `selectedPlaceId`, `accessibilityState: AsyncState<AccessibilitySummary>`, `visibleFacilities`, `selectedFacilityId`, `parkingVisibility`, `onSelectFacility`, `onReload` |
| Parking controls | `visibleFacilities`, `selectedFacilityId`, `parkingVisibility`, `onParkingVisibilityChange`, `onSelectFacility` |

- `usePlaceDetail` starts the detail and inspection requests independently. `usePlaceAccessibility` starts its own request when the selected place, travel mode, radius, or either parking request flag changes. Changes to `showTransitAndBike` and `showPublicPermissive` are local display changes. `showRestrictedCustomer` and `showUnverified` also control the corresponding `include_*` query flags. Defaults include restricted parking and hide unverified parking.
- Use `visibleFacilities.transit`, `.bicycleParking`, and `.carParking` for markers, lists, visible counts, and selection. Use `accessibilityState.data?.source_availability` for API category availability. The API counts describe the query results before local layers are hidden. Per-dataset status is separate and comes from `/api/v1/data-status`.
- Both selection callbacks accept an ID or `null`. A new place clears the facility. Pagination preserves the selected place and detail. A new search that excludes the selected place from its returned results clears both selections. Refreshing search shows the previous results with a loading label. On failure, the selected place remains open for reference or retry. Reset clears both selections and restores default filters.
- When accessibility refreshes, the facility selection is restored if that facility is still visible after the response. Otherwise it is cleared. Callbacks ignore facility IDs outside the current visible collection. Cleanup aborts old requests. A slow inspection request does not block the map or details.
- Show successful accessibility outcomes such as `empty`, `invalid_coordinates`, and `unavailable` separately. For category metadata, `empty` can mean a loaded source was skipped for the mode. Keep `not_loaded` and `error` distinct. For example, `sal_syn_mikes_001` has nearby garage data and missing bicycle data, and `sal_osm_node_900006` has an unavailable transportation snapshot.
- Show the inspection disclaimer on food-safety views. An unavailable or uncertain match conveys uncertainty about the records. Show the distance caveat wherever the UI displays straight-line distance. Unknown parking rates and access stay unknown, restricted or opted-in unverified records need a visible label, and capacity describes static snapshot stalls. Never use it as a count of vacant spaces.

## 5. REST boundary and planned metadata

The cuisine field accepts one free-text token. The search form dispatches `dim_sum` for `Dim sum` and case or spacing variants, while keeping the typed text visible. The Python search and the HTTP contract use complete tokens. A delimited query is still a single string, and category, budget, and other filters combine with it.

The search request has no travel mode. Search and accessibility filter controls keep draft numeric text separate from committed request state (`max_price >= 0` and finite; `radius_m` validated within `0..5000` meters and debounced by 250 ms) so invalid intermediate keystrokes never issue rejected requests or clear previously valid accessibility data. Detail may include a nullable legacy `accessibility_summary`; drive dynamic UI from `/accessibility`. The REST inspection history may include a nullable `latest_inspection`; the existing Python history model can omit it. Runtime HTTP validation (`frontend/src/api/responseValidation.ts`) accepts explicit JSON `null` values on optional nullable fields emitted by Pydantic (`SearchResult.origin`, `distance_caveat`, `message`, `returned_count`/`limit`/`offset`; `AccessibilitySummary.message`, `source_availability`; `CategoryAvailability.message`; `InspectionSummary`/`InspectionHistoryResult.message`, `error_detail`, `establishment_id`), while still rejecting invalid field types or missing required fields.

`/health` carries `package_version` and `api_version`. Data status lists individual datasets, including distinct Seattle street and off-street sources, with optional retrieval time, license, and attribution. Accessibility categories are `transit`, `bicycle_parking`, and `car_parking`; `bicycle_rack` is a facility type. Parking V2 types carry optional SDOT/OSM provenance, source timestamps, and field conflicts. The parking conflict payload is kept opaque until the backend and parking workstreams agree on its field-level encoding.

**Legacy parking compatibility boundary:** Current Python transportation modules (`accessibility.py`, `transportation_data.py`) return legacy `car_parking_lot`, `parking_garage`, and `street_parking` records without Parking V2 `access_status` or `verification_status` fields. The frontend (`parkingPolicy.ts`) conservatively classifies facilities missing `access_status` (`null`/`undefined`/`"unknown"`) or `verification_status` as `"unverified"` and hides them until the user opts in (`showUnverified`), while always excluding `"private"` and `"prohibited"` access. In future `feature/api` (`TASK-API-01`), the backend adapter must populate evidence-based `access_status`, `verification_status`, `pricing_status`, and provenance where supported by upstream SDOT/OSM attributes, keep unsupported attributes `unknown`/`unverified`, and never mark street parking, garages, or lots as unrestricted `public` merely for appearing in an upstream dataset. Meaningful default public-parking coverage in HTTP mode depends on this backend adapter and Parking V2 (`TASK-PARK-01`/`02`).

For `TASK-API-02`, test raw legacy records with absent or null eligibility, source-supported public and restricted records, and private/prohibited records against both parking query flags. A facility type, static capacity, or published rate alone leaves public access unknown.

The HTTP client checks runtime JSON shapes at all six endpoints. Isolated headless Chrome and Vitest controlled HTTP tests verified the frontend HTTP boundary (proxied and absolute base URLs) against a temporary server, while real FastAPI backend integration awaits `feature/api` and user-attached desktop Chrome DevTools verification remains optional.

## 6. Leaflet integration

The React explorer has an offline-data browser regression. In one shell, start it in Mock mode.

```sh
cd frontend
VITE_USE_MOCK_API=true npm run dev -- --host 127.0.0.1 --port 5178
```

From the repo root in another shell, with the dev and browser Python extras and Chromium installed, run the regression.

```sh
SEATTLEASIANLIFE_MOCK_UI_URL=http://127.0.0.1:5178 python -m pytest tests/browser/test_react_explorer.py
```

The checks block external tiles and exercise origin selection, keyboard markers, parking visibility, and mobile panels at 320 and 390 pixels. The default explorer shows destinations. Select a place and choose **Getting there** to reveal nearby pins and **Map options**. The live visitor page omits diagnostic status. For development, use `/api/v1/data-status` directly.

The entry point imports `leaflet/dist/leaflet.css`. Give `MapContainer` an explicit responsive height and call `invalidateSize()` after changing the size or revealing a hidden map. Preserve visible linked OpenStreetMap attribution when using its data or tiles. For the OSM community tile server use its HTTPS tile URL, allow the browser to send a referrer, respect cache headers, and avoid prefetch and bulk/offline downloads. Choose a tile provider whose usage terms suit the deployment. [Leaflet map reference](https://leafletjs.com/reference-1.9.4.html#map-invalidatesize) · [OpenStreetMap tile policy](https://operations.osmfoundation.org/policies/tiles/) · [OpenStreetMap attribution](https://www.openstreetmap.org/copyright)
