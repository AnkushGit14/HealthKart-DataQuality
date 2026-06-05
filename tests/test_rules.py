import pytest
import duckdb
import pandas as pd
from src import engine


def test_rules_registration():
    """All 6 rule classes should be registered in the engine."""
    ids = [r.id for r in engine.RULES]
    for expected in ["schema_mismatch", "type_drift", "null_violation",
                     "duplicate_key", "out_of_domain", "format_inconsistency"]:
        assert expected in ids, f"Rule '{expected}' missing from RULES registry"


def test_sql_repair_generation():
    """Generated SQL must contain all required CTE stages and dedup logic."""
    sql = engine.generate_repair_sql("raw_table")
    # Check structural CTEs
    assert "cleaned_data AS (" in sql
    assert "filtered_nulls AS (" in sql
    assert "deduplicated AS (" in sql
    # ROW_NUMBER can be split across lines - just check the key parts exist
    assert "ROW_NUMBER() OVER" in sql
    assert "PARTITION BY customer_id" in sql
    assert "WHERE rn = 1" in sql or "WHERE row_num = 1" in sql


def test_data_repair_execution():
    """
    Inserts 9 messy rows (covering all 6 issue types) into an in-memory DuckDB table,
    runs the generated repair SQL, and asserts specific rows are cleaned correctly.

    Expected survivors after repair:
      C001 - deduped to the newer record
      C002 - boolean Y normalized to True
      C003 - double-@@ fixed in email
      C004 - bare 10-digit phone gets +91- prefix
      C005 - DD/MM/YYYY date reformatted to ISO
      C008 - 'enterprize' typo corrected to 'enterprise'

    Dropped:
      C006 - NULL email (mandatory field missing)
      C007 - country 'SG' not in domain -> maps to NULL -> dropped
    """
    con = duckdb.connect(database=":memory:")

    con.execute("""
        CREATE TABLE mock_raw (
            customer_id VARCHAR, email VARCHAR, full_name VARCHAR,
            phone VARCHAR, signup_date VARCHAR, country VARCHAR,
            city VARCHAR, segment VARCHAR, is_active VARCHAR, notes VARCHAR
        )
    """)

    con.execute("""
        INSERT INTO mock_raw VALUES
        -- clean baseline for C001 (older date - should lose dedup)
        ('C001', 'alpha@gmail.com',       'Alpha Customer',     '+91-1234567890', '2025-01-01', 'IN', 'Mumbai',   'retail',     'true',  'legacy'),
        -- newer duplicate of C001 - this one should survive
        ('C001', 'alpha.newer@gmail.com', 'Alpha Customer New', '+91-1234567890', '2025-01-15', 'IN', 'Mumbai',   'retail',     'true',  'newer'),
        -- C002: is_active = 'Y' should normalize to True
        ('C002', 'beta@gmail.com',        'Beta Customer',      '+91-1234567891', '2025-02-02', 'US', 'Delhi',    'premium',    'Y',     ''),
        -- C003: double-@@ email
        ('C003', 'gamma@@yahoo.com',      'Gamma Customer',     '+91-1234567892', '2025-03-03', 'UK', 'Jaipur',   'retail',     'false', ''),
        -- C004: bare 10-digit phone
        ('C004', 'delta@gmail.com',       'Delta Customer',     '9876543210',     '2025-04-04', 'IN', 'Chennai',  'enterprise', 'true',  ''),
        -- C005: date in DD/MM/YYYY format
        ('C005', 'epsilon@outlook.com',   'Epsilon Customer',   '+91-1234567894', '15/05/2025', 'AE', 'Lucknow',  'retail',     'true',  ''),
        -- C006: NULL email -> row gets dropped
        ('C006', NULL,                    'Null Email',         '+91-1234567895', '2025-06-06', 'IN', 'Surat',    'retail',     'true',  ''),
        -- C007: country 'SG' out of domain -> maps to NULL -> dropped
        ('C007', 'zeta@gmail.com',        'OOD Country',        '+91-1234567896', '2025-07-07', 'SG', 'Indore',   'retail',     'true',  ''),
        -- C008: segment typo 'enterprize' -> 'enterprise'
        ('C008', 'eta@gmail.com',         'Eta Typo',           '+91-1234567897', '2025-08-08', 'IN', 'Pune',     'enterprize', 'true',  '')
    """)

    cleaned = con.execute(engine.generate_repair_sql("mock_raw")).fetch_df()

    # 6 rows should survive
    assert len(cleaned) == 6, f"Expected 6 rows, got {len(cleaned)}"

    c001 = cleaned[cleaned["customer_id"] == "C001"].iloc[0]
    assert c001["email"] == "alpha.newer@gmail.com", "Dedup should keep the newer record"

    c002 = cleaned[cleaned["customer_id"] == "C002"].iloc[0]
    assert c002["is_active"] == True, "is_active 'Y' should normalize to True"

    c003 = cleaned[cleaned["customer_id"] == "C003"].iloc[0]
    assert c003["email"] == "gamma@yahoo.com", "Double @@ should be collapsed to @"

    c004 = cleaned[cleaned["customer_id"] == "C004"].iloc[0]
    assert c004["phone"] == "+91-9876543210", "10-digit phone should gain +91- prefix"

    c005 = cleaned[cleaned["customer_id"] == "C005"].iloc[0]
    assert str(c005["signup_date"]).startswith("2025-05-15"), "DD/MM/YYYY date not converted"

    c008 = cleaned[cleaned["customer_id"] == "C008"].iloc[0]
    assert c008["segment"] == "enterprise", "Typo 'enterprize' should be corrected"
