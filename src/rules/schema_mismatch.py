import pandas as pd
import duckdb
from src.rules.base import BaseRule

class SchemaMismatchRule(BaseRule):
    @property
    def id(self) -> str:
        return "schema_mismatch"

    @property
    def name(self) -> str:
        return "Schema Column Mismatch"

    @property
    def category(self) -> str:
        return "schema"

    @property
    def description(self) -> str:
        return "Identifies columns present in the raw data that do not belong to the target schema, or columns missing entirely."

    def analyze(self, con: duckdb.DuckDBPyConnection, raw_table: str, ref_table: str) -> dict:
        # Get column names
        raw_cols = [r[0] for r in con.execute(f"DESCRIBE {raw_table}").fetchall()]
        ref_cols = [r[0] for r in con.execute(f"DESCRIBE {ref_table}").fetchall()]

        extra_cols = list(set(raw_cols) - set(ref_cols))
        missing_cols = list(set(ref_cols) - set(raw_cols))

        is_violated = len(extra_cols) > 0 or len(missing_cols) > 0
        failed_count = len(extra_cols) + len(missing_cols)

        samples = []
        for col in extra_cols:
            samples.append({
                "customer_id": "SCHEMA_LEVEL",
                "raw_value": f"Extra column found: {col}",
                "proposed_value": "Remove / Project out",
                "description": "Column not defined in target schema"
            })
        for col in missing_cols:
            samples.append({
                "customer_id": "SCHEMA_LEVEL",
                "raw_value": f"Missing column: {col}",
                "proposed_value": "Add column as NULL or default",
                "description": "Required column not present in raw file"
            })

        sample_df = pd.DataFrame(samples) if samples else pd.DataFrame(columns=["customer_id", "raw_value", "proposed_value", "description"])

        return {
            "is_violated": is_violated,
            "failed_count": failed_count,
            "sample_rows": sample_df
        }

    def get_sql_repair_expressions(self) -> dict:
        # Schema projection is handled by the main engine
        return {}
