# Frontend Handoff Guide (`feature/web-foundation` -> `feature/ui`)

This guide explains how **Johnson Zhang (`xinyz62`)** can build UI components immediately on `feature/ui` using the shared React + TypeScript + Vite foundation established for [Issue #35](https://github.com/dehuixu2002/SeattleAsianLife/issues/35), without waiting for the FastAPI backend (`feature/api`) or place pipeline (`PR #33` / `PR #34`).

---

## 1. Local Startup (Node.js 22 LTS)

Recommended Node version is recorded in `frontend/.nvmrc` (`22`).

```bash
cd frontend
npm ci
cp .env.example .env   # optional; defaults cleanly to VITE_USE_MOCK_API=true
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

- **Default Mock Mode (`VITE_USE_MOCK_API=true`):** `createPlacesApiClient()` instantiates `MockPlacesApiClient` backed by `frontend/src/mocks/data.ts` (`SYNTHETIC_*` datasets derived from `tests/fixtures/` plus V2 fixtures).
- **Live HTTP Mode (`VITE_USE_MOCK_API=false`, `VITE_API_BASE_URL=http://127.0.0.1:8000`):** Switches to `HttpPlacesApiClient` calling `/api/v1/places`, `/places/{place_id}`, `/places/{place_id}/inspections`, `/places/{place_id}/accessibility`, `/health`, and `/data-status`.
- **Cross-PR Dependency (`cuisine` tokens):** Real OSM data preserves semicolon-separated tags (e.g., `"chinese;noodles"`). Token-based filtering is already implemented in `MockPlacesApiClient`; live Python filtering depends on open [PR #34](https://github.com/dehuixu2002/SeattleAsianLife/pull/34) (`fix/cuisine-search`).

---

## 3. Directory Ownership Boundaries

To avoid merge conflicts between `feature/ui` and `feature/frontend-core` / `feature/api`:

| Directory / File | Owner | Notes for `feature/ui` |
| --- | --- | --- |
| `frontend/src/types/` | David Xu (`dehuixu2002`) | Consume exported contracts; request changes before editing |
| `frontend/src/api/`, `mocks/`, `hooks/` | David Xu (`dehuixu2002`) | Do not bypass `PlacesApiClient` or compute distances in UI components |
| `frontend/src/components/{common,search,results}/`, `App.tsx`, `main.tsx` | David Xu (`dehuixu2002`) | Foundation shell and search/result orchestration |
| `frontend/src/components/map/` | **Johnson Zhang (`xinyz62`)** | Replace `MapViewPlaceholder.tsx` with React Leaflet map layers |
| `frontend/src/components/details/` | **Johnson Zhang (`xinyz62`)** | Replace `PlaceDetailPlaceholder.tsx` with full detail cards & missing-field badges |
| `frontend/src/components/inspections/` | **Johnson Zhang (`xinyz62`)** | Replace `InspectionHistoryPlaceholder.tsx` |
| `frontend/src/components/accessibility/` | **Johnson Zhang (`xinyz62`)** | Replace `AccessibilitySummaryPlaceholder.tsx` |
| `frontend/src/components/parking/` | **Johnson Zhang (`xinyz62`)** | Replace `ParkingControlsPlaceholder.tsx` |

*(Wait to keep the placeholder exported symbol names or update `App.tsx` cleanly during integration coordination with David.)*

---

## 4. Shared Props, Disclaimers & Edge Cases to Render

Typed component contracts live in `frontend/src/types/components.ts`:

- **Shared selection & toggles:**
  - `selectedPlaceId: string | null` + `onSelectPlace(placeId)`
  - `selectedFacilityId: string | null` + `onSelectFacility(facilityId)`
  - `parkingVisibility: { showTransitAndBike, showPublicPermissive, showRestrictedCustomer, showUnverified }` — keep `showUnverified: false` by default.
- **Mandatory user-facing notices (exported from `frontend/src/types/common.ts`):**
  - `INSPECTION_DISCLAIMER` on all food inspection views (plus distinct styling for `"uncertain"` and `"unavailable"` match states).
  - `DISTANCE_CAVEAT` whenever displaying straight-line distances (`distance_m` -> `km` via `METERS_PER_KM` or `mi` via `METERS_PER_MILE`).
  - Render explicit partial-availability warnings using `accessibility.source_availability` (`available` | `empty` | `not_loaded` | `error`, e.g., fixture `sal_syn_mikes_001`).
  - Never display static `capacity` as real-time open spots or `parking_rate: null` / `pricing_status: "unknown"` as `"Free"`.
  - Exercise nullable coordinate handling via fixture `sal_osm_node_900004` (`latitude: null, longitude: null`, `status: "invalid_coordinates"`).
