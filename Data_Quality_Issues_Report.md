# HealthKart Data Quality & SQL Repair Studio: Issues Report

**Developed By:** Ankush Jaiswal (Data Analyst)  
**Target Organization:** HealthKart  
**Dataset Analyzed:** `customers_raw (1) (1).csv` (600 rows)  
**Reference Schema:** `customers_reference (1) (1).csv` (60 rows)  

---

## 📊 Executive Summary

This report documents the findings of the automated profiling engine executed on the messy raw customer dataset against the target reference schema. Out of **600 raw records**, the profiling engine flagged **251 data quality issues** across 6 distinct validation categories. After executing our automated SQL repair pipeline, **505 clean records** successfully survived the cleanup.

| Metric | Count | Description |
| :--- | :---: | :--- |
| **Raw Input Rows** | 600 | Total records loaded from raw messy CSV |
| **Reference Rows** | 60 | Total records in target reference schema |
| **Issues Found** | 251 | Total schema and content-level violations |
| **Cleaned Output Rows** | 505 | Rows surviving schema and constraint validation |
| **Dropped / Quarantined Rows** | 95 | Rows excluded due to critical nulls or unrepairable domains |

---

## 🩺 Detailed Data Quality Findings

Below is the category-by-category breakdown of the issues identified, along with their severity, row counts, and the repair strategy implemented in our SQL pipeline.

### 🔍 Schema Column Mismatch
* **Category:** Schema-level
* **Status:** ❌ Violated
* **Affected Records/Columns:** 1
* **Description:** Identifies columns present in the raw data that do not belong to the target schema, or columns missing entirely.

#### **Proposed Repair Strategy:**
- Project out the extra `notes` column during ingestion to align with the target schema shape.

#### **Sample Violations and Proposed Fixes:**
| customer_id | raw_value | proposed_value | description |
| --- | --- | --- | --- |
| SCHEMA_LEVEL | Extra column found: notes | Remove / Project out | Column not defined in target schema |


---

### 🔍 Data Type & Casing Drift
* **Category:** Content-level
* **Status:** ❌ Violated
* **Affected Records/Columns:** 77
* **Description:** Detects values that drift from standard type forms: non-standard booleans, casing/typos in segments, and mixed date formats.

#### **Proposed Repair Strategy:**
- Casing normalization for segment flags (e.g., `enterprize` -> `enterprise`).
- Standardize active booleans (`Y`, `yes`, `1` -> `TRUE` and `N`, `no`, `0` -> `FALSE`).
- Multi-format date parsing to normalize mixed signup dates (`DD/MM/YYYY`, `DD-Mon-YYYY`) into ISO `YYYY-MM-DD` standard.

#### **Sample Violations and Proposed Fixes:**
| customer_id | raw_value | proposed_value | description |
| --- | --- | --- | --- |
| C200365 | is_active = 'Y' | is_active = 'true' | boolean type drift |
| C200410 | is_active = 'no' | is_active = 'false' | boolean type drift |
| C200330 | is_active = 'no' | is_active = 'false' | boolean type drift |
| C200390 | is_active = 'no' | is_active = 'false' | boolean type drift |
| C200296 | is_active = '1' | is_active = 'true' | boolean type drift |


---

### 🔍 Null Value Violations
* **Category:** Content-level
* **Status:** ❌ Violated
* **Affected Records/Columns:** 25
* **Description:** Finds rows where any mandatory column is missing. Those rows get dropped by the repair query.

#### **Proposed Repair Strategy:**
- Identify critical missing required fields (like `email`).
- Exclude rows containing null values in mandatory columns post-repair attempts.

#### **Sample Violations and Proposed Fixes:**
| customer_id | raw_value | proposed_value | description |
| --- | --- | --- | --- |
| C200317 | 'email' is NULL | row gets dropped | mandatory field missing |
| C200429 | 'email' is NULL | row gets dropped | mandatory field missing |
| C200364 | 'full_name' is NULL | row gets dropped | mandatory field missing |
| C200508 | 'full_name' is NULL | row gets dropped | mandatory field missing |
| C200493 | 'full_name' is NULL | row gets dropped | mandatory field missing |


---

### 🔍 Duplicate Primary Keys
* **Category:** Content-level
* **Status:** ❌ Violated
* **Affected Records/Columns:** 15
* **Description:** Detects customer_id values that appear more than once - common after CRM migrations. The repair keeps the row with the latest signup_date; ties go to the active record.

#### **Proposed Repair Strategy:**
- Use SQL window functions `ROW_NUMBER() OVER (PARTITION BY customer_id ORDER BY signup_date DESC, is_active DESC)` to deduplicate `customer_id` rows, prioritizing the latest and active profiles.

#### **Sample Violations and Proposed Fixes:**
| customer_id | raw_value | proposed_value | description |
| --- | --- | --- | --- |
| C200165 | email=tara.malhotra73@yahoo.com, name=Tara Malhotra, date=2025-05-16, active=true | keep latest / most active duplicate | customer_id appears more than once |
| C200165 | email=saanvi.kumar71@yahoo.com, name=Saanvi Kumar, date=2024-01-16, active=FALSE | keep latest / most active duplicate | customer_id appears more than once |
| C200238 | email=anika.chopra9@gmail.com, name=Anika Chopra, date=2025-09-21, active=false | keep latest / most active duplicate | customer_id appears more than once |
| C200238 | email=ananya.rao80@outlook.com, name=Ananya Rao, date=2024-08-11, active=true | keep latest / most active duplicate | customer_id appears more than once |
| C200305 | email=arjun.malhotra12@yahoo.com, name=Arjun Malhotra, date=2025-07-04, active=false | keep latest / most active duplicate | customer_id appears more than once |


---

### 🔍 Out-of-Domain Values
* **Category:** Content-level
* **Status:** ❌ Violated
* **Affected Records/Columns:** 64
* **Description:** Country values are mapped to 2-letter ISO codes; anything unrecognised becomes NULL and gets dropped. City names are title-cased and checked against the 12-city reference list.

#### **Proposed Repair Strategy:**
- Perform lookup matches against reference data domains.
- Normalize country aliases to standard two-letter codes (e.g. `India` -> `IN`).
- Casing alignment for city names (capitalized first letter).
- Flag and set out-of-domain rows (like `Singapore` with invalid cities) to `NULL` to trigger downstream quarantine filtering.

#### **Sample Violations and Proposed Fixes:**
| customer_id | raw_value | proposed_value | description |
| --- | --- | --- | --- |
| C200454 | country = 'SG' | NULL (unmappable country code) | 'SG' not in domain [IN, US, UK, AE] |
| C200583 | country = 'SG' | NULL (unmappable country code) | 'SG' not in domain [IN, US, UK, AE] |
| C200487 | country = 'SG' | NULL (unmappable country code) | 'SG' not in domain [IN, US, UK, AE] |
| C200190 | country = 'SG' | NULL (unmappable country code) | 'SG' not in domain [IN, US, UK, AE] |
| C200210 | country = 'SG' | NULL (unmappable country code) | 'SG' not in domain [IN, US, UK, AE] |


---

### 🔍 Format Inconsistencies
* **Category:** Content-level
* **Status:** ❌ Violated
* **Affected Records/Columns:** 69
* **Description:** Fixes malformed emails (double '@@', dot instead of '@' before known domains) and non-standard phone numbers (missing +91- prefix, extra spaces/brackets).

#### **Proposed Repair Strategy:**
- Format emails to standard layout (fixing duplicate `@` symbols or inserting missing `@` before domain).
- Normalize phone formatting by stripping non-digit characters and standardizing to `+91-XXXXXXXXXX` format.

#### **Sample Violations and Proposed Fixes:**
| customer_id | raw_value | proposed_value | description |
| --- | --- | --- | --- |
| C200574 | email = 'neha.mehta89@@yahoo.com' | email = 'neha.mehta89@yahoo.com' | invalid email format |
| C200337 | email = 'priya.iyer30.yahoo.com' | email = 'priya.iyer30@yahoo.com' | invalid email format |
| C200521 | email = 'arjun.bansal26.gmail.com' | email = 'arjun.bansal26@gmail.com' | invalid email format |
| C200187 | email = 'krishna.joshi24' | email = 'NULL' | invalid email format |
| C200539 | email = 'neha.nair64.hotmail.com' | email = 'neha.nair64@hotmail.com' | invalid email format |


---

## 🛠️ Generated SQL Repair Script (DuckDB Dialect)

The profiling engine automatically compiles these individual cleaning steps into a single, optimized CTE query. This query runs in-memory and can be deployed directly into a production ETL pipeline:

```sql
WITH cleaned_data AS (
    SELECT
    TRIM(customer_id) AS customer_id
, CASE
                WHEN email IS NULL THEN NULL
                WHEN TRIM(email) LIKE '%@@%'
                    THEN REPLACE(TRIM(email), '@@', '@')
                WHEN TRIM(email) NOT LIKE '%@%'
                     AND REGEXP_MATCHES(TRIM(email), '\.(gmail|yahoo|outlook|hotmail|rediffmail)\.com$', 'i')
                    THEN REGEXP_REPLACE(TRIM(email), '\.(gmail|yahoo|outlook|hotmail|rediffmail)\.com$', '@\1.com', 'i')
                ELSE TRIM(email)
            END AS email
, TRIM(REGEXP_REPLACE(full_name, '\s+', ' ', 'g')) AS full_name
, CASE
                WHEN phone IS NULL THEN NULL
                WHEN LENGTH(REGEXP_REPLACE(phone, '[^0-9]', '', 'g')) = 10
                    THEN '+91-' || REGEXP_REPLACE(phone, '[^0-9]', '', 'g')
                WHEN LENGTH(REGEXP_REPLACE(phone, '[^0-9]', '', 'g')) = 12
                     AND REGEXP_REPLACE(phone, '[^0-9]', '', 'g') LIKE '91%'
                    THEN '+91-' || SUBSTR(REGEXP_REPLACE(phone, '[^0-9]', '', 'g'), 3)
                ELSE NULL
            END AS phone
, COALESCE(
                TRY_CAST(signup_date AS DATE),
                TRY_STRPTIME(signup_date, '%d/%m/%Y'),
                TRY_STRPTIME(signup_date, '%m/%d/%Y'),
                TRY_STRPTIME(signup_date, '%d.%m.%Y'),
                TRY_STRPTIME(signup_date, '%d-%b-%Y'),
                TRY_STRPTIME(signup_date, '%Y/%m/%d'),
                TRY_STRPTIME(signup_date, '%d-%m-%Y'),
                TRY_STRPTIME(signup_date, '%d-%B-%Y')
            ) AS signup_date
, CASE
                WHEN TRIM(LOWER(country)) IN ('in', 'india')                       THEN 'IN'
                WHEN TRIM(LOWER(country)) IN ('us', 'usa', 'united states')        THEN 'US'
                WHEN TRIM(LOWER(country)) IN ('uk', 'u.k.', 'united kingdom')      THEN 'UK'
                WHEN TRIM(LOWER(country)) IN ('ae', 'uae', 'united arab emirates') THEN 'AE'
                ELSE NULL
            END AS country
, CASE
                WHEN (UPPER(SUBSTR(TRIM(city), 1, 1)) || LOWER(SUBSTR(TRIM(city), 2))) IN ('Jaipur', 'Lucknow', 'Mumbai', 'Hyderabad', 'Bengaluru', 'Chennai', 'Ahmedabad', 'Delhi', 'Pune', 'Surat', 'Chandigarh', 'Indore')
                    THEN (UPPER(SUBSTR(TRIM(city), 1, 1)) || LOWER(SUBSTR(TRIM(city), 2)))
                ELSE NULL
            END AS city
, CASE 
                WHEN TRIM(LOWER(segment)) IN ('retail') THEN 'retail'
                WHEN TRIM(LOWER(segment)) IN ('enterprise', 'enterprize') THEN 'enterprise'
                WHEN TRIM(LOWER(segment)) IN ('premium', 'primium') THEN 'premium'
                ELSE NULL
            END AS segment
, CASE 
                WHEN TRIM(LOWER(is_active)) IN ('true', '1', 'y', 'yes', 't') THEN TRUE
                WHEN TRIM(LOWER(is_active)) IN ('false', '0', 'no', 'f') THEN FALSE
                ELSE NULL
            END AS is_active
    FROM raw_table
),
filtered_nulls AS (
    SELECT * FROM cleaned_data
    WHERE customer_id IS NOT NULL AND email IS NOT NULL AND full_name IS NOT NULL AND phone IS NOT NULL AND signup_date IS NOT NULL AND country IS NOT NULL AND city IS NOT NULL AND segment IS NOT NULL AND is_active IS NOT NULL
),
deduplicated AS (
    SELECT *,
           ROW_NUMBER() OVER (
               PARTITION BY customer_id
               ORDER BY signup_date DESC, is_active DESC
           ) AS rn
    FROM filtered_nulls
)
SELECT customer_id, email, full_name, phone, signup_date, country, city, segment, is_active
FROM deduplicated
WHERE rn = 1
ORDER BY customer_id;
```
