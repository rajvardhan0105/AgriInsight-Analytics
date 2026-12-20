"""Agricultural market price trends, mandi comparisons, and arrivals analytics."""

from __future__ import annotations

import pandas as pd

from src.preprocessing.transformations import enrich_market_features


def market_kpis(market_df: pd.DataFrame) -> dict:
    """Compute summary market KPIs while clearly recording aggregation and units."""
    if market_df.empty:
        return {
            "records": 0,
            "commodities": 0,
            "mandis": 0,
            "avg_modal_price": None,
            "min_observed_price": None,
            "max_observed_price": None,
            "total_arrivals_tonnes": 0.0,
            "price_unit": "INR/Quintal",
            "date_start": None,
            "date_end": None,
        }

    valid_modal = market_df["modal_price"].dropna()
    units = market_df["price_unit"].dropna().unique().tolist()
    unit_label = units[0] if len(units) == 1 else "Mixed Units (check unit column)"
    dates = pd.to_datetime(market_df["price_date"], errors="coerce").dropna()

    return {
        "records": int(len(market_df)),
        "commodities": int(market_df["crop_name"].nunique()),
        "mandis": int(market_df["market_name"].nunique()),
        "avg_modal_price": round(float(valid_modal.mean()), 2) if not valid_modal.empty else None,
        "min_observed_price": round(float(market_df["min_price"].dropna().min()), 2)
        if not market_df["min_price"].dropna().empty
        else None,
        "max_observed_price": round(float(market_df["max_price"].dropna().max()), 2)
        if not market_df["max_price"].dropna().empty
        else None,
        "total_arrivals_tonnes": round(float(market_df["arrivals"].dropna().sum()), 2),
        "price_unit": unit_label,
        "date_start": dates.min().strftime("%Y-%m-%d") if not dates.empty else None,
        "date_end": dates.max().strftime("%Y-%m-%d") if not dates.empty else None,
    }


def monthly_price_trend(market_df: pd.DataFrame) -> pd.DataFrame:
    """Aggregate monthly min, modal, max prices and total arrivals."""
    if market_df.empty:
        return pd.DataFrame()
    enriched = enrich_market_features(market_df)
    return (
        enriched.groupby("year_month", as_index=False)
        .agg(
            mean_min_price=("min_price", "mean"),
            mean_modal_price=("modal_price", "mean"),
            mean_max_price=("max_price", "mean"),
            total_arrivals=("arrivals", "sum"),
            observations=("modal_price", "count"),
        )
        .sort_values("year_month")
        .round(2)
    )


def compare_mandis(market_df: pd.DataFrame) -> pd.DataFrame:
    """Compare selected mandis on average modal price, spread, CV%, and total arrivals."""
    if market_df.empty:
        return pd.DataFrame()
    enriched = enrich_market_features(market_df)
    grouped = (
        enriched.groupby(["state_name", "district_name", "market_name", "price_unit"], as_index=False)
        .agg(
            observations=("modal_price", "count"),
            avg_modal_price=("modal_price", "mean"),
            std_modal_price=("modal_price", "std"),
            avg_min_price=("min_price", "mean"),
            avg_max_price=("max_price", "mean"),
            avg_spread=("price_spread", "mean"),
            total_arrivals=("arrivals", "sum"),
        )
        .sort_values("avg_modal_price", ascending=False)
    )
    grouped["volatility_cv_pct"] = (
        (grouped["std_modal_price"] / grouped["avg_modal_price"].replace(0, pd.NA)) * 100.0
    ).round(2)
    return grouped.round(2)


def seasonal_price_index(market_df: pd.DataFrame) -> pd.DataFrame:
    """Compute month-of-year (Jan-Dec) seasonal price index (100 = overall mean modal price)."""
    if market_df.empty:
        return pd.DataFrame()
    enriched = enrich_market_features(market_df)
    valid = enriched.dropna(subset=["month_num", "modal_price"]).copy()
    if valid.empty:
        return pd.DataFrame()
    overall_mean = float(valid["modal_price"].mean())
    month_names = {
        1: "Jan", 2: "Feb", 3: "Mar", 4: "Apr", 5: "May", 6: "Jun",
        7: "Jul", 8: "Aug", 9: "Sep", 10: "Oct", 11: "Nov", 12: "Dec",
    }
    grouped = (
        valid.groupby("month_num", as_index=False)
        .agg(
            avg_modal_price=("modal_price", "mean"),
            avg_arrivals=("arrivals", "mean"),
            observations=("modal_price", "count"),
        )
        .sort_values("month_num")
    )
    grouped["month_label"] = grouped["month_num"].astype(int).map(month_names)
    grouped["seasonal_index"] = (
        (grouped["avg_modal_price"] / overall_mean) * 100.0
        if overall_mean > 0
        else 100.0
    )
    return grouped.round(2)
