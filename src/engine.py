import duckdb
import pandas as pd

from src.rules.base import BaseRule
from src.rules.schema_mismatch import SchemaMismatchRule
from src.rules.type_drift import TypeDriftRule
from src.rules.null_violation import NullViolationRule
from src.rules.duplicate_key import DuplicateKeyRule
from src.rules.out_of_domain import OutOfDomainRule
from src.rules.format_inconsistency import FormatInconsistencyRule

# To add a new check, just append it here - nothing else needs to change
RULES: list[BaseRule] = [
    SchemaMismatchRule(),
    TypeDriftRule(),
    NullViolationRule(),
    DuplicateKeyRule(),
    OutOfDomainRule(),
    FormatInconsistencyRule(),
]

TARGET_COLS = [
    "customer_id", "email", "full_name", "phone",
    "signup_date", "country", "city", "segment", "is_active",
]


def load_data(con: duckdb.DuckDBPyConnection, csv_path: str, table_name: str) -> None:
    # all_varchar=True keeps messy formats (dates, booleans) as-is so the rules can inspect them
    con.execute(
        f"CREATE OR REPLACE TABLE {table_name} AS "
        f"SELECT * FROM read_csv_auto('{csv_path}', all_varchar=True)"
    )


def run_profiler(con: duckdb.DuckDBPyConnection, raw_table: str, ref_table: str) -> dict:
    report = {}
    for rule in RULES:
        result = rule.analyze(con, raw_table, ref_table)
        report[rule.id] = {
            "name":        rule.name,
            "category":    rule.category,
            "description": rule.description,
            **result,          # is_violated, failed_count, sample_rows
        }
    return report


def generate_repair_sql(raw_table: str) -> str:
    # Merge all per-column expressions from every rule
    col_exprs: dict[str, str] = {}
    for rule in RULES:
        col_exprs.update(rule.get_sql_repair_expressions())

    # Build the SELECT list - use rule expression if available, else sensible defaults
    selects = []
    for col in TARGET_COLS:
        if col in col_exprs:
            selects.append(f"        {col_exprs[col]} AS {col}")
        elif col == "customer_id":
            selects.append("        TRIM(customer_id) AS customer_id")
        elif col == "full_name":
            # collapse multiple spaces that can appear from name padding
            selects.append(
                r"        TRIM(REGEXP_REPLACE(full_name, '\s+', ' ', 'g')) AS full_name"
            )
        else:
            selects.append(f"        TRIM({col}) AS {col}")

    not_null_check = " AND ".join(f"{c} IS NOT NULL" for c in TARGET_COLS)

    return f"""WITH cleaned_data AS (
    SELECT
{chr(10).join(f"{',' if i else ' '} {s.strip()}" if i else f"    {s.strip()}" for i, s in enumerate(selects))}
    FROM {raw_table}
),
filtered_nulls AS (
    SELECT * FROM cleaned_data
    WHERE {not_null_check}
),
deduplicated AS (
    SELECT *,
           ROW_NUMBER() OVER (
               PARTITION BY customer_id
               ORDER BY signup_date DESC, is_active DESC
           ) AS rn
    FROM filtered_nulls
)
SELECT {', '.join(TARGET_COLS)}
FROM deduplicated
WHERE rn = 1
ORDER BY customer_id;"""
