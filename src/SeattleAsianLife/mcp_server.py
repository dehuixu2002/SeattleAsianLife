"""Lightweight MCP (JSON-RPC 2.0 stdio) server exposing verified SeattleAsianLife data."""

from __future__ import annotations

import json
import sys
from typing import Any, TextIO

from SeattleAsianLife import __version__
from SeattleAsianLife.ai_search import UW_ORIGIN_COORDS, canonicalize_cuisine
from SeattleAsianLife.api.accessibility_service import compute_place_accessibility
from SeattleAsianLife.api.dependencies import SnapshotStore, load_snapshots
from SeattleAsianLife.data_processing import _ASIAN_CUISINES
from SeattleAsianLife.models import (
    DISTANCE_CAVEAT,
    DISTANCE_UNIT,
    INSPECTION_DISCLAIMER,
    PLACE_CATEGORIES,
    TRANSPORTATION_MODES,
)
from SeattleAsianLife.search import search_places

PROTOCOL_VERSION = "2024-11-05"
TAXONOMY_RESOURCE_URI = "sal://schema/taxonomy"


def _tool_definitions() -> list[dict[str, Any]]:
    return [
        {
            "name": "search_seattle_places",
            "description": (
                "Search curated Asian restaurants, cafes, grocers, and cultural places in Seattle. "
                "Supports canonical cuisine tokens (normalized across Chinese/English aliases), "
                "UW origin presets or coordinates, and max straight-line distance in meters."
            ),
            "inputSchema": {
                "type": "object",
                "properties": {
                    "keyword": {"type": "string"},
                    "category": {"type": "string", "enum": list(PLACE_CATEGORIES)},
                    "cuisine": {"type": "string"},
                    "max_price": {"type": "number", "minimum": 0},
                    "origin_id": {
                        "type": "string",
                        "enum": list(UW_ORIGIN_COORDS.keys()),
                    },
                    "origin_lat": {"type": "number", "minimum": -90, "maximum": 90},
                    "origin_lon": {"type": "number", "minimum": -180, "maximum": 180},
                    "max_distance_m": {"type": "number", "minimum": 0, "maximum": 50_000},
                    "limit": {"type": "integer", "minimum": 1, "maximum": 50, "default": 10},
                },
                "additionalProperties": False,
            },
        },
        {
            "name": "get_place_food_safety",
            "description": (
                "Return King County latest food safety inspection record and match confidence "
                "(confirmed, uncertain, unmatched) for a place_id."
            ),
            "inputSchema": {
                "type": "object",
                "properties": {
                    "place_id": {"type": "string", "minLength": 1},
                },
                "required": ["place_id"],
                "additionalProperties": False,
            },
        },
        {
            "name": "check_place_accessibility",
            "description": (
                "Check nearby transit stops, bicycle racks, and Parking V2-filtered car parking "
                "within radius_m meters (max 5000 m) of a place_id."
            ),
            "inputSchema": {
                "type": "object",
                "properties": {
                    "place_id": {"type": "string", "minLength": 1},
                    "mode": {"type": "string", "enum": list(TRANSPORTATION_MODES)},
                    "radius_m": {
                        "type": "number",
                        "minimum": 0,
                        "maximum": 5_000,
                        "default": 500,
                    },
                    "include_restricted_parking": {"type": "boolean", "default": True},
                    "include_street_parking": {"type": "boolean", "default": False},
                    "include_unverified_parking": {"type": "boolean", "default": False},
                },
                "required": ["place_id"],
                "additionalProperties": False,
            },
        },
        {
            "name": "get_dataset_coverage_summary",
            "description": (
                "Inspect loaded SeattleAsianLife snapshot row counts, non-null field coverage "
                "(such as price and opening_hours), and parking/inspection caveats."
            ),
            "inputSchema": {
                "type": "object",
                "properties": {},
                "additionalProperties": False,
            },
        },
    ]


def _lookup_place_or_error(store: SnapshotStore, place_id: str) -> dict[str, Any]:
    if store.places is None:
        raise ValueError("Places snapshot is unavailable.")
    subset = store.places.loc[store.places["place_id"].eq(place_id).fillna(False)]
    result = search_places(subset)
    if not result["places"]:
        raise ValueError(f"Place '{place_id}' was not found.")
    return dict(result["places"][0])


class SeattleAsianLifeMcpServer:
    """In-process MCP JSON-RPC 2.0 handler bound to a `SnapshotStore`."""

    def __init__(self, store: SnapshotStore):
        self.store = store

    def call_tool(self, name: str, arguments: dict[str, Any] | None = None) -> dict[str, Any]:
        """Dispatch one MCP tool call against the loaded `SnapshotStore`.

        Args:
            name: Registered tool name (`search_seattle_places`, `get_place_food_safety`, etc.).
            arguments: Optional JSON object containing tool parameters.

        Returns:
            JSON-serializable dict representing tool output.

        Raises:
            KeyError: When `name` does not match a known MCP tool.
            ValueError: When input arguments are invalid or snapshots are missing.
        """
        args = arguments or {}
        if name == "get_dataset_coverage_summary":
            return self._dataset_summary()
        if name == "search_seattle_places":
            return self._search_places(args)
        if name == "get_place_food_safety":
            return self._food_safety(args)
        if name == "check_place_accessibility":
            return self._accessibility(args)
        raise KeyError(f"Unknown tool: {name}")

    def _dataset_summary(self) -> dict[str, Any]:
        places = self.store.places
        facilities = self.store.facilities
        places_count = int(len(places)) if places is not None else 0
        price_count = (
            int(places["price"].notna().sum())
            if (places is not None and "price" in places.columns)
            else 0
        )
        hours_count = (
            int(places["opening_hours"].notna().sum())
            if (places is not None and "opening_hours" in places.columns)
            else 0
        )
        top_cuisines: dict[str, int] = {}
        if places is not None and "cuisine" in places.columns:
            vc = (
                places["cuisine"]
                .dropna()
                .astype(str)
                .str.split(";")
                .explode()
                .str.strip()
                .value_counts()
                .head(15)
            )
            top_cuisines = {str(k): int(v) for k, v in vc.items() if str(k)}

        facility_counts: dict[str, int] = {}
        if facilities is not None and "facility_type" in facilities.columns:
            vc_f = facilities["facility_type"].dropna().astype(str).value_counts()
            facility_counts = {str(k): int(v) for k, v in vc_f.items()}

        return {
            "places_total": places_count,
            "places_with_price": price_count,
            "places_with_opening_hours": hours_count,
            "top_cuisines": top_cuisines,
            "facilities_total": int(len(facilities)) if facilities is not None else 0,
            "facility_counts_by_type": facility_counts,
            "inspections_loaded": self.store.inspections is not None,
            "source_availability": dict(self.store.source_availability),
            "caveats": [
                DISTANCE_CAVEAT,
                INSPECTION_DISCLAIMER,
                "A budget excludes missing prices. Menu samples cover one item before extras.",
            ],
        }

    def _search_places(self, args: dict[str, Any]) -> dict[str, Any]:
        if self.store.places is None:
            raise ValueError("Places snapshot is unavailable.")
        origin: tuple[float, float] | None = None
        origin_label: str | None = None
        origin_id = args.get("origin_id")
        if isinstance(origin_id, str) and origin_id in UW_ORIGIN_COORDS:
            lat, lon, label = UW_ORIGIN_COORDS[origin_id]
            origin = (lat, lon)
            origin_label = label
        elif args.get("origin_lat") is not None and args.get("origin_lon") is not None:
            origin = (float(args["origin_lat"]), float(args["origin_lon"]))

        max_distance_m = args.get("max_distance_m")
        if max_distance_m is not None:
            max_distance_m = min(50_000.0, max(0.0, float(max_distance_m)))

        max_price = args.get("max_price")
        if max_price is not None:
            max_price = max(0.0, float(max_price))

        raw_cuisine = args.get("cuisine")
        cuisine = canonicalize_cuisine(str(raw_cuisine)) if raw_cuisine is not None else None
        limit = int(args.get("limit", 10))
        limit = min(50, max(1, limit))

        res = search_places(
            self.store.places,
            keyword=args.get("keyword"),
            category=args.get("category"),
            cuisine=cuisine,
            max_price=max_price,
            origin=origin,
            max_distance_m=max_distance_m,
        )
        warnings: list[str] = []
        price_populated = bool(
            "price" in self.store.places.columns and self.store.places["price"].notna().any()
        )
        if max_price is not None and not price_populated:
            warnings.append(
                f"Places snapshot has 0/{len(self.store.places)} places with price data; "
                "max_price will match 0 rows unless omitted."
            )
        return {
            "status": res["status"],
            "total_count": res["total_count"],
            "returned_count": min(limit, len(res["places"])),
            "origin_label": origin_label,
            "distance_unit": DISTANCE_UNIT,
            "distance_caveat": res.get("distance_caveat", DISTANCE_CAVEAT),
            "warnings": warnings,
            "places": [dict(p) for p in res["places"][:limit]],
        }

    def _food_safety(self, args: dict[str, Any]) -> dict[str, Any]:
        place_id = str(args.get("place_id", "")).strip()
        if not place_id:
            raise ValueError("place_id is required.")
        place = _lookup_place_or_error(self.store, place_id)
        if self.store.inspections is None:
            return {
                "place_id": place_id,
                "place_name": place["name"],
                "status": "unavailable",
                "match_status": "unmatched",
                "disclaimer": INSPECTION_DISCLAIMER,
                "latest_inspection": None,
            }
        latest = dict(self.store.inspections.latest(place_id))
        latest["place_name"] = place["name"]
        return latest

    def _accessibility(self, args: dict[str, Any]) -> dict[str, Any]:
        place_id = str(args.get("place_id", "")).strip()
        if not place_id:
            raise ValueError("place_id is required.")
        place = _lookup_place_or_error(self.store, place_id)
        radius_m = min(5_000.0, max(0.0, float(args.get("radius_m", 500.0))))
        mode = args.get("mode")
        if mode is not None and mode not in TRANSPORTATION_MODES:
            raise ValueError(f"Unsupported mode: {mode!r}")
        def flag(key: str, default: bool = False) -> bool:
            """Extract and validate a strict boolean argument from MCP arguments."""
            value = args.get(key, default)
            if not isinstance(value, bool):
                raise ValueError(f"{key} must be boolean.")
            return value

        result = compute_place_accessibility(
            self.store,
            place,
            mode=mode,
            radius_m=radius_m,
            include_restricted_parking=flag("include_restricted_parking", True),
            include_unverified_parking=flag("include_unverified_parking"),
            include_street_parking=flag("include_street_parking"),
        )
        return {
            "place_name": place["name"],
            **result,
        }

    def read_resource(self, uri: str) -> dict[str, Any]:
        """Return structured taxonomy and caveat documents for a supported MCP URI.

        Args:
            uri: Requested MCP resource URI (`sal://schema/taxonomy`).

        Returns:
            JSON-serializable dictionary of supported tokens, presets, and policy caveats.

        Raises:
            KeyError: When `uri` is unknown.
        """
        if uri != TAXONOMY_RESOURCE_URI:
            raise KeyError(f"Unknown resource: {uri}")
        return {
            "place_categories": list(PLACE_CATEGORIES),
            "asian_cuisines_sample": sorted(_ASIAN_CUISINES),
            "transportation_modes": list(TRANSPORTATION_MODES),
            "uw_origin_presets": {
                key: {"lat": lat, "lon": lon, "label": label}
                for key, (lat, lon, label) in UW_ORIGIN_COORDS.items()
            },
            "distance_caveat": DISTANCE_CAVEAT,
            "inspection_disclaimer": INSPECTION_DISCLAIMER,
            "parking_v2_rules": (
                "Excludes private/prohibited lots; excludes unverified/conflict_flagged records "
                "unless include_unverified_parking=true."
            ),
        }

    def handle_message(self, payload: dict[str, Any]) -> dict[str, Any] | None:
        """Process a single parsed JSON-RPC 2.0 MCP message or notification.

        Args:
            payload: Decoded JSON-RPC request or notification dict.

        Returns:
            JSON-RPC response dictionary, or None for one-way notifications.
        """
        method = payload.get("method")
        msg_id = payload.get("id")
        params = payload.get("params") or {}

        # Notifications without id receive no reply per JSON-RPC 2.0.
        if msg_id is None:
            return None

        def ok(result: Any) -> dict[str, Any]:
            """Build a successful JSON-RPC 2.0 response envelope."""
            return {"jsonrpc": "2.0", "id": msg_id, "result": result}

        def err(code: int, message: str) -> dict[str, Any]:
            """Build a JSON-RPC 2.0 error response envelope."""
            return {"jsonrpc": "2.0", "id": msg_id, "error": {"code": code, "message": message}}

        if method == "initialize":
            return ok(
                {
                    "protocolVersion": PROTOCOL_VERSION,
                    "capabilities": {
                        "tools": {"listChanged": False},
                        "resources": {"listChanged": False},
                    },
                    "serverInfo": {"name": "seattle-asian-life", "version": __version__},
                }
            )
        if method == "ping":
            return ok({})
        if method == "tools/list":
            return ok({"tools": _tool_definitions()})
        if method == "tools/call":
            tool_name = str(params.get("name", ""))
            tool_args = params.get("arguments")
            try:
                data = self.call_tool(
                    tool_name, tool_args if isinstance(tool_args, dict) else {}
                )
            except KeyError as exc:
                return ok(
                    {
                        "content": [{"type": "text", "text": str(exc)}],
                        "isError": True,
                    }
                )
            except ValueError as exc:
                return ok(
                    {
                        "content": [{"type": "text", "text": str(exc)}],
                        "isError": True,
                    }
                )
            return ok(
                {
                    "content": [
                        {"type": "text", "text": json.dumps(data, ensure_ascii=False)}
                    ],
                    "structuredContent": data,
                    "isError": False,
                }
            )
        if method == "resources/list":
            return ok(
                {
                    "resources": [
                        {
                            "uri": TAXONOMY_RESOURCE_URI,
                            "name": "SeattleAsianLife Taxonomy & Caveats",
                            "mimeType": "application/json",
                            "description": (
                                "Canonical categories, cuisine tokens, UW origins, Parking V2, and "
                                "mandatory caveats."
                            ),
                        }
                    ]
                }
            )
        if method == "resources/read":
            uri = str(params.get("uri", ""))
            try:
                body = self.read_resource(uri)
            except KeyError as exc:
                return err(-32602, str(exc))
            return ok(
                {
                    "contents": [
                        {
                            "uri": uri,
                            "mimeType": "application/json",
                            "text": json.dumps(body, ensure_ascii=False),
                        }
                    ]
                }
            )
        return err(-32601, f"Method not found: {method}")

    def serve_stdio(self, stdin: TextIO = sys.stdin, stdout: TextIO = sys.stdout) -> None:
        """Run a line-delimited JSON-RPC 2.0 MCP loop reading `stdin` and writing `stdout`."""
        for line in stdin:
            stripped = line.strip()
            if not stripped:
                continue
            try:
                message = json.loads(stripped)
            except ValueError as exc:
                reply = {
                    "jsonrpc": "2.0",
                    "id": None,
                    "error": {"code": -32700, "message": f"Parse error: {exc}"},
                }
                stdout.write(json.dumps(reply, ensure_ascii=False) + "\n")
                stdout.flush()
                continue
            if not isinstance(message, dict):
                continue
            response = self.handle_message(message)
            if response is not None:
                stdout.write(json.dumps(response, ensure_ascii=False) + "\n")
                stdout.flush()


def main() -> None:
    """CLI entrypoint starting the read-only MCP stdio server from local snapshots."""
    store = load_snapshots()
    SeattleAsianLifeMcpServer(store).serve_stdio()


if __name__ == "__main__":
    main()
