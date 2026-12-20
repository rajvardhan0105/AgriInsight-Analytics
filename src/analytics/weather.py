"""Weather, rainfall seasonality, and climate-production alignment analytics."""

from __future__ import annotations

import pandas as pd

from src.analytics.kpis import compute_correlation
from src.preprocessing.transformations import align_production_with_weather, enrich_weather_features


def annual_rainfall_summary(weather_df: pd.DataFrame) -> pd.DataFrame:
    """Compute annual mean district rainfall and mean temperature across filtered stations."""
    if weather_df.empty:
        return pd.DataFrame()
    dist_yr = (
        weather_df.groupby(["state_name", "district_name", "year"], as_index=False)
        .agg(
            district_annual_rain_mm=("rainfall_mm", "sum"),
            district_mean_temp_c=("temperature_c", "mean"),
        )
    )
    return (
        dist_yr.groupby("year", as_index=False)
        .agg(
            mean_annual_rainfall_mm=("district_annual_rain_mm", "mean"),
            total_station_rainfall_mm=("district_annual_rain_mm", "sum"),
            mean_temperature_c=("district_mean_temp_c", "mean"),
            districts_reported=("district_name", "nunique"),
        )
        .sort_values("year")
    )


def seasonal_rainfall_summary(weather_df: pd.DataFrame) -> pd.DataFrame:
    """Aggregate average district seasonal rainfall by year and meteorological season."""
    if weather_df.empty:
        return pd.DataFrame()
    enriched = enrich_weather_features(weather_df)
    dist_season = (
        enriched.groupby(["state_name", "district_name", "year", "weather_season"], as_index=False)
        .agg(
            seasonal_rain_mm=("rainfall_mm", "sum"),
            seasonal_temp_c=("temperature_c", "mean"),
        )
    )
    return (
        dist_season.groupby(["year", "weather_season"], as_index=False)
        .agg(
            avg_rainfall_mm=("seasonal_rain_mm", "mean"),
            avg_temperature_c=("seasonal_temp_c", "mean"),
        )
        .sort_values(["year", "weather_season"])
    )


def state_climate_summary(weather_df: pd.DataFrame) -> pd.DataFrame:
    """Compare average annual district rainfall and temperature across states."""
    if weather_df.empty:
        return pd.DataFrame()
    dist_yr = (
        weather_df.groupby(["state_name", "district_name", "year"], as_index=False)
        .agg(
            annual_rain_mm=("rainfall_mm", "sum"),
            mean_temp_c=("temperature_c", "mean"),
        )
    )
    return (
        dist_yr.groupby("state_name", as_index=False)
        .agg(
            avg_annual_rainfall_mm=("annual_rain_mm", "mean"),
            min_annual_rainfall_mm=("annual_rain_mm", "min"),
            max_annual_rainfall_mm=("annual_rain_mm", "max"),
            mean_temperature_c=("mean_temp_c", "mean"),
            districts_covered=("district_name", "nunique"),
        )
        .sort_values("avg_annual_rainfall_mm", ascending=False)
    )


def correlate_weather_and_production(
    production_df: pd.DataFrame, weather_df: pd.DataFrame
) -> tuple[pd.DataFrame, dict]:
    """Align production and rainfall by (state, district, year) and compute exploratory correlations."""
    aligned = align_production_with_weather(production_df, weather_df)
    if aligned.empty:
        return aligned, {
            "rainfall_vs_yield_pearson": compute_correlation(aligned, "annual_rainfall_mm", "weighted_yield"),
            "rainfall_vs_production_pearson": compute_correlation(aligned, "annual_rainfall_mm", "total_production_tonnes"),
        }
    return aligned, {
        "rainfall_vs_yield_pearson": compute_correlation(
            aligned, "annual_rainfall_mm", "weighted_yield", method="pearson"
        ),
        "rainfall_vs_yield_spearman": compute_correlation(
            aligned, "annual_rainfall_mm", "weighted_yield", method="spearman"
        ),
        "rainfall_vs_production_pearson": compute_correlation(
            aligned, "annual_rainfall_mm", "total_production_tonnes", method="pearson"
        ),
    }


def compute_rainfall_anomalies(weather_df: pd.DataFrame) -> pd.DataFrame:
    """Compute annual rainfall % departure from multi-year baseline and classify monsoon years."""
    annual = annual_rainfall_summary(weather_df)
    if annual.empty:
        return pd.DataFrame()
    baseline = float(annual["mean_annual_rainfall_mm"].mean())
    out = annual.copy()
    out["baseline_mean_mm"] = round(baseline, 2)
    if baseline > 0:
        out["departure_pct"] = (
            ((out["mean_annual_rainfall_mm"] - baseline) / baseline) * 100.0
        ).round(2)
    else:
        out["departure_pct"] = 0.0

    def _classify(dep: float) -> str:
        if dep < -15.0:
            return "Deficit (<-15%)"
        if dep > 15.0:
            return "Excess (>+15%)"
        return "Normal (-15% to +15%)"

    out["monsoon_status"] = out["departure_pct"].apply(_classify)
    out["mean_annual_rainfall_mm"] = out["mean_annual_rainfall_mm"].round(2)
    out["mean_temperature_c"] = out["mean_temperature_c"].round(2)
    return out
