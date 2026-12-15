# SeattleAsianLife public data snapshots · 2026-12-15

These nine UTF-8 CSV snapshots are available in the public GitHub repository. The [manifest](manifest.json) records each source, row count, retrieval dates when known, and SHA-256 over the compressed bytes. Revision 2 adds the inspection join and three off-street parking extracts. It also restores public venue website links and standard inspection violation descriptions.

| File | Rows | Coverage and source date |
| --- | ---: | --- |
| [Seattle Asian places](osm-seattle-asian-places.csv.gz) | 754 | Seattle restaurants, cafés, markets and other destinations selected by the project. BBBike's OpenStreetMap snapshot is dated November 28, 2026 UTC. |
| [Seattle food inspections](king-county-seattle-inspections.csv.gz) | 53,217 | 35,090 Seattle inspection events from January 4, 2021 through December 11, 2026. One event can have several violation rows. The source file's original retrieval date is unknown. |
| [Place-to-inspection matches](place-inspection-matches.csv.gz) | 754 | One row per place. Includes 431 confirmed links, 194 uncertain matches and 129 unmatched places. The table carries establishment IDs only for confirmed links. |
| [King County Metro bus stops](king-county-metro-bus-stops.csv.gz) | 6,244 | Bus stop coordinates and route IDs from the Metro GTFS feed downloaded December 1, 2026 UTC. Coverage extends beyond Seattle. |
| [SDOT bicycle racks](sdot-bicycle-racks.csv.gz) | 3,824 | Normalized points from the Bicycle Racks layer downloaded December 14, 2026 UTC. |
| [SDOT street parking](sdot-street-parking.csv.gz) | 36,502 | Normalized points for curb segments from the Street Parking layer downloaded December 14, 2026 UTC. Follow posted signs for current rules. |
| [OSM off-street parking](osm-offstreet-parking.csv.gz) | 3,114 | Independently normalized lots and garages from the November 28 OSM snapshot. The project excluded explicitly private and prohibited entries. Unknown access remains unknown. |
| [SDOT off-street parking](sdot-offstreet-parking.csv.gz) | 649 | Independently normalized Seattle points from the city's Public Garages and Parking Lots layer downloaded December 11, 2026 UTC. Access eligibility remains unknown in this source-only extract. |
| [Reconciled Parking V2](seattle-offstreet-parking-v2.csv.gz) | 3,739 | The project's deduplicated OSM and SDOT inventory, including checked access and rates where supported. Verification status is retained for every record. |

## Reproduce the real-data join

From the root of the checkout, run this command using Python 3.10 or newer. The example reads the tracked data locally, verifies the checksums, and joins confirmed place IDs to county establishment IDs. It uses the standard library and needs no credentials or live data service.

```sh
python3 data/releases/2026-12-15/join_example.py
```

Expect **754 places, 431 confirmed links, and 3,115 distinct linked inspection events**. The `place_id` column joins places to the match table. The county's `establishment_id` joins confirmed links to inspections, and `inspection_serial_num` identifies an event within an establishment. Historical inspection records reflect conditions on the recorded date.

## Sources and terms

**Places and OSM parking.** © OpenStreetMap contributors. These derivative databases are available under the [Open Data Commons Open Database License 1.0](https://opendatacommons.org/licenses/odbl/1-0/). The source is the [BBBike Seattle extract](https://download.bbbike.org/osm/bbbike/Seattle/Seattle.osm.pbf). Places use the project's [Seattle boundary and category rules](../../../docs/place_data_processing.md) and [cited place decisions](../../../examples/curation/seattle_places.json). Website URLs retain their HTTP(S) scheme, host and path, with query strings and fragments removed. The place table leaves prices blank. Dated examples with links to the original menus are in [the existing price curation](../../../examples/curation/seattle_menu_prices.json). The [parking resolver](../../../src/SeattleAsianLife/parking_enrichment.py) normalizes the OSM records independently, excluding curb tags and keeping access and rate uncertainty. The CSV excludes raw tag payloads and contact fields. [OpenStreetMap attribution guidance](https://www.openstreetmap.org/copyright)

**Inspections.** data provided by permission of King County. Public Health – Seattle & King County marks the [source dataset](https://data.kingcounty.gov/Health-Wellness/Food-Establishment-Inspection-Data/r878-4sxa) Public Domain. The [normalizer](../../../src/SeattleAsianLife/inspection_processing.py) converts dates, checks numeric fields and removes exact duplicate inspection rows. This extract includes 53 standard violation code descriptions. An apostrophe protects 16 business name cells that could be interpreted as spreadsheet formulas. [King County Open Data terms](https://data.kingcounty.gov/terms)

**Inspection matches.** The crosswalk is distributed under [ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/) with attribution to © OpenStreetMap contributors and Public Health – Seattle & King County. It contains keys and confidence fields generated by the [matcher and reviewed aliases](../../../src/SeattleAsianLife/matching.py). It carries no copy of the county inspection records. The separate inspection CSV retains King County's source terms.

**Metro.** Transit scheduling, geographic, and real-time data provided by permission of King County. This extract contains static stops and route IDs derived from the official GTFS feed. Retain the attribution when using these records. [Metro Transit Data Terms of Use](https://kingcounty.gov/en/dept/metro/rider-tools/mobile-and-web-apps#toc-transit-data-terms-of-use)

**SDOT.** City of Seattle / Seattle Department of Transportation. The project normalized fields and converted source geometries into coordinates for guide lookup. The extracts use the [Bicycle Racks](https://services.arcgis.com/ZOyb2t4B0UYuYNYH/ArcGIS/rest/services/Bicycle_Racks_CDL/FeatureServer/0), [Street Parking](https://services.arcgis.com/ZOyb2t4B0UYuYNYH/ArcGIS/rest/services/Parking_Features/FeatureServer/2), and [Public Garages and Parking Lots](https://services.arcgis.com/ZOyb2t4B0UYuYNYH/arcgis/rest/services/Public_Garages_and_Parking_Lots/FeatureServer/1) layers. The off-street extract excludes business license IDs, contact fields, invalid points and out-of-service or zero-capacity records. [City of Seattle Open Data Policy](https://seattle.gov/Documents/Departments/Tech/OpenData/COS_OpenDataPolicy.pdf)

**Reconciled Parking V2.** © OpenStreetMap contributors and City of Seattle / SDOT. The combined derivative database is available under [ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/), with upstream attribution retained. The release preserves source IDs, dated verification links, access and pricing statuses, and conflict markers. It excludes business license IDs, maintainer notes and provider contact fields. The [curation evidence](../../../examples/curation/seattle_parking.json) and [resolver](../../../src/SeattleAsianLife/parking_enrichment.py) describe the checks used. Unknown eligibility and conflict flags remain visible in the data.

## Download and full deployment

Compare the file hash against the manifest and decompress the chosen CSV. For example:

```sh
shasum -a 256 osm-seattle-asian-places.csv.gz
gzip -dc osm-seattle-asian-places.csv.gz > osm-seattle-asian-places.csv
```

The source-specific OSM and SDOT off-street tables can overlap. Use the reconciled Parking V2 file when a task needs one deduplicated inventory. To refresh it, run the acquisition and reconciliation scripts with the official inputs and cited parking decisions. The full guide needs the current Sound Transit feed as well. Get it through [Sound Transit OTD downloads](https://www.soundtransit.org/help-contacts/business-information/open-transit-data-otd/otd-downloads) under the provider's [terms](https://www.soundtransit.org/help-contacts/business-information/open-transit-data-otd/transit-data-terms-use) and follow the [full deployment build instructions](../../../docs/api_development.md#run-the-live-map-from-local-snapshots).
