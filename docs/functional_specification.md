# SeattleAsianLife — Functional Specification

**Course:** CSE 583 — Software Development for Data Scientists  
**Team:** David Xu, Evan Fan, Johnson Zhang, Wentao Yan  
**Status:** Draft for team review

## 1. Background

SeattleAsianLife is a software tool designed to help users discover Asian restaurants, cafés, grocery stores, and cultural destinations in Seattle.

Information about local businesses is often distributed across multiple platforms. Users may need to consult separate sources for locations, prices, menus, directions, and official food safety inspection records.

Our project aims to integrate relevant datasets into a searchable guide that allows users to discover and compare destinations while clearly communicating the availability and limitations of the underlying data.

The proposed initial implementation focuses on place discovery, data integration, filtering, and access to official inspection information.

## 2. User Profile

### Primary users

- University of Washington undergraduate and graduate students looking for affordable and accessible Asian restaurants, cafés, and grocery stores.
- International students and newcomers who are unfamiliar with Seattle.
- Local residents and visitors interested in Asian cultural destinations.

Most users are familiar with websites, smartphones, search engines, and online maps. However, they may have limited knowledge of official food safety inspection terminology and public datasets.

Users should not need programming experience to understand the information presented by the application.

### Secondary users

- Project maintainers and data curators who are responsible for importing, validating, and updating place information.
- These users are expected to have basic knowledge of structured data, spreadsheets, or Python.

## 3. Data Sources

The following datasets are proposed for the initial implementation. Final dataset selection and acquisition methods will be confirmed during development.

### 3.1 Place Information

- **Proposed source:** [OpenStreetMap](https://www.openstreetmap.org/)

The place dataset will provide available information about local businesses and destinations, including:

- Place name and category
- Cuisine or business type
- Address
- Latitude and longitude
- Website and opening hours, when available
- Source identifier

The dataset may contain incomplete or outdated information. Prices, menus, and other optional attributes may not be available for every place.

### 3.2 Food Safety Inspection Information

- **Proposed source:** [Public Health – Seattle & King County, Food Establishment Inspection Data](https://data.kingcounty.gov/Health-Wellness/Food-Establishment-Inspection-Data/r878-4sxa)

The inspection dataset provides information such as:

- Business name and address
- Inspection date and identifier
- Inspection type
- Inspection result and score
- Violation descriptions
- Business closure information

A single inspection may include multiple violation records. Historical inspection results describe conditions observed on specific dates and do not guarantee current food safety.

### 3.3 Data Integration and Limitations

- Place and inspection records will be standardized and associated using available identifiers or normalized business names and addresses.
- Uncertain matches should be identified for review instead of being automatically treated as confirmed matches.
- Missing prices, unavailable inspection records, and failed data retrieval must be represented explicitly.
- The application should preserve data provenance and update dates where available.

## 4. Use Cases

The complete set of project use cases is maintained in [use_cases.md](../use_cases.md). The following use cases represent the proposed initial implementation priorities.

### UC1 — Finding an Affordable Chinese Restaurant

- **Related issues:** #9, #15
- **User:** A UW student looking for a nearby restaurant within a limited budget.
- **Objective:** Find suitable restaurants and review available food safety information before selecting a destination.

**Expected interactions:**

1. The user enters a restaurant name, cuisine, or location.
2. The system displays matching restaurants with available place information.
3. The user applies budget or distance filters when reliable data is available.
4. The system returns matching results and identifies unavailable information.
5. The user selects a restaurant and reviews its address, menu link, and available inspection records.
6. The user opens a map or directions link.

**Exception handling:**

- If no results match, the system displays an empty-result message.
- Unknown prices must not be treated as confirmed affordable options.
- Missing inspection records must not be interpreted as satisfactory inspections.

### UC2 — Discovering Asian Destinations

- **Related issues:** #7, #16
- **User:** A student or visitor exploring Seattle.
- **Objective:** Discover and compare Asian restaurants, cafés, grocery stores, and cultural destinations.

**Expected interactions:**

1. The user selects a category or enters a keyword.
2. The system retrieves matching destinations.
3. The user compares available locations, prices, and descriptions.
4. The user selects a destination and reviews its details.
5. The system provides available location information and directions links.

**Exception handling:**

- Missing optional attributes are identified as unavailable.
- The absence of results must not cause an unexpected application error.

### UC3 — Reviewing Food Safety Inspection History

- **Related issues:** #8, #14, #21, #22
- **User:** A user who wants to understand a restaurant's official inspection history.
- **Objective:** Retrieve dated, source-attributed inspection information.

**Expected interactions:**

1. The user searches for and selects a restaurant.
2. The system retrieves associated inspection records.
3. The system organizes records by inspection date.
4. The user reviews available results, violations, and source information.

**Exception handling:**

- If no matching inspection is available, the system explicitly reports this limitation.
- Historical findings must not be presented as guarantees of current conditions.
- A data retrieval failure must be distinguished from an actual absence of matching records.

### UC4 — Maintaining Accurate Place Data

- **Related issue:** #12
- **User:** A project maintainer or data curator.
- **Objective:** Maintain reliable place information and avoid incorrect or duplicate records.

**Expected interactions:**

1. The curator imports place and inspection data.
2. The system validates required fields and standardizes records.
3. The system identifies duplicates, invalid records, and uncertain matches.
4. The curator reviews records requiring manual attention.
5. Validated data is made available to the application.

**Exception handling:**

- Invalid records are reported rather than silently accepted.
- Uncertain entity matches are not merged automatically.
- Failed imports must not overwrite previously validated data.

## References

- [Project repository](https://github.com/dehuixu2002/CSE583-SeattleAsianLife)
- [User Stories](../user_stories.md)
- [Use Cases](../use_cases.md)
- [GitHub Issues](https://github.com/dehuixu2002/CSE583-SeattleAsianLife/issues)
