import pandas as pd
import duckdb
from src.rules.base import BaseRule


REQUIRED_COLS = [
    "customer_id", "email", "full_name", "phone",
    "signup_date", "country", "city", "segment", "is_active",
]


class NullViolationRule(BaseRule):

    @property
    def id(self): return "null_violation"

    @property
    def name(self): return "Null Value Violations"

    @property
    def category(self): return "content"

    @property
    def description(self):
        return "Finds rows where any mandatory column is missing. Those rows get dropped by the repair query."

    def analyze(self, con: duckdb.DuckDBPyConnection, raw_table: str, ref_table: str) -> dict:
        # Single query - one UNION ALL per required column - much cheaper than 9 separate round-trips
        union_parts = " UNION ALL ".join(
            f"SELECT customer_id, '{col}' AS col FROM {raw_table} WHERE {col} IS NULL"
            for col in REQUIRED_COLS
        )
        rows = con.execute(union_parts).fetchall()

        samples = [
            {
                "customer_id": cid if cid else "UNKNOWN",
                "raw_value": f"'{col_name}' is NULL",
                "proposed_value": "row gets dropped",
                "description": "mandatory field missing",
            }
            for cid, col_name in rows[:50]   # cap display at 50
        ]

        empty = pd.DataFrame(columns=["customer_id", "raw_value", "proposed_value", "description"])
        return {
            "is_violated": bool(rows),
            "failed_count": len(rows),
            "sample_rows": pd.DataFrame(samples) if samples else empty,
        }

    def get_sql_repair_expressions(self) -> dict:
        # Handled in the WHERE clause of filtered_nulls CTE - nothing to do per-column
        return {}
