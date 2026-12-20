"""Page 6: Soil & Resource Analytics with coverage indicators and agronomic caveats."""

from __future__ import annotations

import pandas as pd
import plotly.express as px
import streamlit as st

from src.analytics.soil import (
    classify_nutrient_adequacy,
    regional_nutrient_summary,
    soil_coverage_summary,
    soil_ph_distribution,
)
from src.database.repository import fetch_soil_data, fetch_table_counts
from src.preprocessing.transformations import classify_soil_ph
from src.ui.layout import (
    render_caveat_box,
    render_footer,
    render_hero,
    render_kpi_card,
    setup_page,
)
from src.visualization.charts import (
    AGRI_PALETTE,
    _apply_standard_layout,
    plot_box_distribution,
    plot_nutrient_adequacy_stacked,
)

user = setup_page("Soil Analytics", page_key="6_Soil_Analytics")

render_hero(
    "Soil & Nutrient Analytics",
    "Explore regional soil pH distributions, Nitrogen/Phosphorus/Potassium (N-P-K) indicators, and geographic sampling coverage.",
    badge_text="ICAR Soil Health Benchmark",
)

soil_df = fetch_soil_data()
total_known_districts = fetch_table_counts().get("regions", 0)

if soil_df.empty:
    st.info("No soil indicator records available.")
    st.stop()

soil_df["sample_year"] = pd.to_datetime(soil_df["sample_date"], errors="coerce").dt.year
all_states = sorted(soil_df["state_name"].dropna().unique().tolist())
all_years = sorted(soil_df["sample_year"].dropna().astype(int).unique().tolist())

with st.sidebar:
    st.markdown("### Soil Filters")
    sel_states = st.multiselect("State", options=all_states, default=[])
    sel_years = st.multiselect("Sample Year", options=all_years, default=[])

filtered = soil_df.copy()
if sel_states:
    filtered = filtered[filtered["state_name"].isin(sel_states)]
if sel_years:
    filtered = filtered[filtered["sample_year"].isin(sel_years)]

if filtered.empty:
    st.info("No soil records match the selected filters.")
    render_footer()
    st.stop()

cov = soil_coverage_summary(filtered, total_known_districts)
filtered["ph_band"] = filtered["soil_ph"].apply(classify_soil_ph)

c1, c2, c3, c4 = st.columns(4)
with c1:
    render_kpi_card(
        "District Coverage",
        f"{cov['district_coverage_pct']:.1f}%",
        f"{cov['districts_covered']} of {cov['total_known_districts']} database districts",
    )
with c2:
    render_kpi_card(
        "Mean Soil pH",
        f"{filtered['soil_ph'].mean():.2f}",
        f"Range: {filtered['soil_ph'].min():.2f} – {filtered['soil_ph'].max():.2f}",
    )
with c3:
    n_mean = filtered["nitrogen_value"].dropna().mean()
    render_kpi_card(
        "Mean Nitrogen (N)",
        f"{n_mean:.1f} kg/ha" if pd.notna(n_mean) else "N/A",
        f"Missing N preserved: {cov['missing_nitrogen_count']} rows",
    )
with c4:
    render_kpi_card(
        "Mean P / K",
        f"{filtered['phosphorus_value'].mean():.1f} / {filtered['potassium_value'].mean():.1f}",
        "Unit: kg/ha",
    )

st.progress(min(max(cov["district_coverage_pct"] / 100.0, 0.0), 1.0), text=f"Soil Survey District Coverage: {cov['districts_covered']}/{cov['total_known_districts']} districts")

render_caveat_box(
    "Domain Caveat (Blueprint Section 4.5): Soil indicators vary significantly within districts and across seasons. "
    "These summaries support regional exploratory comparison only and do not constitute validated crop suitability "
    "prescriptions without local lab testing and agronomic threshold references."
)

col_l, col_r = st.columns(2)
with col_l:
    ph_dist = soil_ph_distribution(filtered)
    fig_ph = px.bar(
        ph_dist,
        x="ph_category",
        y="sample_count",
        color="ph_category",
        labels={"ph_category": "pH Classification", "sample_count": "Sample Count"},
        color_discrete_sequence=AGRI_PALETTE,
    )
    fig_ph = _apply_standard_layout(fig_ph, "Soil Sample Distribution by pH Band", "ICAR Soil Health Reference Benchmark")
    fig_ph.update_layout(showlegend=False)
    st.plotly_chart(fig_ph, width="stretch")

with col_r:
    nutrient_choice = st.selectbox(
        "Select Nutrient / Indicator for Regional Comparison",
        options=["soil_ph", "nitrogen_value", "phosphorus_value", "potassium_value"],
        format_func=lambda k: {
            "soil_ph": "Soil pH",
            "nitrogen_value": "Nitrogen (kg/ha)",
            "phosphorus_value": "Phosphorus (kg/ha)",
            "potassium_value": "Potassium (kg/ha)",
        }[k],
    )
    unit_lbl = "pH Units" if nutrient_choice == "soil_ph" else "kg/ha"
    st.plotly_chart(
        plot_box_distribution(
            filtered.dropna(subset=[nutrient_choice]),
            group_col="state_name",
            value_col=nutrient_choice,
            title=f"Regional Distribution of {nutrient_choice.replace('_', ' ').title()}",
            y_label=unit_lbl,
            source_note="ICAR Soil Health Reference Benchmark",
        ),
        width="stretch",
    )

adequacy_df = classify_nutrient_adequacy(filtered)
if not adequacy_df.empty:
    st.subheader("N-P-K Adequacy Band Distribution (Reference Thresholds)")
    st.plotly_chart(plot_nutrient_adequacy_stacked(adequacy_df), width="stretch")
    st.caption("Reference thresholds (kg/ha): N (<280 Low, 280–560 Medium, >560 High); P (<10 Low, 10–25 Medium, >25 High); K (<110 Low, 110–280 Medium, >280 High). NULL observations are excluded.")

st.subheader("State-Level Soil Nutrient Summary (kg/ha)")
st.dataframe(regional_nutrient_summary(filtered), width="stretch", hide_index=True)

render_footer(f"Soil Samples Shown: {cov['samples_count']:,} | Missing Values Preserved as NULL")
