"""Page 7: Agricultural Market Intelligence — commodity prices, spreads, arrivals & mandi comparison."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from src.analytics.market import (
    compare_mandis,
    market_kpis,
    monthly_price_trend,
    seasonal_price_index,
)
from src.database.repository import fetch_market_data
from src.ui.layout import (
    render_caveat_box,
    render_footer,
    render_hero,
    render_kpi_card,
    setup_page,
)
from src.visualization.charts import (
    plot_box_distribution,
    plot_horizontal_ranking,
    plot_mandi_volatility_quadrant,
    plot_market_price_band,
    plot_seasonal_price_index,
)

user = setup_page("Market Intelligence", page_key="7_Market_Intelligence")

render_hero(
    "Agricultural Market Intelligence",
    "Compare wholesale min, max, and modal prices, seasonal arrivals, and mandi price volatility across India.",
    badge_text="AGMARKNET / CEDA Price Benchmark",
)

market_df = fetch_market_data()
if market_df.empty:
    st.info("No market price records available.")
    st.stop()

market_df["price_dt"] = pd.to_datetime(market_df["price_date"], errors="coerce")
commodities = sorted(market_df["crop_name"].dropna().unique().tolist())

with st.sidebar:
    st.markdown("### Market Filters")
    selected_crop = st.selectbox("Commodity", options=commodities, index=0)
    crop_slice = market_df[market_df["crop_name"] == selected_crop].copy()

    states = sorted(crop_slice["state_name"].dropna().unique().tolist())
    sel_states = st.multiselect("States (empty = all)", options=states, default=[])
    if sel_states:
        crop_slice = crop_slice[crop_slice["state_name"].isin(sel_states)]

    mandis = sorted(crop_slice["market_name"].dropna().unique().tolist())
    sel_mandis = st.multiselect("Mandis (empty = all)", options=mandis, default=[])

    min_dt = crop_slice["price_dt"].min().date()
    max_dt = crop_slice["price_dt"].max().date()
    dt_range = st.date_input("Date Coverage Range", value=(min_dt, max_dt), min_value=min_dt, max_value=max_dt)

filtered = crop_slice.copy()
if sel_mandis:
    filtered = filtered[filtered["market_name"].isin(sel_mandis)]
if isinstance(dt_range, (tuple, list)) and len(dt_range) == 2:
    filtered = filtered[
        (filtered["price_dt"].dt.date >= dt_range[0])
        & (filtered["price_dt"].dt.date <= dt_range[1])
    ]

if filtered.empty:
    st.info("No market records match the selected commodity, mandi, and date filters.")
    render_footer()
    st.stop()

kpis = market_kpis(filtered)
k1, k2, k3, k4 = st.columns(4)
with k1:
    render_kpi_card(
        "Mean Modal Price",
        f"₹{kpis['avg_modal_price']:,.2f}" if kpis["avg_modal_price"] is not None else "N/A",
        f"Unit: {kpis['price_unit']} (unweighted mean)",
    )
with k2:
    render_kpi_card(
        "Observed Price Range",
        f"₹{kpis['min_observed_price']:,.0f} – ₹{kpis['max_observed_price']:,.0f}",
        f"Unit: {kpis['price_unit']}",
    )
with k3:
    render_kpi_card(
        "Total Arrivals Volume",
        f"{kpis['total_arrivals_tonnes']:,.0f} t",
        f"Across {kpis['mandis']} mandi(s)",
    )
with k4:
    render_kpi_card(
        "Date Coverage",
        f"{kpis['date_start']} to {kpis['date_end']}",
        f"{kpis['records']:,} price observations",
    )

render_caveat_box(
    f"Unit & Aggregation Notice: All prices shown in {kpis['price_unit']}. Modal prices vary by crop quality grade, "
    "mandi fees, and harvest arrivals; cross-mandi comparisons should account for grade differences."
)

trend_df = monthly_price_trend(filtered)
st.plotly_chart(
    plot_market_price_band(trend_df, commodity=selected_crop, price_unit=kpis["price_unit"]),
    width="stretch",
)

mandi_comp = compare_mandis(filtered)
col_a, col_b = st.columns(2)
with col_a:
    st.plotly_chart(
        plot_horizontal_ranking(
            mandi_comp,
            label_col="market_name",
            value_col="avg_modal_price",
            title=f"Average Modal Price by Mandi ({selected_crop})",
            x_label=f"Mean Modal Price ({kpis['price_unit']})",
            top_n=12,
            color="#1B4332",
        ),
        width="stretch",
    )
with col_b:
    st.plotly_chart(
        plot_box_distribution(
            filtered,
            group_col="market_name",
            value_col="modal_price",
            title=f"Modal Price Distribution Across Selected Mandis ({selected_crop})",
            y_label=f"Modal Price ({kpis['price_unit']})",
        ),
        width="stretch",
    )

col_s1, col_s2 = st.columns(2)
with col_s1:
    st.plotly_chart(
        plot_seasonal_price_index(seasonal_price_index(filtered), commodity=selected_crop),
        width="stretch",
    )
with col_s2:
    st.plotly_chart(
        plot_mandi_volatility_quadrant(
            mandi_comp, commodity=selected_crop, price_unit=kpis["price_unit"]
        ),
        width="stretch",
    )

st.subheader("Mandi-by-Mandi Comparison Table")
st.dataframe(mandi_comp, width="stretch", hide_index=True)

render_footer(f"Commodity: {selected_crop} | Unit: {kpis['price_unit']}")
