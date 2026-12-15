"""One identical, synthetic place-cleaning task in three engines.
Run: python review.py pandas | polars | duckdb | all
Each engine's canonical output is independently checked against expected.csv.
"""

import csv
import json
import sys
from pathlib import Path

BASE = Path(__file__).resolve().parent
PLACES = BASE / "places.csv"
INSPECTIONS = BASE / "inspections.csv"
FIELDS = ["place_id", "name", "category", "price", "inspection_status"]


def pandas_pipeline() -> tuple[str, str]:
    """Read synthetic CSV inputs with pandas and return the engine version and CSV text."""
    import pandas as pd

    p = pd.read_csv(PLACES, dtype="string")
    i = pd.read_csv(INSPECTIONS, dtype="string")
    for c in ["place_id", "name", "category"]:
        p[c] = p[c].str.strip()
    p["category"] = p["category"].str.lower()
    p["price"] = pd.to_numeric(
        p["price"].str.strip().str.replace("$", "", regex=False), errors="coerce"
    )
    p = p[p["place_id"].notna() & p["place_id"].ne("")].drop_duplicates("place_id", keep="first")
    p = p.merge(i, on="place_id", how="left", validate="one_to_one")
    p["inspection_status"] = (
        p["inspection_date"].notna().map({True: "record available", False: "no record"})
    )
    p = p[FIELDS].sort_values("place_id")
    return pd.__version__, p.to_csv(index=False)


def polars_pipeline() -> tuple[str, str]:
    """Read synthetic CSV inputs with polars and return the engine version and CSV text."""
    import polars as pl

    p = pl.read_csv(PLACES, infer_schema_length=0)
    i = pl.read_csv(INSPECTIONS, infer_schema_length=0)
    p = (
        p.with_columns(
            pl.col("place_id", "name").str.strip_chars(),
            pl.col("category").str.strip_chars().str.to_lowercase(),
            pl.col("price")
            .str.strip_chars()
            .str.replace_all("$", "", literal=True)
            .cast(pl.Float64, strict=False),
        )
        .filter(pl.col("place_id").is_not_null() & (pl.col("place_id") != ""))
        .unique(subset=["place_id"], keep="first", maintain_order=True)
    )
    p = (
        p.join(i, on="place_id", how="left", validate="1:1")
        .with_columns(
            pl.when(pl.col("inspection_date").is_not_null())
            .then(pl.lit("record available"))
            .otherwise(pl.lit("no record"))
            .alias("inspection_status")
        )
        .select(FIELDS)
        .sort("place_id")
    )
    return pl.__version__, p.write_csv()


def duckdb_pipeline() -> tuple[str, str]:
    """Read synthetic CSV inputs with duckdb and return the engine version and CSV text."""
    import io

    import duckdb

    with duckdb.connect() as db:
        result = db.execute(
            """
            WITH raw AS (
                SELECT row_number() OVER () AS input_order, *
                FROM read_csv(?, all_varchar=true, header=true)
            ), normalized AS (
                SELECT trim(place_id) AS place_id, trim(name) AS name,
                    lower(trim(category)) AS category,
                    try_cast(replace(trim(price), '$', '') AS DOUBLE) AS price,
                    input_order
                FROM raw WHERE nullif(trim(place_id), '') IS NOT NULL
            ), deduplicated AS (
                SELECT place_id, name, category, price FROM normalized
                QUALIFY row_number() OVER (PARTITION BY place_id ORDER BY input_order) = 1
            )
            SELECT p.*, CASE WHEN i.inspection_date IS NULL THEN 'no record'
                ELSE 'record available' END AS inspection_status
            FROM deduplicated p
            LEFT JOIN read_csv(?, all_varchar=true, header=true) i USING (place_id)
            ORDER BY place_id
        """,
            [str(PLACES), str(INSPECTIONS)],
        ).fetchall()
    out = io.StringIO()
    writer = csv.writer(out, lineterminator="\n")
    writer.writerow(FIELDS)
    writer.writerows(result)
    return duckdb.__version__, out.getvalue()


def canonical(text: str) -> list[dict]:
    """Normalize numeric fields in CSV text and return a new list of row dictionaries."""
    rows = list(csv.DictReader(text.splitlines()))
    for row in rows:
        row["price"] = float(row["price"]) if row["price"] else None
    return rows


def main() -> int:
    """Read the CLI engine selection, write checked CSVs and print JSON. Return an exit code."""
    engines = {"pandas": pandas_pipeline, "polars": polars_pipeline, "duckdb": duckdb_pipeline}
    choice = sys.argv[1] if len(sys.argv) > 1 else "all"
    expected = canonical((BASE / "expected.csv").read_text())
    results = {}
    for name in engines if choice == "all" else [choice]:
        try:
            version, output = engines[name]()
            rows = canonical(output)
            if rows != expected:
                raise ValueError(f"{name} output differs from the expected fixture")
            (BASE / f"{name}_output.csv").write_text(output)
            results[name] = {
                "version": version,
                "status": "PASS",
                "rows": len(rows),
                "missing_price": sum(r["price"] is None for r in rows),
                "no_record": sum(r["inspection_status"] == "no record" for r in rows),
            }
        except (ModuleNotFoundError, ValueError) as e:
            results[name] = {
                "status": "NOT RUN" if isinstance(e, ModuleNotFoundError) else "FAIL",
                "reason": str(e),
            }
    print(json.dumps(results, indent=2))
    return 0 if all(r["status"] == "PASS" for r in results.values()) else 1


if __name__ == "__main__":
    raise SystemExit(main())
