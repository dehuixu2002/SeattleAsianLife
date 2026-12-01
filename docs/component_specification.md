# SeattleAsianLife — Component Specification

**Course:** CSE 583 — Software Development for Data Scientists  
**Team:** David Xu, Evan Fan, Johnson Zhang, Wentao Yan  
**Status:** Proposed design for team review

## 1. Software Components

SeattleAsianLife follows a modular design that separates data ingestion, data processing, application logic, and presentation.

The module names and interfaces below are proposed and may be refined during implementation.

### Component 1 — Data Loader

- **Proposed module:** `data_loader.py`
- **Purpose:** Acquire place and food safety inspection data from supported sources and provide structured input to the data-processing component.

**Inputs:**

- Local CSV or JSON files, or supported public data endpoints
- Source configuration
- Required field definitions

**Outputs:**

- Raw place DataFrame
- Raw inspection DataFrame
- Available source and retrieval metadata

**Responsibilities:**

- Read supported data formats.
- Validate the presence of required columns.
- Report inaccessible sources or malformed input.
- Provide reproducible access to input datasets.

**Suggested interfaces:**

- `load_places(source)`
- `load_inspections(source)`

### Component 2 — Data Cleaning and Integration

- **Proposed module:** `data_processing.py`
- **Purpose:** Transform raw datasets into consistent, validated place and inspection records.

**Inputs:**

- Raw place DataFrame
- Raw inspection DataFrame
- Field mappings and record-matching rules

**Outputs:**

- Cleaned place DataFrame
- Cleaned inspection DataFrame
- Place-to-inspection matching relationships
- Records requiring further review

**Responsibilities:**

- Normalize text and addresses.
- Convert supported numeric and date fields.
- Identify invalid and duplicate records.
- Match places with inspection records using reliable identifiers or matching rules.
- Preserve unmatched places and inspection history.
- Maintain missing values without inventing information.

**Technology choice:**

Pandas is the proposed library for the initial implementation.

Our Technology Review compared Pandas, Polars, and DuckDB using identical synthetic input datasets. All three implementations produced the expected output, including six cleaned places, two missing prices, and two places without matching inspection records.

Pandas is proposed because its DataFrame-based workflow is suitable for readable, modular Python development. Runtime and memory usage were not benchmarked.

**Suggested interfaces:**

- `clean_places(raw_places)`
- `clean_inspections(raw_inspections)`
- `match_inspections(places, inspections)`
- `build_place_dataset(places, matches)`

### Component 3 — Place Search and Filtering

- **Proposed module:** `search.py`
- **Purpose:** Retrieve relevant destinations according to user-specified search criteria.

**Inputs:**

- Normalized place DataFrame
- Optional keyword
- Optional category or cuisine
- Optional maximum price
- Optional location or distance constraints, when supported

**Outputs:**

- Filtered place records
- Optional sorting or ranking information

**Responsibilities:**

- Support case-insensitive keyword searches.
- Filter places by category.
- Apply price constraints when supported by reliable data.
- Handle missing optional attributes.
- Return empty results when no records match.
- Apply distance-based filters only when the required location or travel data is available.

**Suggested interface:**

- `search_places(places, keyword=None, category=None, max_price=None)`

### Component 4 — Inspection Manager

- **Proposed module:** `inspections.py`
- **Purpose:** Provide access to available official inspection information associated with selected places.

**Inputs:**

- Place identifier
- Cleaned inspection records
- Validated matching relationships

**Outputs:**

- Associated inspection history
- Most recent available inspection information
- Source information
- Inspection availability status

**Responsibilities:**

- Retrieve inspections associated with a place.
- Group multiple violation records belonging to the same inspection.
- Order inspection history by date.
- Preserve official inspection findings and descriptions.
- Distinguish missing records, unmatched records, and unavailable sources.
- Avoid interpreting missing records as evidence of food safety.

**Suggested interfaces:**

- `get_inspection_history(place_id, inspections, matches)`
- `get_latest_inspection(place_id, inspections, matches)`

### Component 5 — User Interface

- **Proposed module:** `app.py`
- **Purpose:** Provide an accessible interface for searching destinations and viewing available information.

**Inputs:**

- User search parameters
- Place search results
- Selected place details
- Associated inspection information

**Outputs:**

- Search results
- Place detail views
- Inspection history
- Error and missing-information messages

**Responsibilities:**

- Accept user search criteria.
- Present results and place information.
- Display available inspection records with dates and sources.
- Provide map or directions links when available.
- Communicate missing information clearly.

The final interface framework will be selected based on team agreement and implementation requirements.

### Proposed Shared Data Model

#### Place records

| Field | Description |
| --- | --- |
| `place_id` | Unique internal place identifier |
| `name` | Place name |
| `category` | Place category |
| `cuisine` | Cuisine type, when available |
| `address` | Street address |
| `latitude`, `longitude` | Geographic coordinates |
| `price` | Available estimated price |
| `website` | Optional website or menu URL |
| `source_id` | Identifier in the original dataset |
| `source` | Original data provider |
| `updated_at` | Data update or retrieval date |

#### Inspection records

| Field | Description |
| --- | --- |
| `inspection_id` | Inspection identifier |
| `establishment_id` | Establishment identifier in the inspection source |
| `business_name` | Business name |
| `address` | Business address |
| `inspection_date` | Date of inspection |
| `inspection_result` | Official inspection result |
| `inspection_score` | Available official score |
| `violations` | Associated violation information |
| `source` | Original data provider |

#### Matching relationships

| Field | Description |
| --- | --- |
| `place_id` | Internal place identifier |
| `establishment_id` | Associated inspection-source establishment |
| `match_status` | Confirmed, uncertain, or unmatched |
| `match_method` | Method used to establish the relationship |

The shared data model is provisional and will be adjusted after inspecting the actual datasets.

## 2. Component Interactions to Accomplish Use Cases

### Example: Finding an Affordable Chinese Restaurant

**Related use case:** UC1, GitHub Issue #9.

1. The Data Loader obtains place and inspection datasets.
2. The Data Cleaning and Integration component standardizes the records and establishes validated relationships between places and inspection establishments.
3. The user enters a restaurant search and optional budget constraint through the User Interface.
4. The User Interface passes the search parameters to the Place Search and Filtering component.
5. The search component retrieves matching restaurants from the normalized place dataset.
6. The user selects a restaurant.
7. The Inspection Manager retrieves the associated inspection history.
8. The User Interface displays the restaurant information and available inspection findings.
9. If inspection information is missing, the application displays an appropriate availability message rather than assigning a positive or negative safety status.

### Component Dependency Flow

```text
Data Loader -> Data Cleaning and Integration -> Normalized Data
Normalized Data -> Place Search and Filtering -> User Interface
Normalized Data -> Inspection Manager -> User Interface
```

The data-processing and search components should remain independent of the presentation framework so that their behavior can be tested separately.

## 3. Preliminary Plan

The following tasks are organized in proposed priority order.

### Priority 1 — Data and Design

- Confirm at least two accessible data sources.
- Inspect actual source schemas.
- Finalize the shared data model.
- Agree on record-matching and missing-value policies.
- Confirm the initial implementation scope and component interfaces.

### Priority 2 — Core Implementation

- Implement data-loading functions.
- Implement Pandas-based cleaning and integration.
- Implement place search and category filtering.
- Implement inspection retrieval and history.
- Integrate the components into a usable application or demonstration.

### Priority 3 — Testing and Software Quality

- Add unit tests for each implemented module.
- Test invalid inputs, missing values, duplicate records, and empty results.
- Add module-level and function-level docstrings.
- Configure GitHub Actions to run tests and linting.
- Verify package installation and declared dependencies.

### Priority 4 — Documentation and Delivery

- Complete README installation and usage instructions.
- Provide a reproducible example.
- Document data sources and limitations.
- Record team contributions and AI-assisted development.
- Prepare the final presentation and software demonstration.

## References

- [Functional Specification](./functional_specification.md)
- [Project Use Cases](../use_cases.md)
- [Project repository](https://github.com/dehuixu2002/CSE583-SeattleAsianLife)
- [Pandas documentation](https://pandas.pydata.org/docs/)
- SeattleAsianLife Technology Review and synthetic data-cleaning experiment.
