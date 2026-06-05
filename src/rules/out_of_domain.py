import pandas as pd
import duckdb
from src.rules.base import BaseRule


VALID_CITIES = (
    "Jaipur", "Lucknow", "Mumbai", "Hyderabad", "Bengaluru",
    "Chennai", "Ahmedabad", "Delhi", "Pune", "Surat", "Chandigarh", "Indore",
)
CITY_SQL_LIST = ", ".join(f"'{c}'" for c in VALID_CITIES)

# normalize city: title-case the first letter, rest lowercase
CITY_NORM_EXPR = "UPPER(SUBSTR(TRIM(city), 1, 1)) || LOWER(SUBSTR(TRIM(city), 2))"


class OutOfDomainRule(BaseRule):

    @property
    def id(self): return "out_of_domain"

    @property
    def name(self): return "Out-of-Domain Values"

    @property
    def category(self): return "content"

    @property
    def description(self):
        return (
            "Country values are mapped to 2-letter ISO codes; anything unrecognised becomes NULL "
            "and gets dropped. City names are title-cased and checked against the 12-city reference list."
        )

    def analyze(self, con: duckdb.DuckDBPyConnection, raw_table: str, ref_table: str) -> dict:
        samples = []
        failed_count = 0

        # countries that can't be mapped to IN / US / UK / AE
        country_rows = con.execute(f"""
            SELECT customer_id, country
            FROM {raw_table}
            WHERE country IS NOT NULL
              AND TRIM(UPPER(country)) NOT IN ('IN', 'US', 'UK', 'AE')
              AND TRIM(LOWER(country)) NOT IN ('india', 'united states', 'usa', 'u.k.', 'united kingdom')
        """).fetchall()

        for cid, val in country_rows:
            failed_count += 1
            if len(samples) < 50:
                samples.append({
                    "customer_id": cid,
                    "raw_value": f"country = '{val}'",
                    "proposed_value": "NULL (unmappable country code)",
                    "description": f"'{val}' not in domain [IN, US, UK, AE]",
                })

        # cities that don't match the reference list after title-casing
        city_rows = con.execute(f"""
            SELECT customer_id, city
            FROM {raw_table}
            WHERE city IS NOT NULL
              AND ({CITY_NORM_EXPR}) NOT IN ({CITY_SQL_LIST})
        """).fetchall()

        for cid, val in city_rows:
            failed_count += 1
            if len(samples) < 50:
                samples.append({
                    "customer_id": cid,
                    "raw_value": f"city = '{val}'",
                    "proposed_value": "NULL (not in reference city list)",
                    "description": f"'{val}' not in the 12 allowed cities",
                })

        empty = pd.DataFrame(columns=["customer_id", "raw_value", "proposed_value", "description"])
        return {
            "is_violated": failed_count > 0,
            "failed_count": failed_count,
            "sample_rows": pd.DataFrame(samples) if samples else empty,
        }

    def get_sql_repair_expressions(self) -> dict:
        return {
            "country": """CASE
                WHEN TRIM(LOWER(country)) IN ('in', 'india')                       THEN 'IN'
                WHEN TRIM(LOWER(country)) IN ('us', 'usa', 'united states')        THEN 'US'
                WHEN TRIM(LOWER(country)) IN ('uk', 'u.k.', 'united kingdom')      THEN 'UK'
                WHEN TRIM(LOWER(country)) IN ('ae', 'uae', 'united arab emirates') THEN 'AE'
                ELSE NULL
            END""",
            "city": f"""CASE
                WHEN ({CITY_NORM_EXPR}) IN ({CITY_SQL_LIST})
                    THEN ({CITY_NORM_EXPR})
                ELSE NULL
            END""",
        }
