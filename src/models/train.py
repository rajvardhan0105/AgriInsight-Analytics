"""Chronological training and evaluation for optional yield and market price forecasting."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import numpy as np
import pandas as pd
from sklearn.ensemble import GradientBoostingRegressor, RandomForestRegressor
from sklearn.linear_model import LinearRegression
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score


@dataclass
class ForecastExperimentResult:
    """Holdout metrics, model comparison table, and predictions for a chronological split."""

    task_name: str
    target_label: str
    unit: str
    train_period: str
    test_period: str
    train_rows: int
    test_rows: int
    metrics_table: pd.DataFrame
    best_model_name: str
    best_model: Any
    predictions_df: pd.DataFrame
    feature_columns: list[str]
    limitations: list[str]


def _evaluate_predictions(y_true: np.ndarray, y_pred: np.ndarray) -> dict[str, float]:
    mae = float(mean_absolute_error(y_true, y_pred))
    rmse = float(np.sqrt(mean_squared_error(y_true, y_pred)))
    r2 = float(r2_score(y_true, y_pred)) if len(y_true) > 1 and np.var(y_true) > 0 else 0.0
    return {"MAE": round(mae, 4), "RMSE": round(rmse, 4), "R2": round(r2, 4)}


def prepare_yield_modeling_dataset(
    production_df: pd.DataFrame,
    weather_df: pd.DataFrame,
    crop_name: str,
    states: list[str] | None = None,
) -> pd.DataFrame:
    """Build chronologically ordered district-year modeling table with lag yield & aligned rainfall."""
    sub = production_df[production_df["crop_name"] == crop_name].copy()
    if states:
        sub = sub[sub["state_name"].isin(states)]
    if sub.empty:
        return pd.DataFrame()

    # Aggregate if crop has multiple seasons in same district-year
    prod_agg = (
        sub.groupby(["state_name", "district_name", "year"], as_index=False)
        .agg(
            area_hectares=("area_hectares", "sum"),
            production_tonnes=("production_tonnes", "sum"),
        )
        .sort_values(["state_name", "district_name", "year"])
    )
    prod_agg["yield_value"] = prod_agg["production_tonnes"] / prod_agg["area_hectares"].replace(0, np.nan)
    prod_agg = prod_agg.dropna(subset=["yield_value"]).reset_index(drop=True)

    # Lag-1 yield per district (strictly past observation)
    prod_agg["prev_year_yield"] = prod_agg.groupby(["state_name", "district_name"])["yield_value"].shift(1)

    if not weather_df.empty:
        w_agg = (
            weather_df.groupby(["state_name", "district_name", "year"], as_index=False)
            .agg(
                annual_rainfall_mm=("rainfall_mm", "sum"),
                mean_temperature_c=("temperature_c", "mean"),
            )
        )
        merged = pd.merge(
            prod_agg, w_agg, on=["state_name", "district_name", "year"], how="left"
        )
    else:
        merged = prod_agg
        merged["annual_rainfall_mm"] = np.nan
        merged["mean_temperature_c"] = np.nan

    merged = merged.dropna(subset=["prev_year_yield", "area_hectares", "yield_value"]).copy()
    # Fill missing weather covariates only with training-safe medians later or drop if missing
    return merged.sort_values(["year", "state_name", "district_name"]).reset_index(drop=True)


def train_yield_forecast_models(
    production_df: pd.DataFrame,
    weather_df: pd.DataFrame,
    crop_name: str,
    split_year: int = 2022,
    states: list[str] | None = None,
) -> ForecastExperimentResult:
    """Train & evaluate yield models strictly on a chronological holdout (year > split_year)."""
    dataset = prepare_yield_modeling_dataset(production_df, weather_df, crop_name, states=states)
    if dataset.empty:
        raise ValueError(f"No modeling observations available for crop '{crop_name}'.")

    train_df = dataset[dataset["year"] <= split_year].copy()
    test_df = dataset[dataset["year"] > split_year].copy()
    if len(train_df) < 8 or len(test_df) < 3:
        raise ValueError(
            f"Chronological split at {split_year} leaves insufficient data "
            f"(train={len(train_df)}, test={len(test_df)}). Adjust split year or broaden state filter."
        )

    feature_cols = ["year", "area_hectares", "prev_year_yield"]
    for optional_col in ("annual_rainfall_mm", "mean_temperature_c"):
        if train_df[optional_col].notna().sum() >= 5:
            med_val = float(train_df[optional_col].median())
            train_df[optional_col] = train_df[optional_col].fillna(med_val)
            test_df[optional_col] = test_df[optional_col].fillna(med_val)
            feature_cols.append(optional_col)

    X_train = train_df[feature_cols].to_numpy(dtype=float)
    y_train = train_df["yield_value"].to_numpy(dtype=float)
    X_test = test_df[feature_cols].to_numpy(dtype=float)
    y_test = test_df["yield_value"].to_numpy(dtype=float)

    # Baseline: persistence / last-year yield (prev_year_yield)
    baseline_pred = test_df["prev_year_yield"].to_numpy(dtype=float)

    candidates = {
        "Linear Regression": LinearRegression(),
        "Random Forest Regressor": RandomForestRegressor(
            n_estimators=120, max_depth=8, random_state=42
        ),
        "Gradient Boosting Regressor": GradientBoostingRegressor(
            n_estimators=100, max_depth=3, learning_rate=0.08, random_state=42
        ),
    }

    metrics_rows = [
        {"Model": "Baseline (Previous Year Yield)", **_evaluate_predictions(y_test, baseline_pred)}
    ]
    preds_df = test_df[["state_name", "district_name", "year", "yield_value"]].copy()
    preds_df.rename(columns={"yield_value": "actual_value"}, inplace=True)
    preds_df["Baseline (Previous Year Yield)"] = np.round(baseline_pred, 4)

    fitted_models: dict[str, Any] = {}
    for name, estimator in candidates.items():
        estimator.fit(X_train, y_train)
        pred = estimator.predict(X_test)
        preds_df[name] = np.round(pred, 4)
        metrics_rows.append({"Model": name, **_evaluate_predictions(y_test, pred)})
        fitted_models[name] = estimator

    metrics_table = pd.DataFrame(metrics_rows).sort_values("RMSE").reset_index(drop=True)
    ml_only = metrics_table[metrics_table["Model"] != "Baseline (Previous Year Yield)"]
    best_name = str(ml_only.iloc[0]["Model"])

    return ForecastExperimentResult(
        task_name=f"Crop Yield Estimation — {crop_name}",
        target_label="Yield (Tonnes/Ha)",
        unit="Tonnes/Ha",
        train_period=f"{int(train_df['year'].min())}–{int(train_df['year'].max())}",
        test_period=f"{int(test_df['year'].min())}–{int(test_df['year'].max())}",
        train_rows=int(len(train_df)),
        test_rows=int(len(test_df)),
        metrics_table=metrics_table,
        best_model_name=best_name,
        best_model=fitted_models[best_name],
        predictions_df=preds_df,
        feature_columns=feature_cols,
        limitations=[
            "Trained on historical district-level averages; cannot predict individual farm-level yields.",
            "Does not incorporate irrigation efficiency, fertilizer dosage timings, pest outbreaks, or extreme daily weather events.",
            "Chronological holdout split prevents future data leakage, but structural shifts in policy or seed varieties can reduce accuracy.",
        ],
    )


def prepare_market_modeling_dataset(
    market_df: pd.DataFrame,
    crop_name: str,
    market_name: str | None = None,
) -> pd.DataFrame:
    """Build monthly time-series table for commodity modal price forecasting."""
    sub = market_df[market_df["crop_name"] == crop_name].copy()
    if market_name and market_name != "All Mandis (Mean)":
        sub = sub[sub["market_name"] == market_name]
    if sub.empty:
        return pd.DataFrame()

    sub["price_dt"] = pd.to_datetime(sub["price_date"], errors="coerce")
    sub = sub.dropna(subset=["price_dt", "modal_price"]).copy()
    sub["year_month"] = sub["price_dt"].dt.to_period("M").dt.to_timestamp()

    monthly = (
        sub.groupby("year_month", as_index=False)
        .agg(
            modal_price=("modal_price", "mean"),
            arrivals=("arrivals", "sum"),
        )
        .sort_values("year_month")
        .reset_index(drop=True)
    )
    monthly["month_num"] = monthly["year_month"].dt.month
    monthly["month_sin"] = np.sin(2.0 * np.pi * monthly["month_num"] / 12.0)
    monthly["month_cos"] = np.cos(2.0 * np.pi * monthly["month_num"] / 12.0)
    monthly["time_idx"] = np.arange(len(monthly), dtype=float)
    monthly["lag_1_price"] = monthly["modal_price"].shift(1)
    monthly["lag_2_price"] = monthly["modal_price"].shift(2)
    monthly["rolling_3m_mean"] = monthly["modal_price"].shift(1).rolling(3).mean()
    return monthly.dropna(subset=["lag_1_price", "lag_2_price", "rolling_3m_mean"]).reset_index(drop=True)


def train_market_price_models(
    market_df: pd.DataFrame,
    crop_name: str,
    market_name: str | None = None,
    holdout_fraction: float = 0.25,
) -> ForecastExperimentResult:
    """Train & evaluate market price models with chronological split vs 3-month moving-average baseline."""
    series_df = prepare_market_modeling_dataset(market_df, crop_name, market_name=market_name)
    if len(series_df) < 16:
        raise ValueError(
            f"At least 16 monthly observations after lag creation are required (found {len(series_df)})."
        )

    split_idx = max(10, int(len(series_df) * (1.0 - holdout_fraction)))
    if split_idx >= len(series_df) - 2:
        split_idx = len(series_df) - 3

    train_df = series_df.iloc[:split_idx].copy()
    test_df = series_df.iloc[split_idx:].copy()

    feature_cols = [
        "time_idx",
        "month_sin",
        "month_cos",
        "lag_1_price",
        "lag_2_price",
        "rolling_3m_mean",
    ]
    if train_df["arrivals"].notna().all() and test_df["arrivals"].notna().all():
        feature_cols.append("arrivals")

    X_train = train_df[feature_cols].to_numpy(dtype=float)
    y_train = train_df["modal_price"].to_numpy(dtype=float)
    X_test = test_df[feature_cols].to_numpy(dtype=float)
    y_test = test_df["modal_price"].to_numpy(dtype=float)

    baseline_pred = test_df["rolling_3m_mean"].to_numpy(dtype=float)
    candidates = {
        "Linear Regression": LinearRegression(),
        "Random Forest Regressor": RandomForestRegressor(
            n_estimators=120, max_depth=6, random_state=42
        ),
        "Gradient Boosting Regressor": GradientBoostingRegressor(
            n_estimators=90, max_depth=3, learning_rate=0.08, random_state=42
        ),
    }

    metrics_rows = [
        {"Model": "Baseline (3-Month Moving Avg)", **_evaluate_predictions(y_test, baseline_pred)}
    ]
    preds_df = test_df[["year_month", "modal_price"]].copy()
    preds_df.rename(columns={"modal_price": "actual_value"}, inplace=True)
    preds_df["date_label"] = preds_df["year_month"].dt.strftime("%Y-%m")
    preds_df["Baseline (3-Month Moving Avg)"] = np.round(baseline_pred, 2)

    fitted_models: dict[str, Any] = {}
    for name, estimator in candidates.items():
        estimator.fit(X_train, y_train)
        pred = estimator.predict(X_test)
        preds_df[name] = np.round(pred, 2)
        metrics_rows.append({"Model": name, **_evaluate_predictions(y_test, pred)})
        fitted_models[name] = estimator

    metrics_table = pd.DataFrame(metrics_rows).sort_values("RMSE").reset_index(drop=True)
    ml_only = metrics_table[metrics_table["Model"] != "Baseline (3-Month Moving Avg)"]
    best_name = str(ml_only.iloc[0]["Model"])

    return ForecastExperimentResult(
        task_name=f"Market Price Forecasting — {crop_name} ({market_name or 'All Mandis'})",
        target_label="Modal Price (INR/Quintal)",
        unit="INR/Quintal",
        train_period=(
            f"{train_df['year_month'].min().strftime('%Y-%m')} to "
            f"{train_df['year_month'].max().strftime('%Y-%m')}"
        ),
        test_period=(
            f"{test_df['year_month'].min().strftime('%Y-%m')} to "
            f"{test_df['year_month'].max().strftime('%Y-%m')}"
        ),
        train_rows=int(len(train_df)),
        test_rows=int(len(test_df)),
        metrics_table=metrics_table,
        best_model_name=best_name,
        best_model=fitted_models[best_name],
        predictions_df=preds_df,
        feature_columns=feature_cols,
        limitations=[
            "Mandi prices depend on quality grades, MSP announcements, export policies, and supply shocks not captured in historical lags.",
            "Aggregated monthly modal prices smooth over daily intra-month price volatility.",
            "Intended for academic exploration and trend comparison, not commercial trading guarantees.",
        ],
    )


def extract_feature_importance(experiment: ForecastExperimentResult) -> pd.DataFrame:
    """Return normalized feature importance or coefficient magnitude for the best fitted model."""
    model = experiment.best_model
    cols = experiment.feature_columns
    if not cols or model is None:
        return pd.DataFrame()

    raw_scores: np.ndarray | None = None
    method = "Importance"
    if hasattr(model, "feature_importances_"):
        raw_scores = np.asarray(model.feature_importances_, dtype=float)
        method = "Tree Feature Importance"
    elif hasattr(model, "coef_"):
        raw_scores = np.abs(np.asarray(model.coef_, dtype=float)).ravel()
        method = "Absolute Linear Coefficient"

    if raw_scores is None or len(raw_scores) != len(cols):
        return pd.DataFrame()

    total = float(np.sum(raw_scores))
    pct_scores = (raw_scores / total * 100.0) if total > 0 else np.zeros_like(raw_scores)
    return (
        pd.DataFrame(
            {
                "feature": cols,
                "relative_importance_pct": np.round(pct_scores, 2),
                "method": method,
            }
        )
        .sort_values("relative_importance_pct", ascending=False)
        .reset_index(drop=True)
    )
