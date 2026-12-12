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
