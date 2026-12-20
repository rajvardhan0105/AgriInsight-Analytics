"""Domain transformations and cross-dataset alignment utilities."""

from __future__ import annotations

import pandas as pd


def map_month_to_agri_season(month: int) -> str:
    """Map calendar month (1-12) to Indian meteorological / cropping seasons."""
    if month in (6, 7, 8, 9):
        return "Monsoon / Kharif (Jun-Sep)"
    if month in (10, 11):
        return "Post-Monsoon (Oct-Nov)"
    if month in (12, 1, 2):
        return "Winter / Rabi (Dec-Feb)"
    return "Summer / Zaid (Mar-May)"


def enrich_weather_features(weather_df: pd.DataFrame) -> pd.DataFrame:
    """Add parsed month and meteorological season labels to weather observations."""
    if weather_df.empty:
        return weather_df.copy()
    out = weather_df.copy()
    dt = pd.to_datetime(out["observation_date"], errors="coerce")
    out["month"] = dt.dt.month
    out["month_name"] = dt.dt.strftime("%b")
    out["weather_season"] = out["month"].apply(
        lambda m: map_month_to_agri_season(int(m)) if pd.notna(m) else "Unknown"
    )
    return out


def enrich_market_features(market_df: pd.DataFrame) -> pd.DataFrame:
    """Add parsed year-month and price spread metrics to market records."""
    if market_df.empty:
        return market_df.copy()
    out = market_df.copy()
    dt = pd.to_datetime(out["price_date"], errors="coerce")
    out["year"] = dt.dt.year
    out["month_num"] = dt.dt.month
    out["year_month"] = dt.dt.to_period("M").astype(str)
    out["price_spread"] = out["max_price"] - out["min_price"]
    return out


def align_production_with_weather(
    production_df: pd.DataFrame,
    weather_df: pd.DataFrame,
) -> pd.DataFrame:
    """Align production and weather at (state_name, district_name, year) level without mismatching keys."""
    if production_df.empty or weather_df.empty:
        return pd.DataFrame()

    prod_annual = (
        production_df.groupby(["state_name", "district_name", "year"], as_index=False)
        .agg(
            total_area_hectares=("area_hectares", "sum"),
            total_production_tonnes=("production_tonnes", "sum"),
        )
    )
    prod_annual["weighted_yield"] = (
        prod_annual["total_production_tonnes"]
        / prod_annual["total_area_hectares"].replace(0, pd.NA)
    )

    weather_annual = (
        weather_df.groupby(["state_name", "district_name", "year"], as_index=False)
        .agg(
            annual_rainfall_mm=("rainfall_mm", "sum"),
            mean_temperature_c=("temperature_c", "mean"),
            weather_obs_count=("rainfall_mm", "count"),
        )
    )

    aligned = pd.merge(
        prod_annual,
        weather_annual,
        on=["state_name", "district_name", "year"],
        how="inner",
    )
    return aligned


def classify_soil_ph(ph_value: float | None) -> str:
    """Classify soil pH into standard agronomic pH bands."""
    if ph_value is None or pd.isna(ph_value):
        return "Unknown"
    if ph_value < 6.5:
        return "Acidic (< 6.5)"
    if ph_value <= 7.5:
        return "Neutral (6.5 - 7.5)"
    return "Alkaline (> 7.5)"
