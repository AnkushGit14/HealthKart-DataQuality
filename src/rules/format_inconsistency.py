import re
import pandas as pd
import duckdb
from src.rules.base import BaseRule


class FormatInconsistencyRule(BaseRule):

    @property
    def id(self): return "format_inconsistency"

    @property
    def name(self): return "Format Inconsistencies"

    @property
    def category(self): return "content"

    @property
    def description(self):
        return (
            "Fixes malformed emails (double '@@', dot instead of '@' before known domains) "
            "and non-standard phone numbers (missing +91- prefix, extra spaces/brackets)."
        )

    def analyze(self, con: duckdb.DuckDBPyConnection, raw_table: str, ref_table: str) -> dict:
        samples = []
        failed_count = 0

        # emails that don't match the basic user@domain.tld pattern
        email_rows = con.execute(f"""
            SELECT customer_id, email
            FROM {raw_table}
            WHERE email IS NOT NULL
              AND (
                email NOT SIMILAR TO '^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\\.[A-Za-z]{{2,}}$'
                OR email LIKE '%@@%'
                OR email LIKE '% ' OR email LIKE ' %'
              )
        """).fetchall()

        for cid, val in email_rows:
            failed_count += 1
            v = str(val).strip()
            if "@@" in v:
                proposed = v.replace("@@", "@")
            elif "@" not in v:
                m = re.search(r'\.(gmail|yahoo|outlook|hotmail|rediffmail)\.com$', v, re.I)
                proposed = re.sub(rf'\.{m.group(1)}\.com$', f'@{m.group(1)}.com', v, flags=re.I) if m else "NULL"
            else:
                proposed = v
            if len(samples) < 50:
                samples.append({
                    "customer_id": cid,
                    "raw_value": f"email = '{val}'",
                    "proposed_value": f"email = '{proposed}'",
                    "description": "invalid email format",
                })

        # phones that don't already look like +91-XXXXXXXXXX
        phone_rows = con.execute(f"""
            SELECT customer_id, phone
            FROM {raw_table}
            WHERE phone IS NOT NULL
              AND phone NOT SIMILAR TO '^\\+91-[0-9]{{10}}$'
        """).fetchall()

        for cid, val in phone_rows:
            failed_count += 1
            digits = re.sub(r'[^0-9]', '', str(val))
            if len(digits) == 10:
                proposed = f"+91-{digits}"
            elif len(digits) == 12 and digits.startswith("91"):
                proposed = f"+91-{digits[2:]}"
            else:
                proposed = "NULL"
            if len(samples) < 50:
                samples.append({
                    "customer_id": cid,
                    "raw_value": f"phone = '{val}'",
                    "proposed_value": f"phone = '{proposed}'",
                    "description": "non-standard phone format",
                })

        empty = pd.DataFrame(columns=["customer_id", "raw_value", "proposed_value", "description"])
        return {
            "is_violated": failed_count > 0,
            "failed_count": failed_count,
            "sample_rows": pd.DataFrame(samples) if samples else empty,
        }

    def get_sql_repair_expressions(self) -> dict:
        return {
            "email": r"""CASE
                WHEN email IS NULL THEN NULL
                WHEN TRIM(email) LIKE '%@@%'
                    THEN REPLACE(TRIM(email), '@@', '@')
                WHEN TRIM(email) NOT LIKE '%@%'
                     AND REGEXP_MATCHES(TRIM(email), '\.(gmail|yahoo|outlook|hotmail|rediffmail)\.com$', 'i')
                    THEN REGEXP_REPLACE(TRIM(email), '\.(gmail|yahoo|outlook|hotmail|rediffmail)\.com$', '@\1.com', 'i')
                ELSE TRIM(email)
            END""",
            "phone": r"""CASE
                WHEN phone IS NULL THEN NULL
                WHEN LENGTH(REGEXP_REPLACE(phone, '[^0-9]', '', 'g')) = 10
                    THEN '+91-' || REGEXP_REPLACE(phone, '[^0-9]', '', 'g')
                WHEN LENGTH(REGEXP_REPLACE(phone, '[^0-9]', '', 'g')) = 12
                     AND REGEXP_REPLACE(phone, '[^0-9]', '', 'g') LIKE '91%'
                    THEN '+91-' || SUBSTR(REGEXP_REPLACE(phone, '[^0-9]', '', 'g'), 3)
                ELSE NULL
            END""",
        }
