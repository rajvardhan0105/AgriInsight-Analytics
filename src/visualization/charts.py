"""Interactive Plotly charts adhering to AgriInsight visual identity and unit-labeling standards."""

from __future__ import annotations

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from plotly.subplots import make_subplots

AGRI_PALETTE = [
    "#1B4332",
    "#2D6A4F",
    "#52B788",
    "#D97706",
    "#0F766E",
    "#65A30D",
    "#B45309",
    "#1D4ED8",
]


def _apply_standard_layout(fig: go.Figure, title: str, source_note: str) -> go.Figure:
    fig.update_layout(
        title={"text": title, "font": {"size": 16, "color": "#1B4332"}},
        template="plotly_white",
        paper_bgcolor="#FFFFFF",
        plot_bgcolor="#F8FAF7",
        font={"color": "#1E293B", "size": 12},
        margin={"l": 55, "r": 35, "t": 65, "b": 65},
        legend={"orientation": "h", "yanchor": "bottom", "y": 1.02, "xanchor": "right", "x": 1},
        annotations=[
            {
                "text": f"Source: {source_note}",
                "xref": "paper",
                "yref": "paper",
                "x": 0.0,
                "y": -0.18,
                "showarrow": False,
                "font": {"size": 10, "color": "#64748B"},
            }
        ],
    )
    return fig


def empty_chart_figure(message: str = "No records available for the selected filters.") -> go.Figure:
    """Return a clean empty-state Plotly figure instead of failing on empty data."""
    fig = go.Figure()
    fig.add_annotation(
        text=message,
        xref="paper",
        yref="paper",
        x=0.5,
        y=0.5,
        showarrow=False,
        font={"size": 14, "color": "#475569"},
    )
    fig.update_layout(
        template="plotly_white",
        paper_bgcolor="#FFFFFF",
        plot_bgcolor="#F8FAF7",
        xaxis={"visible": False},
        yaxis={"visible": False},
        height=340,
    )
    return fig


def plot_annual_production_and_yield(
    trend_df: pd.DataFrame,
    source_note: str = "AgriInsight Production Records",
) -> go.Figure:
    """Dual-axis line/bar chart of annual total production (tonnes) and weighted yield (tonnes/ha)."""
    if trend_df.empty:
        return empty_chart_figure()

    fig = make_subplots(specs=[[{"secondary_y": True}]])
    fig.add_trace(
        go.Bar(
            x=trend_df["year"],
            y=trend_df["total_production_tonnes"],
            name="Total Production (Tonnes)",
            marker_color="#2D6A4F",
            opacity=0.85,
        ),
        secondary_y=False,
    )
    fig.add_trace(
        go.Scatter(
            x=trend_df["year"],
            y=trend_df["weighted_yield_t_ha"],
            name="Weighted Yield (Tonnes/Ha)",
            mode="lines+markers",
            line={"color": "#D97706", "width": 3},
            marker={"size": 8},
        ),
        secondary_y=True,
    )
    fig.update_xaxes(title_text="Year", dtick=1)
    fig.update_yaxes(title_text="Production (Tonnes)", secondary_y=False)
    fig.update_yaxes(title_text="Weighted Yield (Tonnes/Ha)", secondary_y=True)
    return _apply_standard_layout(fig, "Annual Crop Production & Yield Trend", source_note)


def plot_horizontal_ranking(
    df: pd.DataFrame,
    label_col: str,
    value_col: str,
    title: str,
    x_label: str,
    top_n: int = 10,
    color: str = "#1B4332",
    source_note: str = "AgriInsight Analytics",
) -> go.Figure:
    """Horizontal bar ranking chart for top crops, states, districts, or markets."""
    if df.empty or label_col not in df.columns or value_col not in df.columns:
        return empty_chart_figure()
    top = df.sort_values(value_col, ascending=False).head(top_n).sort_values(value_col, ascending=True)
    fig = px.bar(
        top,
        x=value_col,
        y=label_col,
        orientation="h",
        text_auto=".2s",
        color_discrete_sequence=[color],
    )
    fig.update_traces(textposition="outside", cliponaxis=False)
    max_val = float(top[value_col].max()) if not top.empty and pd.notna(top[value_col].max()) else 1.0
    fig.update_xaxes(title_text=x_label, range=[0, max_val * 1.18] if max_val > 0 else None)
    fig.update_yaxes(title_text="")
    fig = _apply_standard_layout(fig, title, source_note)
    fig.update_layout(margin={"r": 50})
    return fig


def plot_seasonal_composition(
    seasonal_df: pd.DataFrame,
    top_n_crops: int = 8,
    source_note: str = "AgriInsight Production Records",
) -> go.Figure:
    """Stacked bar chart of crop production broken down by cropping season."""
    if seasonal_df.empty:
        return empty_chart_figure()
    top_crops = (
        seasonal_df.groupby("crop_name")["total_production_tonnes"]
        .sum()
        .nlargest(top_n_crops)
        .index
    )
    sub = seasonal_df[seasonal_df["crop_name"].isin(top_crops)]
    fig = px.bar(
        sub,
        x="crop_name",
        y="total_production_tonnes",
        color="season",
        barmode="stack",
        color_discrete_sequence=AGRI_PALETTE,
    )
    fig.update_xaxes(title_text="Crop")
    fig.update_yaxes(title_text="Production (Tonnes)")
    return _apply_standard_layout(fig, "Seasonal Crop Production Composition", source_note)


def plot_state_crop_heatmap(
    prod_df: pd.DataFrame,
    metric: str = "production_tonnes",
    source_note: str = "AgriInsight Production Records",
) -> go.Figure:
    """Heatmap matrix comparing states vs crops by total production or mean yield."""
    if prod_df.empty:
        return empty_chart_figure()

    if metric == "yield_value":
        agg = prod_df.groupby(["state_name", "crop_name"], as_index=False).agg(
            prod=("production_tonnes", "sum"), area=("area_hectares", "sum")
        )
        agg["val"] = agg["prod"] / agg["area"].replace(0, np.nan)
        title = "State vs Crop Weighted Yield Heatmap (Tonnes/Ha)"
        unit_label = "Tonnes/Ha"
    else:
        agg = prod_df.groupby(["state_name", "crop_name"], as_index=False).agg(
            val=("production_tonnes", "sum")
        )
        title = "State vs Crop Total Production Heatmap (Tonnes)"
        unit_label = "Tonnes"

    pivot = agg.pivot(index="state_name", columns="crop_name", values="val")
    if pivot.empty:
        return empty_chart_figure()

    fig = px.imshow(
        pivot,
        aspect="auto",
        color_continuous_scale="YlGn",
        labels={"x": "Crop", "y": "State", "color": unit_label},
    )
    return _apply_standard_layout(fig, title, source_note)


def plot_rainfall_trend(
    annual_weather_df: pd.DataFrame,
    source_note: str = "IMD Reference Benchmark",
) -> go.Figure:
    """Annual rainfall and mean temperature dual-axis trend."""
    if annual_weather_df.empty:
        return empty_chart_figure()

    fig = make_subplots(specs=[[{"secondary_y": True}]])
    fig.add_trace(
        go.Bar(
            x=annual_weather_df["year"],
            y=annual_weather_df["mean_annual_rainfall_mm"],
            name="Mean Annual District Rainfall (mm)",
            marker_color="#0F766E",
            opacity=0.82,
        ),
        secondary_y=False,
    )
    fig.add_trace(
        go.Scatter(
            x=annual_weather_df["year"],
            y=annual_weather_df["mean_temperature_c"],
            name="Mean Temperature (°C)",
            mode="lines+markers",
            line={"color": "#D97706", "width": 3},
        ),
        secondary_y=True,
    )
    fig.update_xaxes(title_text="Year", dtick=1)
    fig.update_yaxes(title_text="Rainfall (mm)", secondary_y=False)
    fig.update_yaxes(title_text="Temperature (°C)", secondary_y=True)
    return _apply_standard_layout(fig, "Annual Rainfall & Temperature Pattern", source_note)


def plot_seasonal_rainfall_stacked(
    seasonal_weather_df: pd.DataFrame,
    source_note: str = "IMD Reference Benchmark",
) -> go.Figure:
    """Stacked bar chart of average district rainfall by meteorological season."""
    if seasonal_weather_df.empty:
        return empty_chart_figure()
    fig = px.bar(
        seasonal_weather_df,
        x="year",
        y="avg_rainfall_mm",
        color="weather_season",
        barmode="stack",
        color_discrete_sequence=["#1B4332", "#52B788", "#D97706", "#0EA5E9"],
    )
    fig.update_xaxes(title_text="Year", dtick=1)
    fig.update_yaxes(title_text="Average District Rainfall (mm)")
    return _apply_standard_layout(fig, "Seasonal Rainfall Distribution Across Years", source_note)


def plot_rainfall_vs_yield_scatter(
    aligned_df: pd.DataFrame,
    y_col: str = "weighted_yield",
    source_note: str = "Aligned Production & Weather Records",
) -> go.Figure:
    """Scatter plot exploring rainfall vs yield/production with non-causation warning."""
    if aligned_df.empty or y_col not in aligned_df.columns:
        return empty_chart_figure("No aligned district-year records available.")

    y_label = "Weighted Yield (Tonnes/Ha)" if y_col == "weighted_yield" else "Total Production (Tonnes)"
    fig = px.scatter(
        aligned_df,
        x="annual_rainfall_mm",
        y=y_col,
        color="state_name",
        hover_data=["district_name", "year"],
        color_discrete_sequence=AGRI_PALETTE,
        opacity=0.82,
    )
    # Lightweight numpy linear fit line for visual exploratory cue
    clean_xy = aligned_df[["annual_rainfall_mm", y_col]].dropna()
    if len(clean_xy) >= 3 and clean_xy["annual_rainfall_mm"].nunique() > 1:
        slope, intercept = np.polyfit(clean_xy["annual_rainfall_mm"], clean_xy[y_col], 1)
        x_vals = np.linspace(clean_xy["annual_rainfall_mm"].min(), clean_xy["annual_rainfall_mm"].max(), 50)
        fig.add_trace(
            go.Scatter(
                x=x_vals,
                y=slope * x_vals + intercept,
                mode="lines",
                name="Exploratory Linear Fit",
                line={"color": "#1E293B", "dash": "dash", "width": 2},
            )
        )
    fig.update_xaxes(title_text="Annual District Rainfall (mm)")
    fig.update_yaxes(title_text=y_label)
    return _apply_standard_layout(
        fig,
        f"Exploratory Relationship: Rainfall vs {y_label} (Association != Causation)",
        source_note,
    )


def plot_correlation_heatmap(
    df: pd.DataFrame,
    cols: list[str],
    title: str = "Numeric Variable Correlation Matrix (Pearson r)",
    source_note: str = "AgriInsight Analytics",
) -> go.Figure:
    """Correlation matrix heatmap across available numeric columns."""
    valid_cols = [c for c in cols if c in df.columns]
    if df.empty or len(valid_cols) < 2:
        return empty_chart_figure("Not enough numeric variables to compute a correlation matrix.")
    corr = df[valid_cols].apply(pd.to_numeric, errors="coerce").corr(method="pearson").round(2)
    fig = px.imshow(
        corr,
        text_auto=True,
        zmin=-1,
        zmax=1,
        color_continuous_scale="RdYlGn",
        aspect="auto",
    )
    return _apply_standard_layout(fig, title, source_note)


def plot_market_price_band(
    trend_df: pd.DataFrame,
    commodity: str,
    price_unit: str = "INR/Quintal",
    source_note: str = "AGMARKNET / CEDA Benchmark",
) -> go.Figure:
    """Modal price line chart with shaded Min-Max price range and arrivals bar subplot."""
    if trend_df.empty:
        return empty_chart_figure()

    fig = make_subplots(
        rows=2,
        cols=1,
        shared_xaxes=True,
        vertical_spacing=0.1,
        row_heights=[0.68, 0.32],
    )
    fig.add_trace(
        go.Scatter(
            x=trend_df["year_month"],
            y=trend_df["mean_max_price"],
            name=f"Max Price ({price_unit})",
            mode="lines",
            line={"width": 0},
            showlegend=False,
        ),
        row=1,
        col=1,
    )
    fig.add_trace(
        go.Scatter(
            x=trend_df["year_month"],
            y=trend_df["mean_min_price"],
            name=f"Min-Max Range ({price_unit})",
            mode="lines",
            line={"width": 0},
            fill="tonexty",
            fillcolor="rgba(82, 183, 136, 0.28)",
        ),
        row=1,
        col=1,
    )
    fig.add_trace(
        go.Scatter(
            x=trend_df["year_month"],
            y=trend_df["mean_modal_price"],
            name=f"Mean Modal Price ({price_unit})",
            mode="lines+markers",
            line={"color": "#1B4332", "width": 2.5},
        ),
        row=1,
        col=1,
    )
    fig.add_trace(
        go.Bar(
            x=trend_df["year_month"],
            y=trend_df["total_arrivals"],
            name="Market Arrivals (Tonnes)",
            marker_color="#D97706",
            opacity=0.78,
        ),
        row=2,
        col=1,
    )
    fig.update_yaxes(title_text=f"Price ({price_unit})", row=1, col=1)
    fig.update_yaxes(title_text="Arrivals (Tonnes)", row=2, col=1)
    fig.update_xaxes(title_text="Month", row=2, col=1)
    return _apply_standard_layout(
        fig, f"{commodity} Price Trend, Min-Max Spread & Arrivals", source_note
    )


def plot_box_distribution(
    df: pd.DataFrame,
    group_col: str,
    value_col: str,
    title: str,
    y_label: str,
    source_note: str = "AgriInsight Analytics",
) -> go.Figure:
    """Box plot showing regional or mandi price/yield dispersion."""
    if df.empty or group_col not in df.columns or value_col not in df.columns:
        return empty_chart_figure()
    fig = px.box(
        df,
        x=group_col,
        y=value_col,
        color=group_col,
        color_discrete_sequence=AGRI_PALETTE,
    )
    fig.update_layout(showlegend=False)
    fig.update_xaxes(title_text="")
    fig.update_yaxes(title_text=y_label)
    return _apply_standard_layout(fig, title, source_note)


def plot_state_vs_national_benchmark(
    bench_df: pd.DataFrame,
    target_state: str = "Punjab",
    source_note: str = "DES / data.gov.in Reference Benchmark",
) -> go.Figure:
    """Grouped bar chart comparing benchmark state weighted yield against rest of India."""
    state_col = f"{target_state}_yield_t_ha"
    if bench_df.empty or state_col not in bench_df.columns:
        return empty_chart_figure(f"No overlapping crop records to compare {target_state} against national peers.")

    fig = go.Figure()
    fig.add_trace(
        go.Bar(
            x=bench_df["crop_name"],
            y=bench_df[state_col],
            name=f"{target_state} Yield (t/ha)",
            marker_color="#1B4332",
        )
    )
    fig.add_trace(
        go.Bar(
            x=bench_df["crop_name"],
            y=bench_df["rest_of_india_yield_t_ha"],
            name="Rest of India Avg Yield (t/ha)",
            marker_color="#94A3B8",
        )
    )
    fig.update_layout(barmode="group")
    fig.update_xaxes(title_text="Crop")
    fig.update_yaxes(title_text="Weighted Yield (Tonnes/Ha)")
    return _apply_standard_layout(
        fig, f"{target_state} Case Study vs Rest-of-India Weighted Yield", source_note
    )


def plot_rainfall_anomalies(
    anomaly_df: pd.DataFrame,
    source_note: str = "IMD Reference Benchmark",
) -> go.Figure:
    """Bar chart showing annual rainfall % departure from multi-year baseline."""
    if anomaly_df.empty or "departure_pct" not in anomaly_df.columns:
        return empty_chart_figure()
    color_map = {
        "Deficit (<-15%)": "#DC2626",
        "Normal (-15% to +15%)": "#2D6A4F",
        "Excess (>+15%)": "#0284C7",
    }
    fig = px.bar(
        anomaly_df,
        x="year",
        y="departure_pct",
        color="monsoon_status",
        color_discrete_map=color_map,
        text_auto=".1f",
    )
    fig.add_hline(y=0, line_color="#475569", line_width=1.2)
    fig.add_hline(y=15, line_dash="dot", line_color="#0284C7", line_width=1)
    fig.add_hline(y=-15, line_dash="dot", line_color="#DC2626", line_width=1)
    fig.update_xaxes(title_text="Year", dtick=1)
    fig.update_yaxes(title_text="Departure from Baseline (%)")
    return _apply_standard_layout(
        fig, "Annual Rainfall Departure (%) vs Multi-Year Baseline", source_note
    )


def plot_nutrient_adequacy_stacked(
    adequacy_df: pd.DataFrame,
    source_note: str = "ICAR Soil Health Reference Benchmark",
) -> go.Figure:
    """100% stacked bar chart showing Low/Medium/High N-P-K sample distribution."""
    if adequacy_df.empty:
        return empty_chart_figure()
    fig = px.bar(
        adequacy_df,
        x="nutrient",
        y="share_pct",
        color="adequacy_band",
        barmode="stack",
        text_auto=".1f",
        color_discrete_map={"Low": "#DC2626", "Medium": "#D97706", "High": "#2D6A4F"},
        category_orders={"adequacy_band": ["Low", "Medium", "High"]},
    )
    fig.update_xaxes(title_text="Soil Macronutrient")
    fig.update_yaxes(title_text="Share of Valid Samples (%)", range=[0, 105])
    return _apply_standard_layout(
        fig, "Soil N-P-K Adequacy Band Distribution (% Valid Samples)", source_note
    )


def plot_seasonal_price_index(
    seasonal_df: pd.DataFrame,
    commodity: str,
    source_note: str = "AGMARKNET / CEDA Benchmark",
) -> go.Figure:
    """Monthly seasonal price index curve (100 = annual average modal price)."""
    if seasonal_df.empty:
        return empty_chart_figure()
    fig = go.Figure()
    fig.add_trace(
        go.Scatter(
            x=seasonal_df["month_label"],
            y=seasonal_df["seasonal_index"],
            mode="lines+markers",
            name="Seasonal Price Index",
            line={"color": "#1B4332", "width": 3},
            marker={"size": 8, "color": "#D97706"},
        )
    )
    fig.add_hline(y=100, line_dash="dash", line_color="#64748B", line_width=1.5)
    fig.update_xaxes(title_text="Month of Year")
    fig.update_yaxes(title_text="Seasonal Index (100 = Mean)")
    return _apply_standard_layout(
        fig, f"{commodity} Month-of-Year Seasonal Price Index", source_note
    )


def plot_mandi_volatility_quadrant(
    mandi_df: pd.DataFrame,
    commodity: str,
    price_unit: str = "INR/Quintal",
    source_note: str = "AGMARKNET / CEDA Benchmark",
) -> go.Figure:
    """Scatter plot comparing mandi modal price vs volatility (CV%), sized by arrivals."""
    clean = mandi_df.dropna(subset=["avg_modal_price", "volatility_cv_pct"]).copy()
    if clean.empty:
        return empty_chart_figure("Insufficient multi-month observations to compare mandi volatility.")
    clean["arrivals_size"] = clean["total_arrivals"].fillna(1.0).clip(lower=1.0)
    fig = px.scatter(
        clean,
        x="avg_modal_price",
        y="volatility_cv_pct",
        size="arrivals_size",
        color="state_name",
        hover_name="market_name",
        hover_data=["district_name", "total_arrivals", "observations"],
        color_discrete_sequence=AGRI_PALETTE,
        size_max=34,
    )
    fig.update_xaxes(title_text=f"Mean Modal Price ({price_unit})")
    fig.update_yaxes(title_text="Price Volatility CV (%)")
    return _apply_standard_layout(
        fig, f"{commodity} Mandi Price vs Volatility Quadrant (Bubble = Arrivals)", source_note
    )


def plot_feature_importance(
    imp_df: pd.DataFrame,
    model_name: str,
    source_note: str = "Chronological Holdout Model",
) -> go.Figure:
    """Horizontal bar chart showing relative feature importance or coefficient share."""
    if imp_df.empty:
        return empty_chart_figure("Feature importance is unavailable for this estimator.")
    ordered = imp_df.sort_values("relative_importance_pct", ascending=True)
    fig = px.bar(
        ordered,
        x="relative_importance_pct",
        y="feature",
        orientation="h",
        text_auto=".1f",
        color_discrete_sequence=["#2D6A4F"],
    )
    fig.update_traces(textposition="outside", cliponaxis=False)
    fig.update_xaxes(title_text="Relative Contribution (%)", range=[0, max(100.0, float(ordered["relative_importance_pct"].max()) * 1.18)])
    fig.update_yaxes(title_text="")
    return _apply_standard_layout(
        fig, f"Feature Contribution — {model_name}", source_note
    )
