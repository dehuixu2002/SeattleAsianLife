# SeattleAsianLife — Technology Review Summary & Decision Record

**Status:** Experiment verified locally by team; original experiment artifacts pending commit to repository  
**Primary Component Spec Reference:** [Component Specification](./component_specification.md)

---

## 1. Objective

Evaluate candidate Python tabular data-processing libraries for cleaning, normalizing, and integrating place records with food safety inspection records:

- **Pandas** (`3.1.2` in the review environment)
- **Polars** (`1.44.2` in the review environment)
- **DuckDB** (`2.0.1` in the review environment)

---

## 2. Verified Synthetic Experiment Results

A team member executed the synthetic comparison script locally using:

```bash
python review.py all
```

Reported verified results:

| Metric | Pandas | Polars | DuckDB |
| --- | ---: | ---: | ---: |
| Output validation | PASS | PASS | PASS |
| Input place records | 8 | 8 | 8 |
| Cleaned place records | 6 | 6 | 6 |
| Missing price records | 2 | 2 | 2 |
| Places retained without inspection records | 2 | 2 | 2 |

All three implementations produced outputs matching the expected reference CSV.

> **Benchmark note:** Runtime speed and peak memory consumption were **not** measured in this experiment. No performance claims are made beyond functional correctness on the synthetic 8-row test case.

---

## 3. Technology Decision: Pandas

**Proposed selection for initial implementation:** `pandas` (`>=2.2`, compatible with `requires-python = ">=3.10"`).

### Rationale

- **Functional parity:** Demonstrated identical validated output against Polars and DuckDB on the synthetic cleaning and join workflow.
- **Team familiarity & readability:** Pandas' DataFrame API is already familiar across data science coursework and fits readable, modular Python functions (`clean_places`, `clean_inspections`, `search_places`).
- **Ecosystem compatibility:** Integrates directly with standard Python testing utilities, CSV/JSON I/O, and common Python UI/visualization tools without requiring SQL string generation or dual engine dependencies.
- **Minimal dependency footprint:** Keeping Polars and DuckDB out of core package dependencies avoids unnecessary installation weight while preserving clean module interfaces if an engine swap is needed later.

### Documented Drawbacks & Limitations

1. **In-memory execution model:** Pandas holds datasets in memory; memory usage can grow noticeably with string-heavy DataFrames at larger scales (the King County 2021+ inspection dataset has ~112,000+ rows, which fits comfortably in memory on modern laptops if unnecessary columns/copies are managed, though careless intermediate copies can add overhead).
2. **Nullable dtype & join-key pitfalls:** Pandas historically mixes `NaN`, `None`, and `pd.NA` across object/float columns, and naive joins can drop unmatched rows or coerce integer/postal IDs to floats if types are not explicitly normalized.
3. **Entity matching still required:** Real-world OpenStreetMap and King County datasets do not share a common primary key. None of the three libraries solves ambiguous business-name/address matching automatically; dedicated normalization and conservative matching rules are required in `data_processing.py` / `inspections.py`.
4. **Limitation of the synthetic experiment (not Pandas-specific):** The synthetic review dataset assumed a shared establishment identifier across tables. Real-world integration cannot rely on that assumption.

---

## 4. Missing Original Artifacts (To Be Supplied by Team)

The original Technology Review script, synthetic CSV files, and presentation slides are **not yet committed** to this repository. To preserve reproducibility and course documentation, the team should add the original files (without fabricating replacements) under `examples/technology_review/` and `docs/`:

- `examples/technology_review/review.py` — original comparison runner script
- `examples/technology_review/` — synthetic input CSV files, expected output CSV, and captured run output
- `examples/technology_review/requirements.txt` (or separate environment notes) — pinning `pandas==3.1.2`, `polars==1.44.2`, `duckdb==2.0.1` separately from the main package `pyproject.toml`
- `examples/technology_review/README.md` — exact reproduction instructions (`python review.py all`)
- `docs/` — Technology Review presentation slides (if the team decides to archive them in the repo)
