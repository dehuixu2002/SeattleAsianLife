# How people use Seattle Asian Life

The [30 stories](user_stories.md) and [original scenarios](../use_cases.md) include
requests beyond the available data. These are the interactions implemented in the guide.

## Find a meal near campus

A student enters a name or opens **More filters**, selects a category, types a cuisine
and selects a starting point. Search matches a complete cuisine token, including
one within a semicolon-separated field. The result list and pins follow the same page.
With a starting point the list shows straight-line distance. Without a point the
student can still browse. If no record matches, remove a constraint. A price cap
excludes missing prices. The live guide shows a dated menu example and its source
so the student can check the price for that item before ordering.

## Meet a friend between two landmarks

Two students enter a cuisine, U District and UW Red Square. The guide maps UD to U
District Station. For each candidate it compares the two distances and minimizes the
longer one. Total distance and then stable place ID break ties. A radius applies to
both students. They can edit either start and inspect the ranked list before opening
directions. Routing time, opening status, seats and accessibility of paths require
separate confirmation. Unsupported questions can be edited or explicitly sent for
online classification if enabled.

## Explore a neighborhood

A visitor selects a collection such as markets, stationery, gardens or bakeries.
The selector clears old keyword, category and cuisine fields and runs a fresh search
with the current geographic constraints. The visitor opens a result to see its
address, hours and website when available. Collections are a curated subset.
An empty result does not establish that a neighborhood lacks that type of venue.

## Read an inspection history

A diner opens a location's **Food inspections**. A confirmed match displays visits
newest first, retaining county dates, outcomes and any supporting details.
The guide distinguishes unavailable data, uncertain matches and confirmed visits
without reported violation details. No visit can establish current conditions.

## Reach a destination

A cyclist or driver opens **Getting there** and compares nearby transit, racks and
parking. The driver can enable customer, permit, unverified or curb information.
Selecting a facility provides directions to that facility. The driver checks posted
restrictions. Static capacity cannot establish an available stall. Invalid radii
leave the previous valid result intact.

## Correct or refresh data

A contributor documents a public source, verifies the name and location and submits
a proposed correction for review. A publisher builds a new directory and verifies
checksums, counts and readiness before switching. A failed refresh leaves the previous
directory available. Visitors cannot edit listings or submit ratings in the guide.

## Programming interface

Developers can run the [installed example](../README.md) or use the
[HTTP contract](../docs/api_development.md). Responses separate valid empty searches,
invalid inputs and unavailable datasets. [Component tests](component_specification.md)
cover each transition.
