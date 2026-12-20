"""Page 5: Weather and Rainfall Analytics with exploratory production alignment."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from src.analytics.weather import (
    annual_rainfall_summary,
    compute_rainfall_anomalies,
    correlate_weather_and_production,
    seasonal_rainfall_summary,
    state_climate_summary,
)
from src.database.repository import fetch_production_data, fetch_weather_data
from src.ui.layout import (
    render_caveat_box,
    render_footer,
    render_hero,
    render_kpi_card,
    setup_page,
)
from src.visualization.charts import (
    plot_correlation_heatmap,
    plot_rainfall_anomalies,
    plot_rainfall_trend,
    plot_rainfall_vs_yield_scatter,
    plot_seasonal_rainfall_stacked,
)

user = setup_page("Weather & Rainfall", page_key="5_Weather_Rainfall")

render_hero(
    "Weather & Rainfall Analytics",
    "Analyze annual and seasonal rainfall patterns, temperature trends, and exploratory relationships with aligned crop production.",
    badge_text="IMD Climate Benchmark",
)

weather_df = fetch_weather_data()
prod_df = fetch_production_data()

if weather_df.empty:
    st.info("No weather records available.")
    st.stop()

years = sorted(weather_df["year"].dropna().astype(int).unique().tolist())
states = sorted(weather_df["state_name"].dropna().unique().tolist())

with st.sidebar:
    st.markdown("### Weather Filters")
    yr_range = st.slider("Year Range", min(years), max(years), (min(years), max(years)))
    sel_states = st.multiselect("State", options=states, default=[])
    avail_dists = sorted(
        (weather_df[weather_df["state_name"].isin(sel_states)] if sel_states else weather_df)[
            "district_name"
        ]
        .dropna()
        .unique()
        .tolist()
    )
    sel_dists = st.multiselect("District", options=avail_dists, default=[])
    sel_crops = st.multiselect(
        "Crop Filter for Yield Alignment (optional)",
        options=sorted(prod_df["crop_name"].dropna().unique().tolist()) if not prod_df.empty else [],
        default=[],
    )

w_filt = weather_df[(weather_df["year"] >= yr_range[0]) & (weather_df["year"] <= yr_range[1])].copy()
p_filt = prod_df[(prod_df["year"] >= yr_range[0]) & (prod_df["year"] <= yr_range[1])].copy()

if sel_states:
    w_filt = w_filt[w_filt["state_name"].isin(sel_states)]
    p_filt = p_filt[p_filt["state_name"].isin(sel_states)]
if sel_dists:
    w_filt = w_filt[w_filt["district_name"].isin(sel_dists)]
    p_filt = p_filt[p_filt["district_name"].isin(sel_dists)]
if sel_crops:
    p_filt = p_filt[p_filt["crop_name"].isin(sel_crops)]

if w_filt.empty:
    st.info("No weather observations match the selected filters.")
    render_footer()
    st.stop()

annual_w = annual_rainfall_summary(w_filt)
seasonal_w = seasonal_rainfall_summary(w_filt)
state_clim = state_climate_summary(w_filt)

k1, k2, k3, k4 = st.columns(4)
with k1:
    render_kpi_card(
        "Mean Annual District Rainfall",
        f"{annual_w['mean_annual_rainfall_mm'].mean():,.1f} mm",
        "Average across selected districts",
    )
with k2:
    render_kpi_card(
        "Station-Aggregate Rainfall",
        f"{w_filt['rainfall_mm'].sum():,.0f} mm",
        f"Across {len(w_filt):,} monthly records",
    )
with k3:
    mean_temp = w_filt["temperature_c"].dropna().mean()
    render_kpi_card(
        "Mean Observed Temperature",
        f"{mean_temp:.1f} °C" if pd.notna(mean_temp) else "N/A",
        f"Missing temp rows: {int(w_filt['temperature_c'].isna().sum())}",
    )
with k4:
    render_kpi_card(
        "Geographic Coverage",
        f"{w_filt['district_name'].nunique()} Districts",
        f"{w_filt['state_name'].nunique()} state(s)",
    )

render_caveat_box(
    "Analytical Rule: Weather–crop correlations below are strictly exploratory statistical measures computed on "
    "aligned (state, district, year) records. Correlation does not prove causation—irrigation, soil nutrients, "
    "crop variety, and timing of rainfall also drive yield."
)

c_left, c_right = st.columns(2)
with c_left:
    st.plotly_chart(plot_rainfall_trend(annual_w), width="stretch")
with c_right:
    st.plotly_chart(plot_seasonal_rainfall_stacked(seasonal_w), width="stretch")

anomalies_df = compute_rainfall_anomalies(w_filt)
if not anomalies_df.empty:
    with st.expander("Annual Monsoon Anomaly & Deficit/Excess Classifier", expanded=True):
        st.plotly_chart(plot_rainfall_anomalies(anomalies_df), width="stretch")
        st.dataframe(
            anomalies_df[["year", "mean_annual_rainfall_mm", "baseline_mean_mm", "departure_pct", "monsoon_status"]],
            width="stretch",
            hide_index=True,
        )

st.subheader("Exploratory Alignment: Annual Rainfall vs Crop Output / Yield")
aligned_df, corr_stats = correlate_weather_and_production(p_filt, w_filt)

if aligned_df.empty:
    st.info("No overlapping district-year records found between weather and selected production filters.")
else:
    y_metric = st.radio(
        "Compare Rainfall Against",
        options=["weighted_yield", "total_production_tonnes"],
        format_func=lambda x: "Weighted Yield (Tonnes/Ha)" if x == "weighted_yield" else "Total Production (Tonnes)",
        horizontal=True,
    )
    st.plotly_chart(plot_rainfall_vs_yield_scatter(aligned_df, y_col=y_metric), width="stretch")

    m1, m2, m3 = st.columns(3)
    p_res = corr_stats["rainfall_vs_yield_pearson"]
    s_res = corr_stats.get("rainfall_vs_yield_spearman", {})
    o_res = corr_stats["rainfall_vs_production_pearson"]
    m1.metric(
        "Pearson r (Rain vs Yield)",
        f"{p_res['r']}" if p_res["r"] is not None else "N/A",
        p_res["interpretation"],
    )
    m2.metric(
        "Spearman ρ (Rain vs Yield)",
        f"{s_res.get('r')}" if s_res.get("r") is not None else "N/A",
        s_res.get("interpretation", ""),
    )
    m3.metric(
        "Pearson r (Rain vs Production)",
        f"{o_res['r']}" if o_res["r"] is not None else "N/A",
        o_res["interpretation"],
    )

    st.plotly_chart(
        plot_correlation_heatmap(
            aligned_df,
            cols=["annual_rainfall_mm", "mean_temperature_c", "total_area_hectares", "total_production_tonnes", "weighted_yield"],
            title="Aligned District-Year Weather & Production Correlation Matrix",
        ),
        width="stretch",
    )

st.subheader("State-Level Climate Summary")
st.dataframe(state_clim, width="stretch", hide_index=True)

render_footer(f"Weather Coverage: {yr_range[0]}–{yr_range[1]}")
