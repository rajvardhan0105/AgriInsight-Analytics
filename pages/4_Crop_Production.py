"""Page 4: Crop Production Analytics — multi-filter trends, seasonal mix, movers, heatmap & India map."""

from __future__ import annotations

import streamlit as st

from src.analytics.kpis import compute_production_kpis
from src.analytics.production import (
    annual_production_trend,
    compute_crop_region_movers,
    seasonal_composition,
    summarize_by_crop,
    summarize_by_district,
)
from src.database.repository import fetch_production_data
from src.ui.layout import render_footer, render_hero, render_kpi_card, setup_page
from src.visualization.charts import (
    plot_annual_production_and_yield,
    plot_horizontal_ranking,
    plot_seasonal_composition,
    plot_state_crop_heatmap,
)
from src.visualization.maps import plot_india_district_map

user = setup_page("Crop Production", page_key="4_Crop_Production")

render_hero(
    "Crop Production & Productivity Analytics",
    "Explore cultivated area, total crop output, weighted yield, seasonal patterns, top/declining movers, and district-level spatial patterns.",
    badge_text="Domain Analytics",
)

prod_df = fetch_production_data()
if prod_df.empty:
    st.info("No production records available.")
    st.stop()

years = sorted(prod_df["year"].dropna().astype(int).unique().tolist())
all_states = sorted(prod_df["state_name"].dropna().unique().tolist())
all_crops = sorted(prod_df["crop_name"].dropna().unique().tolist())
all_seasons = sorted(prod_df["season"].dropna().unique().tolist())

with st.sidebar:
    st.markdown("### Production Filters")
    yr_min, yr_max = st.slider("Year Range", min(years), max(years), (min(years), max(years)))
    sel_states = st.multiselect("State", options=all_states, default=[])
    avail_districts = sorted(
        (prod_df[prod_df["state_name"].isin(sel_states)] if sel_states else prod_df)[
            "district_name"
        ]
        .dropna()
        .unique()
        .tolist()
    )
    sel_districts = st.multiselect("District", options=avail_districts, default=[])
    sel_crops = st.multiselect("Crop", options=all_crops, default=[])
    sel_seasons = st.multiselect("Season", options=all_seasons, default=[])

filtered = prod_df[(prod_df["year"] >= yr_min) & (prod_df["year"] <= yr_max)].copy()
if sel_states:
    filtered = filtered[filtered["state_name"].isin(sel_states)]
if sel_districts:
    filtered = filtered[filtered["district_name"].isin(sel_districts)]
if sel_crops:
    filtered = filtered[filtered["crop_name"].isin(sel_crops)]
if sel_seasons:
    filtered = filtered[filtered["season"].isin(sel_seasons)]

if filtered.empty:
    st.info("No crop production records match the selected filters.")
    render_footer()
    st.stop()

kpis = compute_production_kpis(filtered)
c1, c2, c3, c4 = st.columns(4)
with c1:
    render_kpi_card("Production", f"{kpis['total_production_tonnes']:,.0f} t", "Tonnes")
with c2:
    render_kpi_card("Cultivated Area", f"{kpis['total_area_hectares']:,.0f} ha", "Hectares")
with c3:
    render_kpi_card(
        "Weighted Yield",
        f"{kpis['weighted_yield_t_ha']:.2f} t/ha" if kpis["weighted_yield_t_ha"] else "N/A",
        "Production / Area",
    )
with c4:
    render_kpi_card(
        "YoY Production",
        f"{kpis['yoy_production_pct']:+.2f}%" if kpis["yoy_production_pct"] is not None else "N/A",
        f"Records: {kpis['record_count']:,}",
    )

tab_trends, tab_heatmap, tab_movers, tab_map = st.tabs(
    ["Trends & Seasonality", "State × Crop Heatmap", "Leading & Declining Movers", "Geographic Map"]
)

with tab_trends:
    st.plotly_chart(plot_annual_production_and_yield(annual_production_trend(filtered)), width="stretch")
    col_a, col_b = st.columns(2)
    with col_a:
        st.plotly_chart(
            plot_seasonal_composition(seasonal_composition(filtered)),
            width="stretch",
        )
    with col_b:
        dist_sum = summarize_by_district(filtered)
        st.plotly_chart(
            plot_horizontal_ranking(
                dist_sum,
                label_col="district_name",
                value_col="total_production_tonnes",
                title="Top 10 Districts by Production (Tonnes)",
                x_label="Total Production (Tonnes)",
                top_n=10,
                color="#2D6A4F",
            ),
            width="stretch",
        )
    st.subheader("Crop Summary Table")
    st.dataframe(summarize_by_crop(filtered), width="stretch", hide_index=True)

with tab_heatmap:
    heat_metric = st.radio(
        "Heatmap Metric",
        options=["production_tonnes", "yield_value"],
        format_func=lambda x: "Total Production (Tonnes)" if x == "production_tonnes" else "Weighted Yield (Tonnes/Ha)",
        horizontal=True,
    )
    st.plotly_chart(plot_state_crop_heatmap(filtered, metric=heat_metric), width="stretch")

with tab_movers:
    movers = compute_crop_region_movers(filtered)
    if movers.empty:
        st.info("Select at least two distinct years to compute leading and declining crop/state movers.")
    else:
        col_lead, col_dec = st.columns(2)
        with col_lead:
            st.markdown("**Top Expanding State–Crop Combinations**")
            st.dataframe(movers.head(10), width="stretch", hide_index=True)
        with col_dec:
            st.markdown("**Slowest / Declining State–Crop Combinations**")
            st.dataframe(movers.tail(10).sort_values("production_change_pct"), width="stretch", hide_index=True)

with tab_map:
    dist_summary = summarize_by_district(filtered)
    st.plotly_chart(plot_india_district_map(dist_summary), width="stretch")
    st.caption("District bubbles are sized by total production (tonnes) and shaded by weighted yield (tonnes/ha).")

render_footer(f"Production Coverage: {yr_min}–{yr_max}")
