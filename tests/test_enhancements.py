"""Tests for auto-seeding, benchmark comparisons, weather anomalies, soil NPK adequacy, and market indices."""

from __future__ import annotations

import pandas as pd

from src.analytics.market import compare_mandis, seasonal_price_index
from src.analytics.production import benchmark_state_vs_national
from src.analytics.soil import classify_nutrient_adequacy
from src.analytics.weather import compute_rainfall_anomalies
from src.database.repository import fetch_table_counts
from src.database.seed import ensure_seeded_database
from src.visualization.charts import (
    plot_feature_importance,
    plot_mandi_volatility_quadrant,
    plot_nutrient_adequacy_stacked,
    plot_rainfall_anomalies,
    plot_seasonal_price_index,
    plot_state_vs_national_benchmark,
)


def test_ensure_seeded_database_populates_fresh_sqlite_and_is_idempotent(tmp_path) -> None:
    db_file = tmp_path / "fresh_clone.db"
    first_seeded = ensure_seeded_database(db_path=db_file)
    assert first_seeded is True

    counts = fetch_table_counts(db_path=db_file)
    assert counts["users"] == 3
    assert counts["production"] > 0
    assert counts["weather"] > 0
    assert counts["soil"] > 0
    assert counts["market_prices"] > 0

    second_seeded = ensure_seeded_database(db_path=db_file)
    assert second_seeded is False


def test_benchmark_state_vs_national_computes_exact_yield_gap() -> None:
    df = pd.DataFrame(
        {
            "state_name": ["Punjab", "Haryana", "Uttar Pradesh"],
            "district_name": ["Ludhiana", "Karnal", "Meerut"],
            "crop_name": ["Wheat", "Wheat", "Wheat"],
            "year": [2024, 2024, 2024],
            "season": ["Rabi", "Rabi", "Rabi"],
            "area_hectares": [100.0, 100.0, 100.0],
            "production_tonnes": [500.0, 400.0, 400.0],
        }
    )
    bench = benchmark_state_vs_national(df, target_state="Punjab")
    assert len(bench) == 1
    assert bench.loc[0, "Punjab_yield_t_ha"] == 5.0
    assert bench.loc[0, "rest_of_india_yield_t_ha"] == 4.0
    assert bench.loc[0, "yield_diff_pct"] == 25.0
    assert plot_state_vs_national_benchmark(bench) is not None
    assert plot_state_vs_national_benchmark(pd.DataFrame()) is not None


def test_rainfall_anomalies_classify_deficit_normal_excess() -> None:
    weather = pd.DataFrame(
        {
            "state_name": ["Punjab", "Punjab", "Punjab"],
            "district_name": ["Ludhiana", "Ludhiana", "Ludhiana"],
            "year": [2021, 2022, 2023],
            "rainfall_mm": [700.0, 1000.0, 1300.0],
            "temperature_c": [24.0, 24.5, 25.0],
        }
    )
    anom = compute_rainfall_anomalies(weather)
    assert list(anom["monsoon_status"]) == [
        "Deficit (<-15%)",
        "Normal (-15% to +15%)",
        "Excess (>+15%)",
    ]
    assert plot_rainfall_anomalies(anom) is not None


def test_soil_nutrient_adequacy_preserves_nulls() -> None:
    soil = pd.DataFrame(
        {
            "state_name": ["Punjab", "Punjab", "Punjab"],
            "district_name": ["Ludhiana", "Patiala", "Amritsar"],
            "sample_date": ["2024-04-01", "2024-04-02", "2024-04-03"],
            "soil_ph": [7.2, 7.4, 7.6],
            "nitrogen_value": [200.0, 350.0, None],
            "phosphorus_value": [8.0, 18.0, 30.0],
            "potassium_value": [100.0, 200.0, 320.0],
        }
    )
    adeq = classify_nutrient_adequacy(soil)
    n_rows = adeq[adeq["nutrient"] == "Nitrogen (N)"]
    assert int(n_rows["sample_count"].sum()) == 2
    assert plot_nutrient_adequacy_stacked(adeq) is not None


def test_seasonal_price_index_and_mandi_quadrant() -> None:
    mkt = pd.DataFrame(
        {
            "crop_name": ["Wheat"] * 4,
            "state_name": ["Punjab", "Punjab", "Haryana", "Haryana"],
            "district_name": ["Ludhiana", "Ludhiana", "Karnal", "Karnal"],
            "market_name": ["Khanna Mandi", "Khanna Mandi", "Karnal Grain Market", "Karnal Grain Market"],
            "price_date": ["2024-01-15", "2024-06-15", "2024-01-15", "2024-06-15"],
            "min_price": [1900.0, 2100.0, 1850.0, 2050.0],
            "max_price": [2100.0, 2300.0, 2050.0, 2250.0],
            "modal_price": [2000.0, 2200.0, 1950.0, 2150.0],
            "price_unit": ["INR/Quintal"] * 4,
            "arrivals": [500.0, 700.0, 400.0, 600.0],
        }
    )
    sidx = seasonal_price_index(mkt)
    assert len(sidx) == 2
    assert abs(float(sidx["seasonal_index"].mean()) - 100.0) < 0.5
    mandi_comp = compare_mandis(mkt)
    assert plot_seasonal_price_index(sidx, "Wheat") is not None
    assert plot_mandi_volatility_quadrant(mandi_comp, "Wheat") is not None
    assert plot_feature_importance(pd.DataFrame(), "Random Forest Regressor") is not None
