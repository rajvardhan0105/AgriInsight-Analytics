"""Page 3: Data Cleaning Studio — upload CSV/Excel, validate, standardize, and commit to SQL."""

from __future__ import annotations

from datetime import date
from pathlib import Path

import pandas as pd
import streamlit as st

from config import PROCESSED_DATA_DIR, SAMPLE_DATA_DIR
from src.database.repository import (
    insert_market_dataframe,
    insert_production_dataframe,
    insert_soil_dataframe,
    insert_weather_dataframe,
    log_upload,
)
from src.ingestion.upload import UploadValidationError, load_uploaded_file
from src.ingestion.validation import validate_dataset
from src.preprocessing.cleaning import clean_dataset
from src.ui.layout import (
    render_caveat_box,
    render_footer,
    render_hero,
    render_info_box,
    setup_page,
)

user = setup_page("Data Cleaning Studio", page_key="3_Data_Cleaning")

render_hero(
    "Data Cleaning & Ingestion Studio",
    "Upload CSV or Excel datasets, validate schemas and domain bounds, standardize names/units, and persist verified records to SQL.",
    badge_text=f"Authorized Write Access ({user.role})",
)

dataset_type = st.selectbox(
    "Target Dataset Domain",
    options=["production", "weather", "soil", "market_prices"],
    format_func=lambda k: {
        "production": "Crop Production (state, district, crop, year, season, area_hectares, production_tonnes)",
        "weather": "Weather & Rainfall (state, district, observation_date, rainfall_mm)",
        "soil": "Soil Indicators (state, district, sample_date, soil_ph)",
        "market_prices": "Market Prices (crop, state, district, market, price_date, min/max/modal_price)",
    }[k],
)

source_col1, source_col2 = st.columns([1.4, 1.0])
with source_col1:
    uploaded = st.file_uploader(
        "Upload CSV or Excel File (.csv, .xlsx, .xls)",
        type=None,  # Allow testing unsupported file types safely in UI validation
        help="Uploaded files are validated in memory; executable content and arbitrary SQL are never run.",
    )
with source_col2:
    sample_files = sorted(SAMPLE_DATA_DIR.glob("*")) if SAMPLE_DATA_DIR.exists() else []
    sample_names = ["-- None --"] + [p.name for p in sample_files]
    chosen_sample = st.selectbox("Or Load Reproducible Sample File", options=sample_names)
    template_rows = {
        "production": pd.DataFrame(
            [{"state_name": "Punjab", "district_name": "Ludhiana", "crop_name": "Wheat", "year": 2024, "season": "Rabi", "area_hectares": 250000, "production_tonnes": 1225000}]
        ),
        "weather": pd.DataFrame(
            [{"state_name": "Punjab", "district_name": "Ludhiana", "observation_date": "2024-07-15", "rainfall_mm": 185.4, "temperature_c": 30.8}]
        ),
        "soil": pd.DataFrame(
            [{"state_name": "Punjab", "district_name": "Ludhiana", "sample_date": "2024-04-10", "soil_ph": 7.45, "nitrogen_value": 240.0, "phosphorus_value": 22.5, "potassium_value": 235.0}]
        ),
        "market_prices": pd.DataFrame(
            [{"crop_name": "Wheat", "state_name": "Punjab", "district_name": "Ludhiana", "market_name": "Khanna Mandi", "price_date": "2024-04-20", "min_price": 2150.0, "max_price": 2380.0, "modal_price": 2275.0, "price_unit": "INR/Quintal", "arrivals": 950.0}]
        ),
    }
    st.download_button(
        f"Download `{dataset_type}` CSV Template",
        data=template_rows[dataset_type].to_csv(index=False).encode("utf-8"),
        file_name=f"template_{dataset_type}.csv",
        mime="text/csv",
        width="stretch",
    )

raw_df = None
file_meta = None
loaded_name = None

if uploaded is not None:
    loaded_name = uploaded.name
    try:
        raw_df, file_meta = load_uploaded_file(uploaded, file_name=uploaded.name)
    except UploadValidationError as exc:
        st.error(f"Upload Rejected: {exc}")
        log_upload(user.user_id, loaded_name, 0, "FAILED", str(exc))
        st.stop()
elif chosen_sample != "-- None --":
    sample_path: Path = SAMPLE_DATA_DIR / chosen_sample
    loaded_name = sample_path.name
    try:
        raw_df, file_meta = load_uploaded_file(sample_path)
    except UploadValidationError as exc:
        st.error(f"Sample File Load Error: {exc}")
        st.stop()

if raw_df is None or file_meta is None:
    render_info_box(
        "Select a local CSV/Excel file above or pick one of the built-in samples in data/sample/ "
        "to inspect validation diagnostics and cleaning transformations."
    )
    render_footer()
    st.stop()

st.markdown("### 1. File Metadata & Raw Preview")
m1, m2, m3, m4 = st.columns(4)
m1.metric("File Name", file_meta["file_name"])
m2.metric("File Size", f"{file_meta['file_size_kb']} KB")
m3.metric("Row Count", f"{file_meta['row_count']:,}")
m4.metric("Columns", f"{file_meta['column_count']}")

with st.expander("Column Data Types & Raw Sample (Top 20 Rows)", expanded=True):
    st.json(file_meta["dtypes"])
    st.dataframe(raw_df.head(20), width="stretch", hide_index=True)

st.markdown("### 2. Automated Validation Diagnostics")
report = validate_dataset(raw_df, dataset_type)

if report.is_valid:
    st.success(f"Schema validation passed for `{dataset_type}` ({report.row_count} rows).")
else:
    for err in report.errors:
        st.error(err)
    log_upload(
        user.user_id,
        loaded_name or "unknown",
        report.row_count,
        "FAILED",
        "; ".join(report.errors),
    )

for warn in report.warnings:
    st.warning(warn)

v1, v2, v3 = st.columns(3)
v1.metric("Exact Duplicate Rows", report.duplicate_count)
v2.metric("Columns with Missing Values", len(report.missing_value_counts))
v3.metric("Domain Rule Violations", sum(report.domain_rule_violations.values()))

if report.missing_value_counts:
    st.write("**Missing Value Counts by Column:**", report.missing_value_counts)

if not report.is_valid:
    render_caveat_box(
        "Resolve the missing required columns above or select the matching dataset domain before cleaning/saving."
    )
    render_footer()
    st.stop()

st.markdown("### 3. Cleaning & Standardization Options")
o1, o2, o3, o4 = st.columns(4)
opt_dedup = o1.checkbox("Remove exact duplicates", value=True)
opt_std_names = o2.checkbox("Standardize state/crop aliases", value=True)
opt_units = o3.checkbox("Convert units (acres/quintals/cm/kg)", value=True)
opt_drop_invalid = o4.checkbox("Drop negative/invalid range rows", value=True)

render_caveat_box(
    "Missing Data Policy: Optional measurements that are blank or NULL are preserved explicitly as NULL. "
    "They are never silently overwritten with 0."
)

cleaned_df, summary = clean_dataset(
    raw_df,
    dataset_type=dataset_type,
    drop_duplicates=opt_dedup,
    standardize_names=opt_std_names,
    convert_units=opt_units,
    drop_missing_required=True,
    drop_invalid_values=opt_drop_invalid,
)

st.markdown("### 4. Cleaning Preview & Audit Summary")
s1, s2, s3, s4 = st.columns(4)
s1.metric("Rows Before", summary.rows_before)
s2.metric("Rows After", summary.rows_after)
s3.metric("Duplicates Removed", summary.duplicates_removed)
s4.metric("Yield Values Derived", summary.yield_values_derived)

if summary.units_converted:
    st.info("Unit Conversions Applied: " + "; ".join(summary.units_converted))

st.dataframe(cleaned_df.head(25), width="stretch", hide_index=True)

st.markdown("### 5. Commit Cleaned Dataset to SQL Database")
with st.form("commit_cleaned_form"):
    src_name = st.text_input("Dataset Source Name", value=f"User Upload — {loaded_name}")
    src_url = st.text_input("Source URL / Reference", value="Local Verified Upload")
    retrieval_dt = st.date_input("Retrieval / Reference Date", value=date.today())
    licence_note = st.text_input(
        "Licence / Attribution Note",
        value="Uploaded and validated via AgriInsight Data Cleaning Studio",
    )
    commit_btn = st.form_submit_button("Save Cleaned Records to SQL & Export Processed CSV", type="primary")

if commit_btn:
    if cleaned_df.empty:
        st.error("No valid rows remain after cleaning to commit.")
    else:
        inserters = {
            "production": insert_production_dataframe,
            "weather": insert_weather_dataframe,
            "soil": insert_soil_dataframe,
            "market_prices": insert_market_dataframe,
        }
        inserted_count = inserters[dataset_type](
            cleaned_df,
            actor_role=user.role,
            source_name=src_name,
            source_url=src_url,
            retrieval_date=retrieval_dt.strftime("%Y-%m-%d"),
            licence_notes=licence_note,
        )
        processed_path = PROCESSED_DATA_DIR / f"uploaded_{dataset_type}_{Path(loaded_name).stem}.csv"
        cleaned_df.to_csv(processed_path, index=False)
        log_upload(
            user.user_id,
            loaded_name or "upload",
            inserted_count,
            "SUCCESS",
            f"Cleaned {summary.rows_before} -> {summary.rows_after} rows; committed {inserted_count} records.",
        )
        st.success(
            f"Committed {inserted_count} record(s) into `{dataset_type}` and saved cleaned CSV to `{processed_path.name}`."
        )

render_footer()
