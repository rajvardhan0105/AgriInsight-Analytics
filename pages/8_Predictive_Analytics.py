"""Page 8: Optional Predictive Analytics — chronological holdout forecasting & baseline comparison."""

from __future__ import annotations

import plotly.graph_objects as go
import streamlit as st

from src.database.repository import (
    fetch_market_data,
    fetch_production_data,
    fetch_weather_data,
    log_analysis,
)
from src.models.predict import forecast_next_months_price, forecast_next_year_yield
from src.models.train import (
    extract_feature_importance,
    prepare_market_modeling_dataset,
    prepare_yield_modeling_dataset,
    train_market_price_models,
    train_yield_forecast_models,
)
from src.ui.layout import (
    render_caveat_box,
    render_footer,
    render_hero,
    setup_page,
)
from src.visualization.charts import plot_feature_importance

user = setup_page("Predictive Analytics", page_key="8_Predictive_Analytics")

render_hero(
    "Predictive Analytics (Optional Experimental Module)",
    "Chronological holdout forecasting for crop yield and mandi modal prices, strictly benchmarked against naive baselines.",
    badge_text=f"Analyst / Admin Modeling Studio ({user.role})",
)

render_caveat_box(
    "Methodological Safeguard: Predictive models are optional extensions built on historical regional averages. "
    "All splits are strictly chronological (past -> future) to prevent future data leakage. Models cannot guarantee "
    "individual farm yields or future commercial mandi prices."
)

prod_df = fetch_production_data()
weather_df = fetch_weather_data()
market_df = fetch_market_data()

tab_yield, tab_price = st.tabs(["Crop Yield Estimation", "Market Price Forecasting"])

with tab_yield:
    if prod_df.empty:
        st.info("No production records available for yield modeling.")
    else:
        crops = sorted(prod_df["crop_name"].dropna().unique().tolist())
        c1, c2, c3 = st.columns(3)
        sel_crop = c1.selectbox("Target Crop", options=crops, index=crops.index("Wheat") if "Wheat" in crops else 0)
        avail_states = sorted(prod_df[prod_df["crop_name"] == sel_crop]["state_name"].unique().tolist())
        sel_states = c2.multiselect("States (empty = all producing states)", options=avail_states, default=[])
        years = sorted(prod_df["year"].dropna().astype(int).unique().tolist())
        split_year = c3.slider(
            "Chronological Train Cutoff Year",
            min_value=min(years) + 2,
            max_value=max(years) - 1,
            value=max(years) - 2,
        )
        rain_delta = st.slider(
            "Next-Year Rainfall Scenario Adjustment (%)",
            min_value=-30,
            max_value=30,
            value=0,
            step=5,
        )

        if st.button("Run Chronological Yield Forecast", type="primary"):
            try:
                exp = train_yield_forecast_models(
                    prod_df,
                    weather_df,
                    crop_name=sel_crop,
                    split_year=split_year,
                    states=sel_states or None,
                )
                log_analysis(
                    user.user_id,
                    "Yield Forecasting",
                    f"crop={sel_crop}; states={sel_states or 'ALL'}; split<={split_year}; best={exp.best_model_name}",
                )

                m1, m2, m3 = st.columns(3)
                m1.metric("Training Span", exp.train_period, f"{exp.train_rows} district-years")
                m2.metric("Holdout Test Span", exp.test_period, f"{exp.test_rows} district-years")
                m3.metric("Top ML Model (by RMSE)", exp.best_model_name)

                st.markdown("#### Model Comparison Against Baseline (Holdout Metrics)")
                st.dataframe(exp.metrics_table, width="stretch", hide_index=True)

                preds_df = exp.predictions_df
                fig = go.Figure()
                fig.add_trace(
                    go.Scatter(
                        x=preds_df["actual_value"],
                        y=preds_df[exp.best_model_name],
                        mode="markers",
                        text=preds_df["district_name"] + " (" + preds_df["year"].astype(str) + ")",
                        name=exp.best_model_name,
                        marker={"color": "#1B4332", "size": 9, "opacity": 0.8},
                    )
                )
                min_v = float(min(preds_df["actual_value"].min(), preds_df[exp.best_model_name].min()))
                max_v = float(max(preds_df["actual_value"].max(), preds_df[exp.best_model_name].max()))
                fig.add_trace(
                    go.Scatter(
                        x=[min_v, max_v],
                        y=[min_v, max_v],
                        mode="lines",
                        name="Ideal y = x",
                        line={"color": "#D97706", "dash": "dash"},
                    )
                )
                fig.update_layout(
                    title=f"Holdout Actual vs Predicted Yield — {sel_crop} ({exp.unit})",
                    xaxis_title=f"Actual Yield ({exp.unit})",
                    yaxis_title=f"Predicted Yield ({exp.unit})",
                    template="plotly_white",
                )
                st.plotly_chart(fig, width="stretch")

                latest_ds = prepare_yield_modeling_dataset(
                    prod_df, weather_df, crop_name=sel_crop, states=sel_states or None
                )
                future_df = forecast_next_year_yield(exp, latest_ds, rainfall_delta_pct=float(rain_delta))
                st.markdown(f"#### Next-Year Scenario Projection (Rainfall Change: {rain_delta:+d}%)")
                st.dataframe(future_df, width="stretch", hide_index=True)
                if not future_df.empty:
                    st.download_button(
                        "Download Yield Projection CSV",
                        data=future_df.to_csv(index=False).encode("utf-8"),
                        file_name=f"yield_projection_{sel_crop.lower().replace(' ', '_')}.csv",
                        mime="text/csv",
                    )

                imp_df = extract_feature_importance(exp)
                if not imp_df.empty:
                    st.plotly_chart(plot_feature_importance(imp_df, exp.best_model_name), width="stretch")

                st.markdown("**Model Limitations**")
                for lim in exp.limitations:
                    st.write(f"- {lim}")
            except ValueError as exc:
                st.warning(str(exc))

with tab_price:
    if market_df.empty:
        st.info("No market price records available for forecasting.")
    else:
        m_crops = sorted(market_df["crop_name"].dropna().unique().tolist())
        p1, p2, p3 = st.columns(3)
        sel_m_crop = p1.selectbox("Commodity", options=m_crops, key="ml_mkt_crop")
        mandis = ["All Mandis (Mean)"] + sorted(
            market_df[market_df["crop_name"] == sel_m_crop]["market_name"].dropna().unique().tolist()
        )
        sel_mandi = p2.selectbox("Mandi Scope", options=mandis, key="ml_mkt_mandi")
        holdout_pct = p3.slider("Holdout Test Share (%)", min_value=15, max_value=40, value=25, step=5)
        horizon = st.slider("Future Months to Forecast", min_value=1, max_value=6, value=3)

        if st.button("Run Chronological Market Forecast", type="primary"):
            try:
                m_exp = train_market_price_models(
                    market_df,
                    crop_name=sel_m_crop,
                    market_name=sel_mandi,
                    holdout_fraction=holdout_pct / 100.0,
                )
                log_analysis(
                    user.user_id,
                    "Market Price Forecasting",
                    f"commodity={sel_m_crop}; mandi={sel_mandi}; best={m_exp.best_model_name}",
                )

                k1, k2, k3 = st.columns(3)
                k1.metric("Train Period", m_exp.train_period, f"{m_exp.train_rows} months")
                k2.metric("Holdout Period", m_exp.test_period, f"{m_exp.test_rows} months")
                k3.metric("Top ML Model (by RMSE)", m_exp.best_model_name)

                st.markdown("#### Model Comparison vs 3-Month Moving Average Baseline")
                st.dataframe(m_exp.metrics_table, width="stretch", hide_index=True)

                p_df = m_exp.predictions_df
                fig_p = go.Figure()
                fig_p.add_trace(
                    go.Scatter(
                        x=p_df["date_label"],
                        y=p_df["actual_value"],
                        mode="lines+markers",
                        name="Actual Modal Price",
                        line={"color": "#1B4332", "width": 2.5},
                    )
                )
                fig_p.add_trace(
                    go.Scatter(
                        x=p_df["date_label"],
                        y=p_df["Baseline (3-Month Moving Avg)"],
                        mode="lines",
                        name="Baseline (3M MA)",
                        line={"color": "#94A3B8", "dash": "dot"},
                    )
                )
                best_row = m_exp.metrics_table[m_exp.metrics_table["Model"] == m_exp.best_model_name]
                rmse_band = float(best_row["RMSE"].iloc[0]) if not best_row.empty else 0.0
                if rmse_band > 0:
                    fig_p.add_trace(
                        go.Scatter(
                            x=p_df["date_label"],
                            y=p_df[m_exp.best_model_name] + rmse_band,
                            mode="lines",
                            line={"width": 0},
                            showlegend=False,
                            hoverinfo="skip",
                        )
                    )
                    fig_p.add_trace(
                        go.Scatter(
                            x=p_df["date_label"],
                            y=(p_df[m_exp.best_model_name] - rmse_band).clip(lower=0),
                            mode="lines",
                            line={"width": 0},
                            fill="tonexty",
                            fillcolor="rgba(217, 119, 6, 0.16)",
                            name=f"±1 Holdout RMSE (±{rmse_band:.1f})",
                        )
                    )
                fig_p.add_trace(
                    go.Scatter(
                        x=p_df["date_label"],
                        y=p_df[m_exp.best_model_name],
                        mode="lines+markers",
                        name=m_exp.best_model_name,
                        line={"color": "#D97706", "width": 2.2},
                    )
                )
                fig_p.update_layout(
                    title=f"Holdout Modal Price Forecast ({m_exp.unit})",
                    xaxis_title="Month",
                    yaxis_title=f"Modal Price ({m_exp.unit})",
                    template="plotly_white",
                )
                st.plotly_chart(fig_p, width="stretch")

                series_df = prepare_market_modeling_dataset(market_df, sel_m_crop, sel_mandi)
                next_months = forecast_next_months_price(m_exp, series_df, horizon_months=horizon)
                st.markdown("#### Iterative Short-Term Price Projections")
                st.dataframe(next_months, width="stretch", hide_index=True)
                if not next_months.empty:
                    st.download_button(
                        "Download Price Forecast CSV",
                        data=next_months.to_csv(index=False).encode("utf-8"),
                        file_name=f"price_forecast_{sel_m_crop.lower().replace(' ', '_')}.csv",
                        mime="text/csv",
                    )

                m_imp_df = extract_feature_importance(m_exp)
                if not m_imp_df.empty:
                    st.plotly_chart(plot_feature_importance(m_imp_df, m_exp.best_model_name), width="stretch")

                st.markdown("**Model Limitations**")
                for lim in m_exp.limitations:
                    st.write(f"- {lim}")
            except ValueError as exc:
                st.warning(str(exc))

render_footer("Predictive Analytics | Chronological Evaluation Only")
