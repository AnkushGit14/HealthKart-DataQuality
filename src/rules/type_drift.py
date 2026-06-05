import pandas as pd
import duckdb
import re
from datetime import datetime
from src.rules.base import BaseRule

class TypeDriftRule(BaseRule):
    @property
    def id(self) -> str:
        return "type_drift"

    @property
    def name(self) -> str:
        return "Data Type & Casing Drift"

    @property
    def category(self) -> str:
        return "content"

    @property
    def description(self) -> str:
        return "Detects values that drift from standard type forms: non-standard booleans, casing/typos in segments, and mixed date formats."

    def analyze(self, con: duckdb.DuckDBPyConnection, raw_table: str, ref_table: str) -> dict:
        is_violated = False
        failed_count = 0
        samples = []

        # boolean drift - anything that isn't a clean true/false
        active_drift = con.execute(f"""
            SELECT customer_id, is_active
            FROM {raw_table}
            WHERE is_active IS NOT NULL
              AND TRIM(LOWER(is_active)) NOT IN ('true', 'false')
        """).fetchall()

        for cid, val in active_drift:
            is_violated = True
            failed_count += 1
            v = str(val).strip().lower()
            proposed = "true" if v in ('1', 'y', 'yes', 't') else ("false" if v in ('0', 'no', 'f', 'n') else "NULL")
            if len(samples) < 50:
                samples.append({
                    "customer_id": cid,
                    "raw_value": f"is_active = '{val}'",
                    "proposed_value": f"is_active = '{proposed}'",
                    "description": "boolean type drift",
                })

        # segment - typos and mixed casing
        segment_drift = con.execute(f"""
            SELECT customer_id, segment
            FROM {raw_table}
            WHERE segment IS NOT NULL
              AND segment NOT IN ('retail', 'enterprise', 'premium')
        """).fetchall()

        for cid, val in segment_drift:
            is_violated = True
            failed_count += 1
            v = str(val).strip().lower()
            if v in ('enterprise', 'enterprize'):
                proposed = "enterprise"
            elif v in ('premium', 'primium'):
                proposed = "premium"
            elif v == 'retail':
                proposed = "retail"
            else:
                proposed = "NULL"
            if len(samples) < 50:
                samples.append({
                    "customer_id": cid,
                    "raw_value": f"segment = '{val}'",
                    "proposed_value": f"segment = '{proposed}'",
                    "description": "segment casing/typo drift",
                })

        # date - any format that isn't YYYY-MM-DD
        date_drift = con.execute(f"""
            SELECT customer_id, signup_date
            FROM {raw_table}
            WHERE signup_date IS NOT NULL
              AND (TRY_CAST(signup_date AS DATE) IS NULL
                   OR signup_date NOT SIMILAR TO '[0-9]{{4}}-[0-9]{{2}}-[0-9]{{2}}')
        """).fetchall()

        for cid, val in date_drift:
            is_violated = True
            failed_count += 1
            proposed = "NULL"
            for fmt in ('%Y-%m-%d', '%d/%m/%Y', '%m/%d/%Y', '%d.%m.%Y',
                        '%d-%b-%Y', '%Y/%m/%d', '%d-%m-%Y', '%d-%B-%Y'):
                try:
                    proposed = datetime.strptime(str(val).strip(), fmt).strftime('%Y-%m-%d')
                    break
                except ValueError:
                    continue
            if len(samples) < 50:
                samples.append({
                    "customer_id": cid,
                    "raw_value": f"signup_date = '{val}'",
                    "proposed_value": f"signup_date = '{proposed}'",
                    "description": "date format drift",
                })

        sample_df = pd.DataFrame(samples) if samples else pd.DataFrame(columns=["customer_id", "raw_value", "proposed_value", "description"])

        return {
            "is_violated": is_violated,
            "failed_count": failed_count,
            "sample_rows": sample_df
        }

    def get_sql_repair_expressions(self) -> dict:
        return {
            "is_active": """CASE 
                WHEN TRIM(LOWER(is_active)) IN ('true', '1', 'y', 'yes', 't') THEN TRUE
                WHEN TRIM(LOWER(is_active)) IN ('false', '0', 'no', 'f') THEN FALSE
                ELSE NULL
            END""",
            "segment": """CASE 
                WHEN TRIM(LOWER(segment)) IN ('retail') THEN 'retail'
                WHEN TRIM(LOWER(segment)) IN ('enterprise', 'enterprize') THEN 'enterprise'
                WHEN TRIM(LOWER(segment)) IN ('premium', 'primium') THEN 'premium'
                ELSE NULL
            END""",
            "signup_date": """COALESCE(
                TRY_CAST(signup_date AS DATE),
                TRY_STRPTIME(signup_date, '%d/%m/%Y'),
                TRY_STRPTIME(signup_date, '%m/%d/%Y'),
                TRY_STRPTIME(signup_date, '%d.%m.%Y'),
                TRY_STRPTIME(signup_date, '%d-%b-%Y'),
                TRY_STRPTIME(signup_date, '%Y/%m/%d'),
                TRY_STRPTIME(signup_date, '%d-%m-%Y'),
                TRY_STRPTIME(signup_date, '%d-%B-%Y')
            )"""
        }
