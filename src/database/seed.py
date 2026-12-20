"""Auto-seeding utilities for fresh clones, CI runs, and Streamlit Cloud boots."""

from __future__ import annotations

from pathlib import Path

import pandas as pd

from config import PROCESSED_DATA_DIR, SETTINGS
from src.database.connection import init_db
from src.database.repository import (
    fetch_table_counts,
    insert_market_dataframe,
    insert_production_dataframe,
    insert_soil_dataframe,
    insert_weather_dataframe,
    log_upload,
    upsert_data_source,
)

BENCHMARK_SOURCES: tuple[tuple[str, str, str, str], ...] = (
    (
        "DES / data.gov.in Reference Benchmark (Demo)",
        "https://data.gov.in/",
        "2026-12-01",
        "Curated benchmark dataset structured on Directorate of Economics & Statistics (DES) district crop production schema for academic analytics.",
    ),
    (
        "IMD Reference Weather Benchmark (Demo)",
        "https://www.imdpune.gov.in/",
        "2026-12-01",
        "Curated monthly rainfall & temperature benchmark modeled on India Meteorological Department regional climate profiles.",
    ),
    (
        "ICAR Soil Health Reference Benchmark (Demo)",
        "https://soilhealth.dac.gov.in/",
        "2026-12-01",
        "Curated soil pH & N-P-K district benchmark modeled on ICAR Soil Health Card indicators (30 of 36 districts covered).",
    ),
    (
        "AGMARKNET / CEDA Price Benchmark (Demo)",
        "https://agmarknet.gov.in/",
        "2026-12-01",
        "Curated APMC mandi price & arrivals benchmark modeled on AGMARKNET / CEDA schemas (INR/Quintal).",
    ),
)


def ensure_seeded_database(db_path: Path | None = None) -> bool:
    """Initialize schema/users and auto-seed benchmark datasets if analytical tables are empty.

    Returns True if data was seeded during this call, False if data already existed.
    """
    init_db(db_path=db_path, seed_users=True)
    if SETTINGS.db_backend != "sqlite" and db_path is None:
        return False

    counts = fetch_table_counts(db_path=db_path)
    if any(counts[t] > 0 for t in ("production", "weather", "soil", "market_prices")):
        return False

    prod_csv = PROCESSED_DATA_DIR / "crop_production_clean.csv"
    weather_csv = PROCESSED_DATA_DIR / "weather_rainfall_clean.csv"
    soil_csv = PROCESSED_DATA_DIR / "soil_indicators_clean.csv"
    market_csv = PROCESSED_DATA_DIR / "market_prices_clean.csv"

    if not all(p.exists() for p in (prod_csv, weather_csv, soil_csv, market_csv)):
        from data.generate_sample_data import build_and_seed_all

        build_and_seed_all(db_path=db_path)
        return True

    for s_name, s_url, s_date, s_notes in BENCHMARK_SOURCES:
        upsert_data_source("Administrator", s_name, s_url, s_date, s_notes, db_path=db_path)

    n_prod = insert_production_dataframe(
        pd.read_csv(prod_csv),
        actor_role="Administrator",
        source_name="DES / data.gov.in Reference Benchmark (Demo)",
        db_path=db_path,
    )
    n_weather = insert_weather_dataframe(
        pd.read_csv(weather_csv),
        actor_role="Administrator",
        source_name="IMD Reference Weather Benchmark (Demo)",
        db_path=db_path,
    )
    n_soil = insert_soil_dataframe(
        pd.read_csv(soil_csv),
        actor_role="Administrator",
        source_name="ICAR Soil Health Reference Benchmark (Demo)",
        db_path=db_path,
    )
    n_market = insert_market_dataframe(
        pd.read_csv(market_csv),
        actor_role="Administrator",
        source_name="AGMARKNET / CEDA Price Benchmark (Demo)",
        db_path=db_path,
    )

    log_upload(1, "crop_production_clean.csv", n_prod, "SUCCESS", f"Auto-seeded {n_prod} production rows.", db_path=db_path)
    log_upload(1, "weather_rainfall_clean.csv", n_weather, "SUCCESS", f"Auto-seeded {n_weather} weather rows.", db_path=db_path)
    log_upload(1, "soil_indicators_clean.csv", n_soil, "SUCCESS", f"Auto-seeded {n_soil} soil rows.", db_path=db_path)
    log_upload(1, "market_prices_clean.csv", n_market, "SUCCESS", f"Auto-seeded {n_market} market price rows.", db_path=db_path)
    return True
