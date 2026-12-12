---
name: seattle-asian-life
description: Search curated Seattle Asian places, King County food safety inspections, and transit/bike/Parking V2 accessibility via the SeattleAsianLife MCP server while respecting verified dataset limits.
---

# SeattleAsianLife Discovery Skill

Use this workflow when answering Seattle restaurant, cafe, grocery, transit, cycling, parking, or food-safety queries through the `seattle-asian-life` MCP server (`.venv/bin/python -m SeattleAsianLife.mcp_server`).

## Local Snapshot Reality (Do Not Extrapolate Beyond What Exists)

Before filtering or making claims, know what the processed snapshots actually contain (call `get_dataset_coverage_summary` to confirm live counts):
- **Places** (`716` OSM rows in `places.manifest.json`): `latitude`/`longitude` populated cleanly; `cuisine` (`696/716`) and `opening_hours` (`546/716`) available; **`price` is currently `0/716` populated** in the OSM snapshot, so passing `max_price` removes unpriced rows unless relaxed.
- **Food safety** (`inspections_clean.csv` + `matches.csv`): matched by `match_status` (`confirmed`, `uncertain`, `unmatched`). Always quote `match_status` and the mandatory disclaimer — never guarantee current safety.
- **Accessibility** (`facilities_v2.csv`, `50,544` rows): `bus_stop`, `light_rail_station`, `bicycle_rack`, and Parking V2 (`car_parking_lot`, `parking_garage`, `street_parking`, `offstreet_parking_unknown`).

## Required Tool Execution Workflow

1. **Search hard constraints first**: Call `search_seattle_places` with canonical lowercase cuisine (`sushi`, `bubble_tea`, `chinese`, `thai`, `vietnamese`, `ramen`, `dim_sum` or keyword `"dim sum"`), `origin_id` (`uw-red-square`, `uw-allen`, `uw-odegaard`, `uw-hub`) or coordinates, and `max_distance_m <= 50000`.
2. **Enrich top candidates only on demand**: Only when the user asks about bike/transit/parking or food hygiene, call `check_place_accessibility` (respecting `radius_m <= 5000` and Parking V2 rules) or `get_place_food_safety` on **at most the top 3 candidates**.
3. **Never silently alter zero-result queries**: If `total_count == 0`, report why (for example `places_with_price == 0`, or `"dim_sum"` tagged under `chinese` + `"dim sum"` name) and propose explicit single-field relaxations (remove `max_price`, widen `max_distance_m`, broaden cuisine) for confirmation.
4. **Distinguish verified vs unknown vs source failures**: Report `source_availability` gaps explicitly (`not_loaded`, `error`) and keep unverified/legacy parking opt-in (`include_unverified_parking=false` by default).
5. **State non-verifiable constraints clearly**: Straight-line geographic distance in meters only (no walking/driving travel minutes); static parking inventory only (no live free-spot guarantees).
