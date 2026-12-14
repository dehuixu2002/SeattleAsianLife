# Six-minute presentation guide

Use [the final PDF](final_presentation.pdf). Open the integrated site before class.
The [README](../README.md) includes a synthetic demo that needs no credentials.
The field example below uses the December 13 Seattle snapshot. If that bundle is
unavailable, use the captured field result in the slides and run the synthetic demo
separately. The small demo does not contain the same businesses.

| Time | Slide | What to show |
| --- | --- | --- |
| 0:00–0:25 | 1 | Two students are leaving different parts of the UW area. One wants Vietnamese food. Where can they meet? |
| 0:25–1:05 | 2 | Explain why sorting from just one phone can favor one person. Compare the three distance pairs. |
| 1:05–1:55 | 3 | Explain the Seattle boundary, county visit rows and regional transportation data. Separate the unit of each count. |
| 1:55–3:10 | 4 | Enter the question below. Compare the first two entries, select a destination and open travel options. Point out the map and directions. |
| 3:10–4:00 | 5 | Search for 19 Gold and expand Food inspections. Read the April 27 event. Missing details cannot establish a violation count. |
| 4:00–4:45 | 6 | Trace an offline build, startup checks, FastAPI request and React view. Explain why classification cannot invent a place. |
| 4:45–5:20 | 7 | Show the package, synthetic fixtures, tests, CI and design folder. Run the installed-package example. |
| 5:20–6:00 | 8 | Explain a regression, a data limit and a concrete follow-up. |

> I’m near UD and my friend is at UW Red Square. Which Vietnamese restaurant is closest for both of us?

**Field evidence.** Rechecked December 14, 2026. The [OSM](../DATA_SOURCES.md)
extract is dated November 28. Among 9,063 candidates, 732 were accepted, 2,862 held
for review and 5,469 rejected. These figures do not measure citywide coverage.
All listed prices were missing. The county source has 53,221 raw rows, 53,217
accepted rows, 35,090 visits and a most recent visit on December 11. Of 732 places,
246 had a confirmed link, 372 were uncertain and 114 unmatched. The denominator
includes non-food places. The 1,794 visible visits include 619 without detail rows
after filtering placeholders. The travel bundle has 50,539 records and includes
3,918 off-street records. The guide never infers live space availability.

| Search or collection | Snapshot results |
| --- | ---: |
| Vietnamese restaurants | 88 |
| Complete sushi token | 67 |
| Groceries and fresh markets | 8 |
| Bookstores, stationery, home goods | 1 each |
| Museums, gardens, community centers | 1, 2, 3 |
| Tea including matcha, desserts, bakeries | 47, 2, 3 |

Counts can overlap. The tea collection is broader than the 42 exact bubble_tea
matches. Review [curation](../examples/curation/) and [source terms](../DATA_SOURCES.md)
before redistributing data. Map imagery credits belong to © OpenStreetMap contributors.
For a reproducible synthetic comparison see [the review experiment](../examples/technology_review/).

## December 14 local refresh

The comparison above describes the slide snapshot. Rebuilding with the same
732 places and county file preserved all 246 prior links and confirmed 106 more.
The updated totals are 352 confirmed, 266 uncertain and 114 unmatched. The new
links expose another 786 historical visits. Search for Momiji SLU to compare
the storefront name with the county record for MOMICHAN LLC.

Of the original 2,692 unverified off-street records, operator evidence resolved
10 (3 public and 7 restricted). Another 178 street features and one explicit
no-parking feature moved to review. The updated inventory has 3,739 off-street
entries, including 2,503 unverified and 4 separately flagged conflicts. The
combined transportation bundle contains 50,360 records.

The base OSM file still lacks prices. The live bundle adds dated examples for
22 places. In **More filters**, enter **8.50** as the maximum menu item price.
Saigon Deli lists a bánh mì at that price. A limit of **15** finds five examples.
These counts can drop as menu evidence expires. See [data sources](../DATA_SOURCES.md).
