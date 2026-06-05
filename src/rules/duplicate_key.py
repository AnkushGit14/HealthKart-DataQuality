import pandas as pd
import duckdb
from src.rules.base import BaseRule


class DuplicateKeyRule(BaseRule):

    @property
    def id(self): return "duplicate_key"

    @property
    def name(self): return "Duplicate Primary Keys"

    @property
    def category(self): return "content"

    @property
    def description(self):
        return (
            "Detects customer_id values that appear more than once - common after CRM migrations. "
            "The repair keeps the row with the latest signup_date; ties go to the active record."
        )

    def analyze(self, con: duckdb.DuckDBPyConnection, raw_table: str, ref_table: str) -> dict:
        dup_ids = con.execute(f"""
            SELECT customer_id, COUNT(*) AS cnt
            FROM {raw_table}
            GROUP BY customer_id
            HAVING COUNT(*) > 1
        """).fetchall()

        if not dup_ids:
            empty = pd.DataFrame(columns=["customer_id", "raw_value", "proposed_value", "description"])
            return {"is_violated": False, "failed_count": 0, "sample_rows": empty}

        # excess rows that will be discarded after dedup
        failed_count = sum(cnt - 1 for _, cnt in dup_ids)

        # Pull sample rows for the first 10 duped IDs (display only)
        id_list = ", ".join(f"'{cid}'" for cid, _ in dup_ids[:10])
        sample_rows = con.execute(f"""
            SELECT customer_id, email, full_name, signup_date, is_active
            FROM {raw_table}
            WHERE customer_id IN ({id_list})
            ORDER BY customer_id, signup_date DESC
        """).fetchall()

        samples = [
            {
                "customer_id": row[0],
                "raw_value": f"email={row[1]}, name={row[2]}, date={row[3]}, active={row[4]}",
                "proposed_value": "keep latest / most active duplicate",
                "description": "customer_id appears more than once",
            }
            for row in sample_rows
        ]

        return {
            "is_violated": True,
            "failed_count": failed_count,
            "sample_rows": pd.DataFrame(samples),
        }

    def get_sql_repair_expressions(self) -> dict:
        # Dedup is done with ROW_NUMBER() in the CTE - no per-column expression needed
        return {}
