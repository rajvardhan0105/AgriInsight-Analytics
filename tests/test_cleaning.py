"""Tests for cleaning pipeline: deduplication, unit/date normalization, and NULL preservation."""

from __future__ import annotations

import pandas as pd

from src.preprocessing.cleaning import clean_dataset


def test_cleaning_preserves_missing_values_never_replaces_with_zero() -> None:
    df = pd.DataFrame(
        {
            "state_name": [" punjab ", "punjab", "Haryana"],
            "district_name": ["Ludhiana", "Ludhiana", "Karnal"],
            "observation_date": ["15/06/2023", "15/06/2023", "2023-07-15"],
            "rainfall_mm": [12.0, 12.0, 18.5],
            "rainfall_unit": ["cm", "cm", "mm"],
            "temperature_c": [None, None, 31.2],
        }
    )
    cleaned, summary = clean_dataset(df, "weather")

    assert summary.duplicates_removed == 1
    assert len(cleaned) == 2
    assert cleaned.loc[0, "state_name"] == "Punjab"
    assert cleaned.loc[0, "observation_date"] == "2023-06-15"
    # 12 cm -> 120 mm
    assert cleaned.loc[0, "rainfall_mm"] == 120.0
    # Missing temperature must remain NaN/NULL, NOT 0
    assert pd.isna(cleaned.loc[0, "temperature_c"])
    assert summary.missing_values_preserved.get("temperature_c") == 1


def test_production_unit_conversion_aliases_and_safe_yield_derivation() -> None:
    df = pd.DataFrame(
        {
            "state_name": ["orissa", "Punjab", "Punjab"],
            "district_name": ["Cuttack", "Ludhiana", "Amritsar"],
            "crop_name": ["Paddy", "Wheat", "Wheat"],
            "year": [2022, 2022, 2022],
            "season": ["kharif", "rabi", "rabi"],
            "area_hectares": [100.0, 100.0, 0.0],
            "area_unit": ["acres", "hectares", "hectares"],
            "production_tonnes": [1000.0, 480.0, 0.0],
            "production_unit": ["quintals", "tonnes", "tonnes"],
            "yield_value": [None, None, None],
        }
    )
    cleaned, summary = clean_dataset(df, "production")

    assert cleaned.loc[0, "state_name"] == "Odisha"
    assert cleaned.loc[0, "crop_name"] == "Rice"
    assert round(float(cleaned.loc[0, "area_hectares"]), 4) == 40.4686
    assert round(float(cleaned.loc[0, "production_tonnes"]), 2) == 100.0
    assert round(float(cleaned.loc[1, "yield_value"]), 4) == 4.8
    # When area is 0, yield must remain NaN (never divide by zero)
    assert pd.isna(cleaned.loc[2, "yield_value"])
    assert summary.yield_values_derived == 2


def test_market_price_kg_to_quintal_and_invalid_range_drop() -> None:
    df = pd.DataFrame(
        {
            "crop_name": ["Wheat", "Wheat"],
            "state_name": ["Punjab", "Punjab"],
            "district_name": ["Ludhiana", "Patiala"],
            "market_name": ["Khanna Mandi", "Rajpura Mandi"],
            "price_date": ["2024-04-20", "2024-04-21"],
            "min_price": [22.0, 2600.0],
            "max_price": [25.0, 2100.0],  # Row 1 invalid: min > max
            "modal_price": [23.5, 2200.0],
            "price_unit": ["INR/kg", "INR/Quintal"],
        }
    )
    cleaned, summary = clean_dataset(df, "market_prices")
    assert len(cleaned) == 1
    assert summary.invalid_rows_removed == 1
    assert cleaned.loc[0, "modal_price"] == 2350.0
    assert cleaned.loc[0, "price_unit"] == "INR/Quintal"
