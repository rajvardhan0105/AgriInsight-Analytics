"""Tests verifying chronological holdout splitting and baseline comparisons for ML modules."""

from __future__ import annotations

import pandas as pd

from src.database.repository import fetch_market_data, fetch_production_data, fetch_weather_data
from src.database.seed import ensure_seeded_database
from src.models.train import (
    extract_feature_importance,
    train_market_price_models,
    train_yield_forecast_models,
)


def test_yield_forecast_uses_chronological_holdout_split() -> None:
    ensure_seeded_database()
    prod_df = fetch_production_data()
    weather_df = fetch_weather_data()

    exp = train_yield_forecast_models(
        prod_df, weather_df, crop_name="Wheat", split_year=2022, states=["Punjab"]
    )
    assert exp.train_rows > 0
    assert exp.test_rows > 0
    assert int(exp.predictions_df["year"].min()) > 2022
    assert "Baseline (Previous Year Yield)" in exp.metrics_table["Model"].values
    assert {"MAE", "RMSE", "R2"}.issubset(exp.metrics_table.columns)
    imp = extract_feature_importance(exp)
    assert not imp.empty
    assert abs(float(imp["relative_importance_pct"].sum()) - 100.0) <= 0.2


def test_market_forecast_uses_chronological_holdout_split() -> None:
    ensure_seeded_database()
    market_df = fetch_market_data()
    exp = train_market_price_models(market_df, crop_name="Wheat", market_name="Khanna Mandi")

    assert exp.train_rows > 0
    assert exp.test_rows > 0
    assert "Baseline (3-Month Moving Avg)" in exp.metrics_table["Model"].values
    # Verify chronological ordering of holdout predictions
    dates = pd.to_datetime(exp.predictions_df["year_month"])
    assert dates.is_monotonic_increasing
