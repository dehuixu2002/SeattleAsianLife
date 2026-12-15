# Implementation and test map

The [original component proposal](../docs/component_specification.md) records earlier
design decisions. This document describes the implemented system.

| Component | Inputs and decisions | Output and failure handling | Tests |
| --- | --- | --- | --- |
| Place ingestion | OSM PBF, municipal boundary and reviewed evidence. Check branch ID, name, address and distance for collection decisions. | Accepted rows, review queue and versioned manifest. Readers verify digests before loading. | [Pipeline](../tests/test_place_pipeline.py), [publication](../tests/test_place_snapshots.py) |
| County matching | Normalize public inspection rows and link to places conservatively. Check aliases against branch evidence. | Confirmed, uncertain or unmatched links. Group confirmed rows into visits. Preserve outcome on blank detail rows. | [Inspection history](../tests/test_inspections.py) |
| Travel data | Parse GTFS stops, SDOT features and OSM parking. Keep access, verification, rates and capacity independent. | Facilities, per-source state and review rows. Exclude denied lots. Page curb rules separately. | [Transportation](../tests/test_transportation_data.py), [parking](../tests/test_parking_enrichment.py) |
| Python search | Apply literal keywords, exact cuisine tokens, optional prices and straight-line radius to a canonical DataFrame. | Ordered places or explicit empty, invalid or error state. Rows without coordinates cannot satisfy a radius. | [Packaged example](../test/test_demo.py), [API](../tests/test_api.py) |
| FastAPI | Load local snapshots once at startup. Validate body, query and response DTOs. | JSON and static React assets. Readiness reports missing sources. No data mutation route. | [HTTP routes](../tests/test_api.py), [privacy](../tests/test_guide_policy.py) |
| React and Leaflet | Share selected IDs, layer controls and abortable requests. Rank all located matches before paginating two starts. | Map, list, inspection and travel views. No tile dependency for list search. | [Distance ranking](../frontend/tests/meeting.test.ts), [wire validation](../frontend/tests/httpContract.test.tsx), [browser](../tests/browser/test_react_explorer.py) |
| Optional classification | Resolve common two-point questions locally. Request per-question confirmation before using the free provider. | A validated filter goes back to ordinary search. Failure leaves ordinary search available. | [Consent](../frontend/tests/aiPrivacy.test.tsx), [provider](../tests/test_api.py) |

## Rebuild and serve

Acquisition scripts run outside request handling. The bundle builder combines the
place publication, county links and facility records in a staging directory. It
publishes to a new path only after writing the report. The API checks the report
against its files. An administrator can restart against an older version without
rebuilding data. Review artifacts stay outside the static assets directory.

The HTTP and local stdio MCP interfaces share the snapshot loader. MCP is an
optional read-only interface. Its experimental model configuration is independent
of the React guide. See the [security model](../SECURITY.md).
