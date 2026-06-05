# Approach - HealthKart Data Engineering Assignment

## What I found in the raw data

Before writing any code I ran a quick scan on `customers_raw.csv` to understand what was actually broken. Here's what stood out:

**Schema**: The raw file has a `notes` column that doesn't exist in the target schema - probably a legacy CRM export artifact.

**Booleans**: `is_active` had at least 5 different representations: `true`, `false`, `Y`, `N`, `1`, `0`, `yes`, `no`. DuckDB's `TRY_CAST` handles ISO booleans fine but not these - needed explicit `CASE` mapping.

**Dates**: Three or four formats coexisting in `signup_date` - ISO `YYYY-MM-DD`, `DD/MM/YYYY`, `DD.MM.YYYY`, `DD-Mon-YYYY`, etc. The tricky part was DuckDB's `strptime` throws a hard error on format mismatch even inside `TRY_CAST`. Fixed by using `TRY_STRPTIME` instead, which returns NULL gracefully.

**Duplicates**: Several `customer_id` values appeared 2-3 times - classic symptom of merging multiple CRM exports. Strategy: keep the row with the latest `signup_date`, break ties by preferring the active record.

**Emails**: Two failure modes - `@@` doubles (`user@@gmail.com`) and missing `@` where someone put a dot (`user.gmail.com`). Fixed with `REGEXP_REPLACE`.

**Phones**: Either missing the country prefix entirely (`9876543210`) or formatted inconsistently (`+91 98765 43210`, `(+91)9876543210`). Stripped all non-digits then rebuilt as `+91-XXXXXXXXXX`.

**Countries**: Mix of `IN`, `india`, `INDIA`, `India` for the same country. Also had a few `SG` records with no valid city match - those ended up NULL and got filtered out downstream.

---

## Architecture decision

I built a **registry-based rule engine** rather than a monolithic cleaning script. The reason: a monolithic script is fast to write but a nightmare to maintain - when someone adds a new column or a new issue type, they're diffing spaghetti. With the registry pattern, each rule is self-contained: it knows how to *detect* its issue (the `analyze` method) and how to *fix* it in SQL (`get_sql_repair_expressions`).

The final SQL is assembled from these expressions into a three-stage CTE:

```
cleaned_data  -> per-column fixes (booleans, dates, emails, phones, etc.)
filtered_nulls -> drop rows where any required field is still NULL after repair
deduplicated  -> ROW_NUMBER() OVER PARTITION BY customer_id, keep row_num = 1
```

Using **DuckDB** specifically because it handles CSV ingestion natively, supports CTEs and window functions, and runs in-process (no server setup). All data stays in memory - fast even on 600k+ rows.

---

## Results

| | Count |
|---|---|
| Raw input rows | 600 |
| Rows surviving repair | **505** |
| Rows dropped (null/unrepairable) | 95 |

The 95 dropped rows were either missing a mandatory field after repair attempts, or had an out-of-domain country code that we couldn't map to a valid value.

---

## What I'd do with more time

- Add a confidence score per row (how many fields needed fixing?)
- Support YAML-driven rule config so non-engineers can tweak domain lists
- Add a `quarantine` output - rows that were dropped, with a reason column - so they can be manually reviewed instead of silently lost
- Parametrize the `REQUIRED_COLS` list from `schema.json` instead of hardcoding it

---

## How to run

```bash
run.bat          # Windows: sets up venv, installs deps, launches Streamlit at localhost:8501
pytest           # runs 3 unit tests covering registration, SQL structure, and e2e repair
python generate_cleaned_csv.py   # headless CSV export without the UI
```
