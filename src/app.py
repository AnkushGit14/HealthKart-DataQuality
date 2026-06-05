import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import streamlit as st
import pandas as pd
import duckdb
import json
from src import engine

st.set_page_config(
    page_title="Data Quality & SQL Repair Studio",
    page_icon="⚡",
    layout="wide",
    initial_sidebar_state="expanded"
)

st.markdown("""
<link href="https://fonts.googleapis.com/css2?family=Outfit:wght@300;400;600;700&display=swap" rel="stylesheet">
<style>
    html, body, [class*="css"] { font-family: 'Outfit', sans-serif; }

    .hero-container {
        background: linear-gradient(135deg, #0f172a 0%, #1e1b4b 100%);
        border-radius: 16px;
        padding: 32px;
        margin-bottom: 24px;
        border: 1px solid #312e81;
        box-shadow: 0 10px 15px -3px rgba(0,0,0,0.3);
    }
    .hero-title  { color: #f8fafc; font-size: 2.5rem; font-weight: 700; margin-bottom: 8px; }
    .hero-subtitle { color: #cbd5e1; font-size: 1.1rem; font-weight: 300; }

    .metric-card {
        background-color: #1e293b;
        border: 1px solid #334155;
        border-radius: 12px;
        padding: 20px;
        text-align: center;
        transition: transform 0.2s ease, border-color 0.2s ease;
    }
    .metric-card:hover { transform: translateY(-2px); border-color: #10b981; }
    .metric-value  { font-size: 2rem; font-weight: 700; color: #10b981; margin-bottom: 4px; }
    .metric-label  { font-size: 0.9rem; color: #94a3b8; font-weight: 600;
                     text-transform: uppercase; letter-spacing: 0.05em; }
    .metric-desc   { font-size: 0.75rem; color: #64748b; margin-top: 4px; }

    .section-header {
        font-size: 1.4rem; font-weight: 600; color: #f8fafc;
        margin-top: 24px; margin-bottom: 12px;
        border-left: 4px solid #10b981; padding-left: 12px;
    }
    div[data-testid="stCodeBlock"] {
        border-radius: 10px; border: 1px solid #334155;
        box-shadow: 0 4px 6px -1px rgba(0,0,0,0.15);
    }
</style>
""", unsafe_allow_html=True)

DEFAULT_RAW    = "data/raw/customers_raw.csv"
DEFAULT_REF    = "data/reference/customers_reference.csv"
DEFAULT_SCHEMA = "data/reference/schema.json"


# Cache the DuckDB connection so it survives re-runs without re-loading everything
@st.cache_resource
def get_connection(raw_path: str, ref_path: str, raw_mtime: float, ref_mtime: float) -> duckdb.DuckDBPyConnection:
    con = duckdb.connect(database=":memory:")
    engine.load_data(con, raw_path, "raw_table")
    engine.load_data(con, ref_path, "ref_table")
    return con


@st.cache_data
def run_analysis(_con: duckdb.DuckDBPyConnection, raw_mtime: float, ref_mtime: float) -> dict:
    return engine.run_profiler(_con, "raw_table", "ref_table")


@st.cache_data
def run_repair(_con: duckdb.DuckDBPyConnection, raw_mtime: float, ref_mtime: float) -> pd.DataFrame:
    sql = engine.generate_repair_sql("raw_table")
    return _con.execute(sql).fetch_df(), sql


# Sidebar - file upload or use defaults
if "processed" not in st.session_state:
    st.session_state.processed = False
if "last_raw_file" not in st.session_state:
    st.session_state.last_raw_file = None
if "last_ref_file" not in st.session_state:
    st.session_state.last_ref_file = None

st.sidebar.title("Configuration")
st.sidebar.caption("Upload custom files, or leave blank to use the default HealthKart dataset.")

raw_file = st.sidebar.file_uploader("Raw CSV (messy input)", type="csv")
ref_file  = st.sidebar.file_uploader("Reference CSV (target schema)", type="csv")

# Detect changes in uploaded files to prompt for re-processing
current_raw = raw_file.name if raw_file else None
current_ref = ref_file.name if ref_file else None

if current_raw != st.session_state.last_raw_file or current_ref != st.session_state.last_ref_file:
    st.session_state.processed = False
    st.session_state.last_raw_file = current_raw
    st.session_state.last_ref_file = current_ref

# Process Button
st.sidebar.markdown("<br>", unsafe_allow_html=True)
if st.sidebar.button("Process Data", type="primary", use_container_width=True):
    st.session_state.processed = True

# Developer Profile
st.sidebar.markdown("""
<div style="background-color: #1e293b; border: 1px solid #334155; border-radius: 8px; padding: 12px; margin-top: 24px; font-family: 'Outfit', sans-serif;">
    <div style="font-size: 0.7rem; color: #10b981; font-weight: 700; text-transform: uppercase; letter-spacing: 0.05em; margin-bottom: 6px;">Developed By</div>
    <div style="font-size: 1.05rem; color: #f8fafc; font-weight: 600; margin-bottom: 2px;">Ankush Jaiswal</div>
    <div style="font-size: 0.8rem; color: #94a3b8; margin-bottom: 8px;">Data Analyst</div>
    <div style="border-top: 1px solid #334155; padding-top: 8px; display: flex; flex-wrap: wrap; gap: 4px;">
        <span style="background-color: #0f172a; padding: 2px 6px; border-radius: 4px; font-size: 0.65rem; color: #cbd5e1; border: 1px solid #334155;">SQL</span>
        <span style="background-color: #0f172a; padding: 2px 6px; border-radius: 4px; font-size: 0.65rem; color: #cbd5e1; border: 1px solid #334155;">Python</span>
        <span style="background-color: #0f172a; padding: 2px 6px; border-radius: 4px; font-size: 0.65rem; color: #cbd5e1; border: 1px solid #334155;">ETL</span>
        <span style="background-color: #0f172a; padding: 2px 6px; border-radius: 4px; font-size: 0.65rem; color: #cbd5e1; border: 1px solid #334155;">Snowflake</span>
        <span style="background-color: #0f172a; padding: 2px 6px; border-radius: 4px; font-size: 0.65rem; color: #cbd5e1; border: 1px solid #334155;">AI/ML</span>
    </div>
</div>
""", unsafe_allow_html=True)

raw_path, ref_path = DEFAULT_RAW, DEFAULT_REF

if raw_file:
    os.makedirs("data/tmp", exist_ok=True)
    raw_path = "data/tmp/uploaded_raw.csv"
    with open(raw_path, "wb") as f:
        f.write(raw_file.getbuffer())

if ref_file:
    os.makedirs("data/tmp", exist_ok=True)
    ref_path = "data/tmp/uploaded_ref.csv"
    with open(ref_path, "wb") as f:
        f.write(ref_file.getbuffer())

# Load schema spec
schema_data = {}
if os.path.exists(DEFAULT_SCHEMA):
    with open(DEFAULT_SCHEMA) as f:
        schema_data = json.load(f)

# Hero banner
st.markdown("""
<div class="hero-container">
    <div class="hero-title">⚡ Data Quality &amp; SQL Repair Studio</div>
    <div class="hero-subtitle">
        Profile messy datasets, get side-by-side fix previews, and export a
        single DuckDB SQL query that repairs everything in one shot.
    </div>
</div>
""", unsafe_allow_html=True)

# Prompt user to process data if they haven't clicked the button
if not st.session_state.processed:
    st.markdown("""
    <div style="background-color: #1e293b; border: 1px dashed #475569; border-radius: 12px; padding: 40px; text-align: center; margin-top: 20px;">
        <h3 style="color: #f8fafc; font-size: 1.5rem; margin-bottom: 12px; font-weight: 600;">Ready to Profile &amp; Repair</h3>
        <p style="color: #94a3b8; max-width: 500px; margin: 0 auto 24px auto; line-height: 1.6;">
            Upload your messy raw CSV and target reference CSV in the sidebar configuration panel, then click <strong>Process Data</strong> to analyze and fix all data quality anomalies.
        </p>
        <div style="display: flex; justify-content: center; gap: 16px;">
            <span style="background-color: #0f172a; border: 1px solid #334155; border-radius: 20px; padding: 6px 16px; font-size: 0.85rem; color: #cbd5e1;">1. Upload raw dataset</span>
            <span style="background-color: #0f172a; border: 1px solid #334155; border-radius: 20px; padding: 6px 16px; font-size: 0.85rem; color: #cbd5e1;">2. Upload target schema</span>
            <span style="background-color: #0f172a; border: 1px solid #334155; border-radius: 20px; padding: 6px 16px; font-size: 0.85rem; color: #cbd5e1;">3. Click Process Data</span>
        </div>
    </div>
    """, unsafe_allow_html=True)
    st.stop()



# Boot the connection (cached)
try:
    raw_mtime = os.path.getmtime(raw_path) if os.path.exists(raw_path) else 0.0
    ref_mtime = os.path.getmtime(ref_path) if os.path.exists(ref_path) else 0.0
    con = get_connection(raw_path, ref_path, raw_mtime, ref_mtime)
except Exception as e:
    st.error(f"Could not load CSV files: {e}")
    st.stop()

raw_count  = con.execute("SELECT COUNT(*) FROM raw_table").fetchone()[0]
ref_count  = con.execute("SELECT COUNT(*) FROM ref_table").fetchone()[0]
raw_cols   = [r[0] for r in con.execute("DESCRIBE raw_table").fetchall()]
ref_cols   = [r[0] for r in con.execute("DESCRIBE ref_table").fetchall()]

report               = run_analysis(con, raw_mtime, ref_mtime)
total_issues         = sum(r["failed_count"] for r in report.values())
schema_violations    = report["schema_mismatch"]["failed_count"]

cleaned_df = pd.DataFrame()
repair_sql = ""
try:
    cleaned_df, repair_sql = run_repair(con, raw_mtime, ref_mtime)
except Exception as e:
    st.error(f"Repair SQL failed to execute: {e}")

cleaned_count = len(cleaned_df)
# Top metrics row
c1, c2, c3, c4 = st.columns(4)
with c1:
    st.markdown(f"""
    <div class="metric-card">
        <div class="metric-value">{raw_count}</div>
        <div class="metric-label">Raw Rows</div>
        <div class="metric-desc">{len(raw_cols)} columns in file</div>
    </div>""", unsafe_allow_html=True)
with c2:
    st.markdown(f"""
    <div class="metric-card">
        <div class="metric-value">{ref_count}</div>
        <div class="metric-label">Reference Rows</div>
        <div class="metric-desc">{len(ref_cols)} target columns</div>
    </div>""", unsafe_allow_html=True)
with c3:
    issue_color = "#ef4444" if total_issues else "#10b981"
    st.markdown(f"""
    <div class="metric-card" style="border-color:{issue_color}">
        <div class="metric-value" style="color:{issue_color}">{total_issues}</div>
        <div class="metric-label">Issues Found</div>
        <div class="metric-desc">{schema_violations} schema &bull; {total_issues - schema_violations} content</div>
    </div>""", unsafe_allow_html=True)
with c4:
    st.markdown(f"""
    <div class="metric-card">
        <div class="metric-value" style="color:#6366f1">{cleaned_count}</div>
        <div class="metric-label">Clean Rows</div>
        <div class="metric-desc">after dedup &amp; null filter</div>
    </div>""", unsafe_allow_html=True)

tab1, tab2, tab3, tab4 = st.tabs([
    "📂 Dataset Preview",
    "🩺 Quality Report",
    "🛠️ SQL Repair Studio",
    "📚 Add a New Rule",
])

with tab1:
    st.markdown('<div class="section-header">Raw Dataset (messy input)</div>', unsafe_allow_html=True)
    st.dataframe(con.execute("SELECT * FROM raw_table LIMIT 100").fetch_df(), use_container_width=True)

    st.markdown('<div class="section-header">Reference Dataset (clean target)</div>', unsafe_allow_html=True)
    st.dataframe(con.execute("SELECT * FROM ref_table").fetch_df(), use_container_width=True)

    if schema_data:
        st.markdown('<div class="section-header">Schema constraints</div>', unsafe_allow_html=True)
        st.json(schema_data)

with tab2:
    sh = '<div class="section-header">'

    st.markdown(f'{sh}Schema-level issues</div>', unsafe_allow_html=True)
    schema_rules = [r for r in report.values() if r["category"] == "schema"]
    any_schema   = any(r["is_violated"] for r in schema_rules)

    for r in schema_rules:
        if not r["is_violated"]:
            continue
        with st.expander(f"⚠️  {r['name']} - {r['failed_count']} column(s)", expanded=True):
            st.caption(r["description"])
            st.dataframe(r["sample_rows"], use_container_width=True, hide_index=True)

    if not any_schema:
        st.success("Schema looks fine - columns match the target spec.")

    st.markdown(f'{sh}Content-level issues</div>', unsafe_allow_html=True)
    content_rules = [r for r in report.values() if r["category"] == "content"]
    any_content   = any(r["is_violated"] for r in content_rules)

    for r in content_rules:
        if not r["is_violated"]:
            continue
        icon = "🔴" if r["failed_count"] > 15 else "⚠️"
        with st.expander(f"{icon}  {r['name']} - {r['failed_count']} row(s)", expanded=True):
            st.caption(r["description"])
            st.dataframe(r["sample_rows"], use_container_width=True, hide_index=True)

    if not any_content:
        st.success("No content issues found.")

with tab3:
    st.markdown('<div class="section-header">Cleaned data preview</div>', unsafe_allow_html=True)
    if not cleaned_df.empty:
        st.dataframe(cleaned_df, use_container_width=True)
        st.download_button(
            label="📥 Download cleaned CSV",
            data=cleaned_df.to_csv(index=False).encode("utf-8"),
            file_name="repaired_customers.csv",
            mime="text/csv",
        )
    else:
        st.warning("No rows survived the cleaning pipeline - check the quality report above.")

    st.markdown('<div class="section-header">Generated repair SQL</div>', unsafe_allow_html=True)
    st.caption("Paste this directly into DuckDB or any compatible SQL runner.")
    if repair_sql:
        st.code(repair_sql, language="sql")

with tab4:
    st.markdown('<div class="section-header">How to add a new validation rule</div>', unsafe_allow_html=True)
    st.markdown("""
The rule engine is designed so that adding a new check is just three things:

**1. Create `src/rules/your_rule.py`** - subclass `BaseRule` and fill in:
- `id`, `name`, `category`, `description` - metadata used in this dashboard
- `analyze(con, raw_table, ref_table)` - run DuckDB queries, return violation count + sample rows
- `get_sql_repair_expressions()` - return a `{column: sql_snippet}` dict

**2. Register it in `src/engine.py`:**
```python
from src.rules.your_rule import YourRule

RULES = [
    ...existing rules...,
    YourRule()
]
```

**3. That's it.** The profiler, SQL generator, and dashboard all pick it up automatically.

---
A minimal skeleton:
```python
class AgeCheckRule(BaseRule):
    @property
    def id(self): return "age_check"
    @property
    def name(self): return "Age Out of Range"
    @property
    def category(self): return "content"
    @property
    def description(self): return "Flags ages outside 18-100."

    def analyze(self, con, raw_table, ref_table):
        rows = con.execute(
            f"SELECT customer_id, age FROM {raw_table} WHERE TRY_CAST(age AS INT) NOT BETWEEN 18 AND 100"
        ).fetchall()
        samples = [{"customer_id": r[0], "raw_value": r[1],
                    "proposed_value": "NULL", "description": "invalid age"} for r in rows]
        return {"is_violated": bool(rows), "failed_count": len(rows),
                "sample_rows": pd.DataFrame(samples)}

    def get_sql_repair_expressions(self):
        return {"age": "CASE WHEN TRY_CAST(age AS INT) BETWEEN 18 AND 100 THEN TRY_CAST(age AS INT) END"}
```
    """)
