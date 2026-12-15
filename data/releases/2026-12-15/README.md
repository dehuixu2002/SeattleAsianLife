# SeattleAsianLife public data snapshots · 2026-12-15

These five UTF-8 CSV snapshots were exported from the project's local Seattle guide data. Each file has its own source and terms. The [manifest](manifest.json) records row counts, source URLs, available source dates, and SHA-256 checksums. The checksums for the released files cover the compressed bytes.

| File | Rows | Coverage and source date |
| --- | ---: | --- |
| [Seattle Asian places](osm-seattle-asian-places.csv.gz) | 754 | Seattle restaurants, cafés, markets and other destinations selected by the project. BBBike's OpenStreetMap snapshot is dated November 28, 2026 UTC. |
| [Seattle food inspections](king-county-seattle-inspections.csv.gz) | 53,217 | 35,090 inspection events with Seattle listed as the city, from January 4, 2021 through December 11, 2026. An event can have multiple violation rows. The original retrieval date is unknown. |
| [King County Metro bus stops](king-county-metro-bus-stops.csv.gz) | 6,244 | Bus stop coordinates and route IDs from the Metro GTFS feed downloaded December 1, 2026 UTC. Coverage follows the project's Metro feed processing and extends beyond Seattle. |
| [SDOT bicycle racks](sdot-bicycle-racks.csv.gz) | 3,824 | Normalized points from the Bicycle Racks layer downloaded December 14, 2026 UTC. |
| [SDOT street parking](sdot-street-parking.csv.gz) | 36,502 | Normalized points for curb segments from the Street Parking layer downloaded December 14, 2026 UTC. Follow posted signs for current rules. |

## Sources and terms

**Places.** © OpenStreetMap contributors. This derivative database is available under the [Open Data Commons Open Database License 1.0](https://opendatacommons.org/licenses/odbl/1-0/). The source is the [BBBike Seattle extract](https://download.bbbike.org/osm/bbbike/Seattle/Seattle.osm.pbf). The project applied [Seattle boundary and category rules](../../../docs/place_data_processing.md) and [cited place decisions](../../../examples/curation/seattle_places.json). The public table leaves price and website columns blank. [OpenStreetMap attribution guidance](https://www.openstreetmap.org/copyright)

**Inspections.** data provided by permission of King County. Public Health – Seattle & King County marks the [source dataset](https://data.kingcounty.gov/Health-Wellness/Food-Establishment-Inspection-Data/r878-4sxa) Public Domain. The [normalizer](../../../src/SeattleAsianLife/inspection_processing.py) converts dates, checks numeric fields and removes exact duplicate inspection rows. This extract leaves free-text violation descriptions blank and prefixes an apostrophe to 16 business-name cells that could be interpreted as spreadsheet formulas. Historical inspection records reflect conditions observed on the recorded date. [King County Open Data terms](https://data.kingcounty.gov/terms)

**Metro.** Transit scheduling, geographic, and real-time data provided by permission of King County. This extract contains static stops and their route IDs derived from the official GTFS feed. Retain the attribution when using these records. [Metro Transit Data Terms of Use](https://kingcounty.gov/en/dept/metro/rider-tools/mobile-and-web-apps#toc-transit-data-terms-of-use)

**Bicycle racks and street parking.** City of Seattle / Seattle Department of Transportation. The project normalized fields and converted source geometries into coordinates for guide lookup. The extracts use the [Bicycle Racks layer](https://services.arcgis.com/ZOyb2t4B0UYuYNYH/ArcGIS/rest/services/Bicycle_Racks_CDL/FeatureServer/0) and [Street Parking layer](https://services.arcgis.com/ZOyb2t4B0UYuYNYH/ArcGIS/rest/services/Parking_Features/FeatureServer/2). The city publishes its open data as-is. [City of Seattle Open Data Policy](https://www.seattle.gov/documents/Departments/Tech/OpenData/COS_OpenDataPolicy.pdf)

## Download and deployment

After downloading a file, compare its checksum against the manifest and decompress it. For example:

```sh
shasum -a 256 osm-seattle-asian-places.csv.gz
gzip -dc osm-seattle-asian-places.csv.gz > osm-seattle-asian-places.csv
```

A full guide deployment also needs the place-to-inspection matches, current Sound Transit feed, and verified and unverified off-street parking records. To reproduce a full local snapshot, follow [the acquisition and build instructions](../../../docs/api_development.md#run-the-live-map-from-local-snapshots). The original provider downloads, combined facility table, private deployment bundle, and maintainer review files remain in local storage.
