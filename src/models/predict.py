"""Next-period scenario forecasting helpers built on trained chronological models."""

from __future__ import annotations

import numpy as np
import pandas as pd

from src.models.train import ForecastExperimentResult


def forecast_next_year_yield(
    experiment: ForecastExperimentResult,
    latest_rows: pd.DataFrame,
    rainfall_delta_pct: float = 0.0,
) -> pd.DataFrame:
    """Project next-year district yield under an optional rainfall scenario adjustment."""
    if latest_rows.empty:
        return pd.DataFrame()

    df = latest_rows.sort_values("year").groupby(["state_name", "district_name"], as_index=False).tail(1).copy()
    next_year = int(df["year"].max()) + 1

    scenario_df = pd.DataFrame(
        {
            "state_name": df["state_name"].values,
            "district_name": df["district_name"].values,
            "forecast_year": next_year,
            "year": next_year,
            "area_hectares": df["area_hectares"].values,
            "prev_year_yield": df["yield_value"].values,
        }
    )
    if "annual_rainfall_mm" in experiment.feature_columns:
        rain_base = df["annual_rainfall_mm"].fillna(df["annual_rainfall_mm"].median())
        scenario_df["annual_rainfall_mm"] = rain_base * (1.0 + rainfall_delta_pct / 100.0)
    if "mean_temperature_c" in experiment.feature_columns:
        scenario_df["mean_temperature_c"] = df["mean_temperature_c"].fillna(
            df["mean_temperature_c"].median()
        )

    X_future = scenario_df[experiment.feature_columns].to_numpy(dtype=float)
    preds = experiment.best_model.predict(X_future)
    scenario_df["predicted_yield_t_ha"] = np.round(np.maximum(0.0, preds), 3)
    return scenario_df[
        ["state_name", "district_name", "forecast_year", "prev_year_yield", "predicted_yield_t_ha"]
    ].sort_values("predicted_yield_t_ha", ascending=False)


def forecast_next_months_price(
    experiment: ForecastExperimentResult,
    series_df: pd.DataFrame,
    horizon_months: int = 3,
) -> pd.DataFrame:
    """Iteratively forecast upcoming months of modal price using the trained best model."""
    if series_df.empty or horizon_months < 1:
        return pd.DataFrame()

    history = series_df.sort_values("year_month").copy()
    last_date = pd.Timestamp(history["year_month"].max())
    last_time_idx = float(history["time_idx"].max())
    recent_prices = history["modal_price"].tail(3).tolist()
    median_arrivals = float(history["arrivals"].median()) if "arrivals" in history.columns else 0.0

    rows: list[dict] = []
    for step in range(1, horizon_months + 1):
        target_dt = last_date + pd.DateOffset(months=step)
        m = target_dt.month
        lag1 = recent_prices[-1]
        lag2 = recent_prices[-2] if len(recent_prices) >= 2 else lag1
        roll3 = float(np.mean(recent_prices[-3:]))

        feat_map = {
            "time_idx": last_time_idx + step,
            "month_sin": float(np.sin(2.0 * np.pi * m / 12.0)),
            "month_cos": float(np.cos(2.0 * np.pi * m / 12.0)),
            "lag_1_price": lag1,
            "lag_2_price": lag2,
            "rolling_3m_mean": roll3,
            "arrivals": median_arrivals,
        }
        X_step = np.array([[feat_map[c] for c in experiment.feature_columns]], dtype=float)
        pred_price = max(0.0, float(experiment.best_model.predict(X_step)[0]))
        recent_prices.append(pred_price)
        rows.append(
            {
                "forecast_month": target_dt.strftime("%Y-%m"),
                "predicted_modal_price": round(pred_price, 2),
                "unit": experiment.unit,
                "model_used": experiment.best_model_name,
            }
        )
    return pd.DataFrame(rows)
