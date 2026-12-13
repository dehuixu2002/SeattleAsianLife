# Data sources and releases

The MIT license covers the software. Third-party data follows the terms below.
The repository includes synthetic fixtures and a synthetic demo. The acquisition
scripts and local build instructions are in [FastAPI development](docs/api_development.md).

| Dataset | Source and terms | Publication |
| --- | --- | --- |
| Places and OSM parking | [OpenStreetMap contributors (ODbL 1.0)](https://www.openstreetmap.org/copyright) via [BBBike extracts](https://download.bbbike.org/). | Keep OSM attribution visible. For public use of a derivative database or a work produced from it, provide the machine-readable database or alterations as required by [ODbL §4.6](https://opendatacommons.org/licenses/odbl/1-0/). Preserve attribution and license in any distributed data. |
| Food inspection records | [Public Health – Seattle & King County (Public Domain)](https://data.kingcounty.gov/Health-Wellness/Food-Establishment-Inspection-Data/r878-4sxa). | A standalone cleaned snapshot can include the source date, city filter, cleaning rules, row counts and field definitions. The separate place-matching table is a project output with confirmed, uncertain and unmatched states. |
| Metro stops and route IDs | [King County Metro Transit Data Terms of Use](https://kingcounty.gov/en/dept/metro/rider-tools/mobile-and-web-apps#toc-transit-data-terms-of-use). | Use the official feed and include the provider's required attribution prominently where users see Metro data. |
| Link light rail stops and route IDs | [Sound Transit Open Transit Data terms](https://www.soundtransit.org/help-contacts/business-information/open-transit-data-otd/transit-data-terms-use). | Fetch the current official feed, keep the downloaded ZIP intact, and carry the provider terms into any provision of covered data to others. Confirm the terms for publishing a standalone normalized extract. |
| Bike racks, street parking and off-street parking | [City of Seattle / SDOT Open Data](https://data-seattlecitygis.opendata.arcgis.com/). | Identify the layer, retrieval date and transformations. Off-street records can combine SDOT with OSM. Preserve both sources and review the combined dataset's licensing before publishing it. |

The live bundle is a deployment input. Keep its raw inputs, full CSVs and review
files outside Git. A public download can be a separate, versioned release per
source where the terms permit. Include the source URL, retrieval or snapshot date,
license, attribution, cleaning code revision and SHA-256 of each released file.
The combined facility cache contains providers with different terms and is not a
general-purpose data release.

### Operator checks and conflicting records

The local build uses cited facts in [place decisions](examples/curation/seattle_places.json)
and [parking decisions](examples/curation/seattle_parking.json). Recheck links, addresses
and rates on refresh. These decisions do not supply menu prices, live occupancy or
permission to redistribute a provider's database. Preserve original source attribution.

- A cited address fills missing details only for a matching name and ID near the
  reviewed point. County inspection matching still requires its own evidence.
- A cited parking duplicate must match both identities and addresses within 30 m.
  The discarded row remains in the parking review CSV. Conflicting capacity is omitted.
- The [Seattle RPZ guidance](https://www.seattle.gov/documents/Departments/SDOT/ParkingProgram/rpz/RPZ_FactSheet_English.pdf)
  describes variable visitor restrictions. Display the complete SDOT restriction
  string and consult signs. Street inventory is opt-in.

### Reviewed county establishment aliases

The local bundle builder applies [branch evidence](examples/curation/seattle_inspections.json)
after ordinary matching. Each entry pairs a specific place and King County establishment
with the business's own location page and review date. The county source is
[Food Establishment Inspection Data](https://data.kingcounty.gov/Health-Wellness/Food-Establishment-Inspection-Data/r878-4sxa).
Only uncertain matches qualify. The normalized street and unit must identify one place
and one establishment across the complete snapshot. Both names, city, ZIP and IDs
must still match the reviewed evidence. A move, changed operator or shared address
blocks the alias. Inspect `inspections.skipped_aliases` in the bundle report on refresh.
The method `reviewed_branch_alias` records identity evidence only. It says nothing
about current food safety. An absent county match does not mean a venue was never inspected.

### Parking access evidence

The [City of Seattle](https://www.seattle.gov/finance-and-administrative-services/parking)
identifies the two public municipal garages by street address. A curated type
requires an exact normalized source address and cannot replace a contradictory known type.
Customer and visitor rules remain restricted. In particular, see the
[Metro lot directory](https://kingcounty.gov/en/dept/metro/rider-tools/parking-locations)
and [Metro parking regulations](https://cdn.kingcounty.gov/en/dept/metro/rider-tools/parking-locations/regulations)
for the Olson Place park-and-ride. A verified record can still lack a current rate.
