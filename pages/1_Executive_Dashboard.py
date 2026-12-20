"""Page 1: Executive Dashboard with global filters, headline KPIs, and Punjab spotlight."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from src.analytics.kpis import compute_production_kpis, generate_executive_observations
from src.analytics.production import (
    annual_production_trend,
    benchmark_state_vs_national,
    summarize_by_crop,
    summarize_by_state,
)
from src.database.repository import (
    fetch_market_data,
    fetch_production_data,
    fetch_weather_data,
    list_data_sources,
    list_upload_history,
)
from src.ui.layout import (
    render_footer,
    render_hero,
    render_info_box,
    render_kpi_card,
    setup_page,
)
from src.visualization.charts import (
    plot_annual_production_and_yield,
    plot_horizontal_ranking,
    plot_state_vs_national_benchmark,
)

user = setup_page("Executive Dashboard", page_key="1_Executive_Dashboard")

render_hero(
    "Executive Dashboard",
    "High-level overview of crop production, cultivated area, weighted yield, and dataset status across India.",
    badge_text=f"Role: {user.role}",
)

prod_df = fetch_production_data()
weather_df = fetch_weather_data()
market_df = fetch_market_data()

if prod_df.empty:
    st.warning("No production records found in database. Please upload data via Data Cleaning Studio.")
    st.stop()

years = sorted(prod_df["year"].dropna().astype(int).unique().tolist())
all_states = sorted(prod_df["state_name"].dropna().unique().tolist())
all_crops = sorted(prod_df["crop_name"].dropna().unique().tolist())
all_seasons = sorted(prod_df["season"].dropna().unique().tolist())

st.sidebar.markdown("### Global Filters")
punjab_focus = st.sidebar.checkbox("Punjab Case Study Focus", value=False)
year_range = st.sidebar.slider(
    "Year Range",
    min_value=int(min(years)),
    max_value=int(max(years)),
    value=(int(min(years)), int(max(years))),
)
default_states = ["Punjab"] if (punjab_focus and "Punjab" in all_states) else []
selected_states = st.sidebar.multiselect(
    "States (empty = all)", options=all_states, default=default_states
)
selected_crops = st.sidebar.multiselect("Crops (empty = all)", options=all_crops, default=[])
selected_seasons = st.sidebar.multiselect("Seasons (empty = all)", options=all_seasons, default=[])

filtered_prod = prod_df[
    (prod_df["year"] >= year_range[0]) & (prod_df["year"] <= year_range[1])
].copy()
filtered_weather = weather_df[
    (weather_df["year"] >= year_range[0]) & (weather_df["year"] <= year_range[1])
].copy()
filtered_market = market_df.copy()
if not filtered_market.empty and "price_date" in filtered_market.columns:
    _mkt_years = pd.to_datetime(filtered_market["price_date"], errors="coerce").dt.year
    filtered_market = filtered_market[
        (_mkt_years >= year_range[0]) & (_mkt_years <= year_range[1])
    ].copy()

if selected_states:
    filtered_prod = filtered_prod[filtered_prod["state_name"].isin(selected_states)]
    filtered_weather = filtered_weather[filtered_weather["state_name"].isin(selected_states)]
    filtered_market = filtered_market[filtered_market["state_name"].isin(selected_states)]
if selected_crops:
    filtered_prod = filtered_prod[filtered_prod["crop_name"].isin(selected_crops)]
    filtered_market = filtered_market[filtered_market["crop_name"].isin(selected_crops)]
if selected_seasons:
    filtered_prod = filtered_prod[filtered_prod["season"].isin(selected_seasons)]

if filtered_prod.empty:
    st.info("No records match the active filters. Widen the year, state, crop, or season selections.")
    render_footer()
    st.stop()

kpis = compute_production_kpis(filtered_prod)
yoy_str = f"{kpis['yoy_production_pct']:+.2f}%" if kpis["yoy_production_pct"] is not None else "N/A"
yld_str = f"{kpis['weighted_yield_t_ha']:.2f} t/ha" if kpis["weighted_yield_t_ha"] is not None else "N/A"

col1, col2, col3, col4, col5 = st.columns(5)
with col1:
    render_kpi_card(
        "Total Production",
        f"{kpis['total_production_tonnes'] / 1e6:,.2f}M t",
        f"{kpis['total_production_tonnes']:,.0f} tonnes",
    )
with col2:
    render_kpi_card(
        "Cultivated Area",
        f"{kpis['total_area_hectares'] / 1e6:,.2f}M ha",
        f"{kpis['total_area_hectares']:,.0f} hectares",
    )
with col3:
    render_kpi_card(
        "Weighted Yield",
        yld_str,
        "Total Production / Total Area",
    )
with col4:
    render_kpi_card(
        "Latest YoY Change",
        yoy_str,
        f"{kpis['previous_year']} -> {kpis['latest_year']}" if kpis["previous_year"] else "Single year",
    )
with col5:
    render_kpi_card(
        "Geographic Scope",
        f"{kpis['distinct_states']} States",
        f"{kpis['distinct_districts']} districts | {kpis['distinct_crops']} crops",
    )

st.markdown("### Key Evidence-Based Observations")
for obs in generate_executive_observations(filtered_prod, filtered_weather, filtered_market):
    render_info_box(obs)

trend_df = annual_production_trend(filtered_prod)
st.plotly_chart(plot_annual_production_and_yield(trend_df), width="stretch")

left_c, right_c = st.columns(2)
with left_c:
    crop_summary = summarize_by_crop(filtered_prod)
    st.plotly_chart(
        plot_horizontal_ranking(
            crop_summary,
            label_col="crop_name",
            value_col="total_production_tonnes",
            title="Top Crops by Total Production (Tonnes)",
            x_label="Total Production (Tonnes)",
            color="#2D6A4F",
        ),
        width="stretch",
    )
with right_c:
    state_summary = summarize_by_state(filtered_prod)
    st.plotly_chart(
        plot_horizontal_ranking(
            state_summary,
            label_col="state_name",
            value_col="total_production_tonnes",
            title="Top Producing States (Tonnes)",
            x_label="Total Production (Tonnes)",
            color="#1B4332",
        ),
        width="stretch",
    )

bench_prod = prod_df[(prod_df["year"] >= year_range[0]) & (prod_df["year"] <= year_range[1])].copy()
if selected_crops:
    bench_prod = bench_prod[bench_prod["crop_name"].isin(selected_crops)]
if selected_seasons:
    bench_prod = bench_prod[bench_prod["season"].isin(selected_seasons)]
punjab_bench = benchmark_state_vs_national(bench_prod, target_state="Punjab")
if not punjab_bench.empty:
    with st.expander("Punjab Case Study vs Rest-of-India Yield Benchmark", expanded=punjab_focus):
        st.plotly_chart(
            plot_state_vs_national_benchmark(punjab_bench, target_state="Punjab"),
            width="stretch",
        )
        st.dataframe(punjab_bench, width="stretch", hide_index=True)

st.markdown("### Recent Dataset Status & Provenance")
tab_src, tab_log = st.tabs(["Dataset Sources", "Recent Upload Log"])
with tab_src:
    st.dataframe(list_data_sources(), width="stretch", hide_index=True)
with tab_log:
    st.dataframe(list_upload_history().head(10), width="stretch", hide_index=True)

render_footer(f"Coverage: {year_range[0]}–{year_range[1]} | Filtered Records: {kpis['record_count']:,}")
