"""Page 2: Data Explorer — inspect schemas, descriptive stats, missing values, and export CSV."""

from __future__ import annotations

import pandas as pd
import plotly.express as px
import streamlit as st

from src.analytics.kpis import compute_descriptive_stats
from src.database.repository import fetch_dataset_preview
from src.ui.layout import render_footer, render_hero, setup_page

user = setup_page("Data Explorer", page_key="2_Data_Explorer")

render_hero(
    "Data Explorer",
    "Inspect relational SQL datasets, column data types, missing-value completeness, descriptive statistics, and export filtered CSV slices.",
    badge_text="Read & Explore",
)

dataset_choice = st.selectbox(
    "Select Dataset Table",
    options=["production", "weather", "soil", "market_prices"],
    format_func=lambda k: {
        "production": "Crop Production (production)",
        "weather": "Weather & Rainfall (weather)",
        "soil": "Soil Indicators (soil)",
        "market_prices": "Agricultural Market Prices (market_prices)",
    }[k],
)

df = fetch_dataset_preview(dataset_choice)
if df.empty:
    st.info(f"Dataset '{dataset_choice}' currently has no records.")
    st.stop()

f1, f2, f3 = st.columns(3)
filtered = df.copy()

with f1:
    states = sorted(filtered["state_name"].dropna().unique().tolist())
    sel_states = st.multiselect("Filter by State", options=states, default=[])
    if sel_states:
        filtered = filtered[filtered["state_name"].isin(sel_states)]

with f2:
    if "crop_name" in filtered.columns:
        crops = sorted(filtered["crop_name"].dropna().unique().tolist())
        sel_crops = st.multiselect("Filter by Crop", options=crops, default=[])
        if sel_crops:
            filtered = filtered[filtered["crop_name"].isin(sel_crops)]
    elif "district_name" in filtered.columns:
        dists = sorted(filtered["district_name"].dropna().unique().tolist())
        sel_dists = st.multiselect("Filter by District", options=dists, default=[])
        if sel_dists:
            filtered = filtered[filtered["district_name"].isin(sel_dists)]

with f3:
    if "year" in filtered.columns:
        yrs = sorted(filtered["year"].dropna().astype(int).unique().tolist())
        sel_yrs = st.multiselect("Filter by Year", options=yrs, default=[])
        if sel_yrs:
            filtered = filtered[filtered["year"].isin(sel_yrs)]
    elif "market_name" in filtered.columns:
        mkts = sorted(filtered["market_name"].dropna().unique().tolist())
        sel_mkts = st.multiselect("Filter by Mandi", options=mkts, default=[])
        if sel_mkts:
            filtered = filtered[filtered["market_name"].isin(sel_mkts)]

st.caption(f"Showing **{len(filtered):,}** of **{len(df):,}** total rows | **{len(filtered.columns)}** columns")

tab_preview, tab_schema, tab_stats = st.tabs(
    ["Data Preview", "Schema & Missing Values", "Descriptive Statistics"]
)

with tab_preview:
    if filtered.empty:
        st.info("No records match your selected filter criteria.")
    else:
        max_rows = st.slider("Preview Row Limit", min_value=50, max_value=1000, value=250, step=50)
        st.dataframe(filtered.head(max_rows), width="stretch", hide_index=True)
        csv_bytes = filtered.to_csv(index=False).encode("utf-8-sig")
        st.download_button(
            label="Download Filtered CSV",
            data=csv_bytes,
            file_name=f"agriinsight_{dataset_choice}_filtered.csv",
            mime="text/csv",
        )

with tab_schema:
    schema_rows = []
    for col in filtered.columns:
        miss = int(filtered[col].isna().sum())
        schema_rows.append(
            {
                "Column": col,
                "Data Type": str(filtered[col].dtype),
                "Non-Null Count": int(filtered[col].notna().sum()),
                "Missing (NULL) Count": miss,
                "Missing %": round((miss / len(filtered)) * 100.0, 2) if len(filtered) else 0.0,
                "Unique Values": int(filtered[col].nunique(dropna=True)),
            }
        )
    schema_df = pd.DataFrame(schema_rows)
    st.dataframe(schema_df, width="stretch", hide_index=True)

    missing_only = schema_df[schema_df["Missing (NULL) Count"] > 0]
    if missing_only.empty:
        st.success("No missing values detected in the filtered view.")
    else:
        fig = px.bar(
            missing_only,
            x="Column",
            y="Missing (NULL) Count",
            title="Missing Value Distribution (Preserved Explicitly as NULL)",
            color_discrete_sequence=["#D97706"],
        )
        st.plotly_chart(fig, width="stretch")

with tab_stats:
    numeric_cols = filtered.select_dtypes(include="number").columns.tolist()
    numeric_cols = [c for c in numeric_cols if not c.endswith("_id")]
    if not numeric_cols:
        st.info("No numeric measurement columns available.")
    else:
        stats_df = compute_descriptive_stats(filtered, numeric_cols)
        st.dataframe(stats_df, width="stretch", hide_index=True)

render_footer()
