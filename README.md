# HealthKart Data Quality & SQL Repair Studio

Profiles messy customer data, shows side-by-side before/after diffs for every issue type, and produces a single DuckDB SQL query that cleans everything in one shot.

Built with Python + DuckDB + Streamlit. No external API calls, no cloud dependency - just run `run.bat` and it works.

---

## What it catches

| Issue | Example |
|---|---|
| Extra schema columns | `notes` column not in target spec |
| Boolean type drift | `Y`, `yes`, `1`, `0`, `FALSE` mixed in `is_active` |
| Date format mess | `15/05/2025`, `23.09.2024`, `12-Mar-2024` alongside ISO dates |
| Segment typos/casing | `PREMIUM`, `Enterprize`, `retail` -> normalized |
| Null in required field | Missing email, phone, city - row gets dropped |
| Duplicate customer IDs | Keeps latest signup_date / most active record |
| Out-of-domain country | `india`, `INDIA`, `SG` -> normalized or dropped |
| Broken email format | `user@@gmail.com`, `user.gmail.com` |
| Phone without prefix | `9876543210` -> `+91-9876543210` |

---

## Quick start (Windows)

Just double-click `run.bat` - it handles venv, pip install, data copy, and launches the app.

Or manually:

```bash
python -m venv .venv
.venv\Scripts\activate       # Windows
# source .venv/bin/activate  # Mac/Linux

pip install -r requirements.txt

# copy CSVs into place
mkdir data\raw data\reference
copy "customers_raw (1) (1).csv" data\raw\customers_raw.csv
copy "customers_reference (1) (1).csv" data\reference\customers_reference.csv

streamlit run src/app.py
```

App opens at `http://localhost:8501`.

To just regenerate the cleaned CSV without the UI:
```bash
python generate_cleaned_csv.py
```

---

## Project layout

```
├── run.bat                      # one-click Windows launcher
├── generate_cleaned_csv.py      # headless CSV export
├── requirements.txt
├── data/
│   ├── raw/customers_raw.csv
│   └── reference/
│       ├── customers_reference.csv
│       └── schema.json
├── src/
│   ├── app.py                   # Streamlit dashboard
│   ├── engine.py                # rule registry + SQL builder
│   └── rules/
│       ├── base.py              # abstract BaseRule
│       ├── schema_mismatch.py
│       ├── type_drift.py
│       ├── null_violation.py
│       ├── duplicate_key.py
│       ├── out_of_domain.py
│       └── format_inconsistency.py
└── tests/
    └── test_rules.py
```

---

## Adding a new rule

The engine uses a simple registry - adding a check doesn't touch existing code.

**1.** Create `src/rules/your_rule.py`, subclass `BaseRule`:

```python
class RangeCheckRule(BaseRule):
    @property
    def id(self): return "range_check"
    @property
    def name(self): return "Value Out of Range"
    @property
    def category(self): return "content"
    @property
    def description(self): return "Flags numeric values outside expected bounds."

    def analyze(self, con, raw_table, ref_table):
        rows = con.execute(
            f"SELECT customer_id, age FROM {raw_table}"
            " WHERE TRY_CAST(age AS INT) NOT BETWEEN 18 AND 100"
        ).fetchall()
        samples = [{"customer_id": r[0], "raw_value": r[1],
                    "proposed_value": "NULL", "description": "age out of range"} for r in rows]
        return {"is_violated": bool(rows), "failed_count": len(rows),
                "sample_rows": pd.DataFrame(samples)}

    def get_sql_repair_expressions(self):
        return {"age": "CASE WHEN TRY_CAST(age AS INT) BETWEEN 18 AND 100"
                       " THEN TRY_CAST(age AS INT) END"}
```

**2.** Add it to `RULES` in `src/engine.py`:

```python
from src.rules.your_rule import RangeCheckRule

RULES = [
    ...existing rules...,
    RangeCheckRule(),
]
```

Done - the dashboard, SQL generator, and report all pick it up.

---

## Tests

```bash
pytest
# or
python -m pytest -v
```

3 tests cover: rule registration, SQL structure validation, and end-to-end repair execution on dirty synthetic data.
