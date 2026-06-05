"""
Generate the cleaned output CSV from the actual raw HealthKart dataset.
Run from the project root:  python generate_cleaned_csv.py
"""
import sys
import os

sys.path.insert(0, os.path.dirname(__file__))

import duckdb
from src import engine

RAW_PATH = "data/raw/customers_raw.csv"
REF_PATH = "data/reference/customers_reference.csv"
OUTPUT_PATH = "repaired_customers.csv"

def main():
    con = duckdb.connect(":memory:")

    engine.load_data(con, RAW_PATH, "raw_table")
    engine.load_data(con, REF_PATH, "ref_table")

    raw_count = con.execute("SELECT COUNT(*) FROM raw_table").fetchone()[0]

    sql = engine.generate_repair_sql("raw_table")
    cleaned_df = con.execute(sql).fetch_df()

    print(f"Raw rows     : {raw_count}")
    print(f"Cleaned rows : {len(cleaned_df)}")
    print(f"Rows dropped : {raw_count - len(cleaned_df)}")
    print(f"Columns      : {list(cleaned_df.columns)}")
    print()
    print("Sample (first 5 rows):")
    print(cleaned_df.head(5).to_string(index=False))

    cleaned_df.to_csv(OUTPUT_PATH, index=False)
    print(f"\nSaved -> {OUTPUT_PATH}")

if __name__ == "__main__":
    main()
