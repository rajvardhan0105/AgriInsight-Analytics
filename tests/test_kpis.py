"""Tests verifying KPI arithmetic, correlation math, and empty-filter resilience."""

from __future__ import annotations

import pandas as pd

from src.analytics.kpis import (
    compute_correlation,
    compute_production_kpis,
    compute_yoy_change,
)
from src.analytics.market import market_kpis
from src.analytics.production import annual_production_trend
from src.visualization.charts import (
    plot_annual_production_and_yield,
    plot_market_price_band,
    plot_rainfall_vs_yield_scatter,
)


def test_kpis_match_manual_calculations() -> None:
    df = pd.DataFrame(
        {
            "state_name": ["Punjab", "Punjab", "Haryana", "Haryana"],
            "district_name": ["Ludhiana", "Amritsar", "Karnal", "Hisar"],
            "crop_name": ["Wheat", "Wheat", "Wheat", "Rice"],
            "year": [2022, 2022, 2023, 2023],
            "season": ["Rabi", "Rabi", "Rabi", "Kharif"],
            "area_hectares": [100.0, 100.0, 150.0, 50.0],
            "production_tonnes": [400.0, 600.0, 750.0, 450.0],
            "yield_value": [4.0, 6.0, 5.0, 9.0],
        }
    )
    kpis = compute_production_kpis(df)
    # 2022 total = 1000t / 200ha = 5.0 t/ha; 2023 total = 1200t / 200ha = 6.0 t/ha
    # Overall = 2200t / 400ha = 5.5 t/ha; YoY prod = (1200 - 1000)/1000 * 100 = +20.0%
    assert kpis["total_production_tonnes"] == 2200.0
    assert kpis["total_area_hectares"] == 400.0
    assert kpis["weighted_yield_t_ha"] == 5.5
    assert kpis["yoy_production_pct"] == 20.0
    assert kpis["yoy_yield_pct"] == 20.0
    assert kpis["distinct_states"] == 2
    assert kpis["distinct_crops"] == 2


def test_yoy_handles_zero_and_missing_safely() -> None:
    assert compute_yoy_change(150.0, 0.0) is None
    assert compute_yoy_change(150.0, None) is None
    assert compute_yoy_change(120.0, 100.0) == 20.0


def test_empty_dataframes_do_not_crash_kpis_or_charts() -> None:
    empty_prod = pd.DataFrame(
        columns=["state_name", "district_name", "crop_name", "year", "season", "area_hectares", "production_tonnes", "yield_value"]
    )
    kpis = compute_production_kpis(empty_prod)
    assert kpis["total_production_tonnes"] == 0.0
    assert kpis["weighted_yield_t_ha"] is None

    empty_mkt = pd.DataFrame(
        columns=["crop_name", "market_name", "price_date", "min_price", "max_price", "modal_price", "price_unit", "arrivals"]
    )
    mkpis = market_kpis(empty_mkt)
    assert mkpis["records"] == 0

    fig1 = plot_annual_production_and_yield(annual_production_trend(empty_prod))
    fig2 = plot_market_price_band(pd.DataFrame(), "Wheat")
    fig3 = plot_rainfall_vs_yield_scatter(pd.DataFrame())
    assert fig1 is not None and fig2 is not None and fig3 is not None


def test_correlation_computes_exact_linear_relationship_and_caveat() -> None:
    df = pd.DataFrame({"rain": [100.0, 200.0, 300.0, 400.0], "yld": [2.0, 4.0, 6.0, 8.0]})
    res = compute_correlation(df, "rain", "yld", method="pearson")
    assert res["r"] == 1.0
    assert res["n"] == 4
    assert "causation" in res["note"].lower()
