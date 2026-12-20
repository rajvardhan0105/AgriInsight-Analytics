"""Deterministic agricultural dataset generator and database seeder for AgriInsight Analytics.

Generates realistic, domain-calibrated raw datasets (2015-2024) covering 12 major Indian states
and 36 agricultural districts (with Punjab as the highlighted 6-district case-study region), runs
them through the reusable cleaning pipeline, writes cleaned CSVs to data/processed/, creates
upload demo files in data/sample/, and populates SQLite database data/agriinsight.db.
"""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from config import PROCESSED_DATA_DIR, RAW_DATA_DIR, SAMPLE_DATA_DIR, SETTINGS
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
from src.preprocessing.cleaning import clean_dataset

# 36 major agricultural districts across 12 Indian states
STATE_DISTRICTS: dict[str, list[str]] = {
    "Punjab": ["Ludhiana", "Amritsar", "Patiala", "Jalandhar", "Bathinda", "Sangrur"],
    "Haryana": ["Karnal", "Hisar", "Sirsa"],
    "Uttar Pradesh": ["Meerut", "Agra", "Varanasi", "Lucknow"],
    "Madhya Pradesh": ["Indore", "Ujjain", "Bhopal"],
    "Maharashtra": ["Nashik", "Pune", "Nagpur"],
    "Rajasthan": ["Jaipur", "Sri Ganganagar", "Kota"],
    "Gujarat": ["Rajkot", "Anand", "Surat"],
    "West Bengal": ["Bardhaman", "Hooghly", "Murshidabad"],
    "Andhra Pradesh": ["Guntur", "Krishna", "East Godavari"],
    "Karnataka": ["Belagavi", "Mysuru"],
    "Tamil Nadu": ["Thanjavur", "Coimbatore"],
    "Bihar": ["Patna", "Muzaffarpur"],
}

# Realistic state climate baselines: (annual_rain_mm, mean_temp_c)
STATE_CLIMATE: dict[str, tuple[float, float]] = {
    "Punjab": (640.0, 24.2),
    "Haryana": (560.0, 25.0),
    "Uttar Pradesh": (890.0, 25.4),
    "Madhya Pradesh": (1020.0, 25.8),
    "Maharashtra": (980.0, 26.6),
    "Rajasthan": (450.0, 26.9),
    "Gujarat": (780.0, 27.3),
    "West Bengal": (1520.0, 26.5),
    "Andhra Pradesh": (960.0, 28.1),
    "Karnataka": (910.0, 25.6),
    "Tamil Nadu": (950.0, 28.4),
    "Bihar": (1180.0, 25.9),
}

# State -> list of (crop_name, category, season, base_area_ha, base_yield_t_ha)
STATE_CROPS: dict[str, list[tuple[str, str, str, float, float]]] = {
    "Punjab": [
        ("Wheat", "Cereal", "Rabi", 245000, 4.85),
        ("Rice", "Cereal", "Kharif", 220000, 4.25),
        ("Maize", "Cereal", "Kharif", 18000, 3.65),
        ("Cotton", "Commercial / Fiber", "Kharif", 42000, 0.68),
        ("Potato", "Horticulture", "Rabi", 19000, 25.5),
        ("Sugarcane", "Commercial / Sugar", "Annual", 14500, 81.0),
    ],
    "Haryana": [
        ("Wheat", "Cereal", "Rabi", 210000, 4.65),
        ("Rice", "Cereal", "Kharif", 145000, 3.45),
        ("Mustard", "Oilseed", "Rabi", 58000, 1.95),
        ("Cotton", "Commercial / Fiber", "Kharif", 72000, 0.62),
        ("Bajra", "Cereal", "Kharif", 48000, 2.25),
    ],
    "Uttar Pradesh": [
        ("Wheat", "Cereal", "Rabi", 265000, 3.65),
        ("Rice", "Cereal", "Kharif", 170000, 2.85),
        ("Sugarcane", "Commercial / Sugar", "Annual", 95000, 82.5),
        ("Potato", "Horticulture", "Rabi", 38000, 23.8),
        ("Mustard", "Oilseed", "Rabi", 32000, 1.55),
    ],
    "Madhya Pradesh": [
        ("Soybean", "Oilseed", "Kharif", 185000, 1.32),
        ("Wheat", "Cereal", "Rabi", 175000, 3.48),
        ("Chickpea (Gram)", "Pulse", "Rabi", 84000, 1.38),
        ("Maize", "Cereal", "Kharif", 42000, 2.65),
    ],
    "Maharashtra": [
        ("Cotton", "Commercial / Fiber", "Kharif", 160000, 0.48),
        ("Soybean", "Oilseed", "Kharif", 145000, 1.28),
        ("Sugarcane", "Commercial / Sugar", "Annual", 68000, 86.0),
        ("Onion", "Horticulture", "Rabi", 44000, 18.5),
        ("Arhar/Tur", "Pulse", "Kharif", 52000, 1.05),
    ],
    "Rajasthan": [
        ("Bajra", "Cereal", "Kharif", 195000, 1.45),
        ("Mustard", "Oilseed", "Rabi", 130000, 1.78),
        ("Wheat", "Cereal", "Rabi", 115000, 3.55),
        ("Chickpea (Gram)", "Pulse", "Rabi", 75000, 1.12),
    ],
    "Gujarat": [
        ("Cotton", "Commercial / Fiber", "Kharif", 155000, 0.64),
        ("Groundnut", "Oilseed", "Kharif", 125000, 2.15),
        ("Wheat", "Cereal", "Rabi", 68000, 3.35),
        ("Onion", "Horticulture", "Rabi", 22000, 21.0),
    ],
    "West Bengal": [
        ("Rice", "Cereal", "Kharif", 240000, 3.10),
        ("Rice", "Cereal", "Rabi", 110000, 3.55),
        ("Potato", "Horticulture", "Rabi", 56000, 27.2),
        ("Mustard", "Oilseed", "Rabi", 28000, 1.30),
    ],
    "Andhra Pradesh": [
        ("Rice", "Cereal", "Kharif", 155000, 3.55),
        ("Rice", "Cereal", "Rabi", 82000, 3.90),
        ("Groundnut", "Oilseed", "Kharif", 64000, 1.65),
        ("Cotton", "Commercial / Fiber", "Kharif", 48000, 0.58),
    ],
    "Karnataka": [
        ("Maize", "Cereal", "Kharif", 112000, 3.25),
        ("Sugarcane", "Commercial / Sugar", "Annual", 54000, 88.0),
        ("Arhar/Tur", "Pulse", "Kharif", 58000, 1.02),
        ("Onion", "Horticulture", "Kharif", 29000, 15.2),
    ],
    "Tamil Nadu": [
        ("Rice", "Cereal", "Kharif", 128000, 3.65),
        ("Sugarcane", "Commercial / Sugar", "Annual", 34000, 92.0),
        ("Groundnut", "Oilseed", "Rabi", 41000, 2.35),
        ("Maize", "Cereal", "Rabi", 38000, 4.10),
    ],
    "Bihar": [
        ("Rice", "Cereal", "Kharif", 165000, 2.55),
        ("Wheat", "Cereal", "Rabi", 132000, 2.95),
        ("Maize", "Cereal", "Rabi", 58000, 4.25),
        ("Potato", "Horticulture", "Rabi", 26000, 21.5),
    ],
}

# Market reference prices (INR/Quintal) & seasonal volatility
CROP_BASE_PRICE: dict[str, float] = {
    "Wheat": 2050.0,
    "Rice": 2180.0,
    "Maize": 1890.0,
    "Bajra": 2120.0,
    "Chickpea (Gram)": 4950.0,
    "Arhar/Tur": 6400.0,
    "Mustard": 4850.0,
    "Soybean": 4250.0,
    "Groundnut": 5450.0,
    "Cotton": 6150.0,
    "Sugarcane": 335.0,
    "Potato": 1350.0,
    "Onion": 1950.0,
}

DISTRICT_MANDIS: dict[str, str] = {
    "Ludhiana": "Khanna Mandi",
    "Amritsar": "Bhagtanwala Mandi",
    "Patiala": "Rajpura Mandi",
    "Jalandhar": "Jalandhar APMC",
    "Bathinda": "Bathinda Mandi",
    "Sangrur": "Sunam Mandi",
    "Karnal": "Karnal Grain Market",
    "Hisar": "Hisar APMC",
    "Sirsa": "Sirsa Cotton & Grain Mandi",
    "Meerut": "Meerut APMC",
    "Agra": "Agra Mandi",
    "Varanasi": "Varanasi Paharia Mandi",
    "Lucknow": "Lucknow Dubagga Mandi",
    "Indore": "Indore Laxmibai Mandi",
    "Ujjain": "Ujjain Krishi Upaj Mandi",
    "Bhopal": "Bhopal Karond Mandi",
    "Nashik": "Lasalgaon APMC",
    "Pune": "Pune Gultekdi Market",
    "Nagpur": "Nagpur Kalamna Mandi",
    "Jaipur": "Jaipur Muhana Mandi",
    "Sri Ganganagar": "Sri Ganganagar Grain Mandi",
    "Kota": "Kota Bhamashah Mandi",
    "Rajkot": "Rajkot Bedi APMC",
    "Anand": "Anand APMC",
    "Surat": "Surat APMC",
    "Bardhaman": "Bardhaman Kalna Mandi",
    "Hooghly": "Tarakeswar Mandi",
    "Murshidabad": "Berhampore Mandi",
    "Guntur": "Guntur Mirchi & Agri Yard",
    "Krishna": "Vijayawada APMC",
    "East Godavari": "Rajahmundry Market",
    "Belagavi": "Belagavi APMC",
    "Mysuru": "Mysuru Bandipalya APMC",
    "Thanjavur": "Thanjavur Regulated Market",
    "Coimbatore": "Coimbatore Uzhavar Market",
    "Patna": "Patna Musallahpur Mandi",
    "Muzaffarpur": "Muzaffarpur Bazaar Samiti",
}

MONTH_RAIN_WEIGHTS = [0.02, 0.02, 0.02, 0.02, 0.04, 0.14, 0.27, 0.25, 0.14, 0.04, 0.02, 0.02]
MONTH_TEMP_OFFSET = [-8.5, -5.5, -0.5, 4.5, 7.5, 6.0, 2.5, 2.0, 1.5, -1.0, -5.0, -8.0]


def generate_raw_weather(rng: np.random.Generator) -> pd.DataFrame:
    """Generate monthly weather records (2015-2024) for all 36 districts with realistic anomalies."""
    rows: list[dict] = []
    for state, districts in STATE_DISTRICTS.items():
        base_rain, base_temp = STATE_CLIMATE[state]
        for idx, district in enumerate(districts):
            dist_rain_factor = 0.9 + 0.06 * (idx % 4)
            dist_temp_offset = (idx % 3 - 1) * 0.6
            for year in range(2015, 2025):
                # Mild inter-annual climate oscillation (e.g., El Nino dip in 2015, 2018, 2023)
                year_rain_mult = 1.0 + 0.12 * np.sin((year - 2015) * 1.3)
                if year in (2015, 2023):
                    year_rain_mult *= 0.86
                elif year in (2020, 2022):
                    year_rain_mult *= 1.08
                temp_trend = (year - 2015) * 0.06
                for month in range(1, 13):
                    rain = max(
                        0.0,
                        base_rain * dist_rain_factor * year_rain_mult * MONTH_RAIN_WEIGHTS[month - 1]
                        * rng.uniform(0.75, 1.25),
                    )
                    temp = (
                        base_temp
                        + dist_temp_offset
                        + temp_trend
                        + MONTH_TEMP_OFFSET[month - 1]
                        + rng.normal(0, 0.9)
                    )
                    obs_date = f"{year}-{month:02d}-15"
                    # Introduce mixed DD/MM/YYYY format on ~4% rows for cleaning demo
                    if rng.random() < 0.04:
                        obs_date = f"15/{month:02d}/{year}"
                    # Preserve realistic missing temperature on ~1.5% rows (never replaced by 0)
                    temp_val = None if rng.random() < 0.015 else round(float(temp), 2)
                    rows.append(
                        {
                            "state_name": f" {state.lower()} " if rng.random() < 0.02 else state,
                            "district_name": district,
                            "observation_date": obs_date,
                            "year": year,
                            "rainfall_mm": round(float(rain), 2),
                            "temperature_c": temp_val,
                            "source_name": "IMD Reference Weather Benchmark (Demo)",
                        }
                    )
    df = pd.DataFrame(rows)
    # Inject 12 duplicate rows to demonstrate deduplication
    dup_sample = df.sample(n=12, random_state=42)
    return pd.concat([df, dup_sample], ignore_index=True)


def generate_raw_production(rng: np.random.Generator, weather_df: pd.DataFrame) -> pd.DataFrame:
    """Generate crop production records (2015-2024) coupled realistically to weather & technology drift."""
    clean_weather = weather_df.copy()
    clean_weather["state_clean"] = clean_weather["state_name"].astype(str).str.strip().str.title()
    annual_rain = (
        clean_weather.groupby(["state_clean", "district_name", "year"], as_index=False)["rainfall_mm"]
        .sum()
        .rename(columns={"rainfall_mm": "annual_rain"})
    )
    rain_lookup = {
        (r["state_clean"], r["district_name"], int(r["year"])): float(r["annual_rain"])
        for r in annual_rain.to_dict(orient="records")
    }

    rows: list[dict] = []
    for state, districts in STATE_DISTRICTS.items():
        base_rain, _ = STATE_CLIMATE[state]
        crop_specs = STATE_CROPS[state]
        for d_idx, district in enumerate(districts):
            dist_scale = 0.82 + 0.11 * d_idx
            for year in range(2015, 2025):
                rain_val = rain_lookup.get((state, district, year), base_rain)
                rain_ratio = rain_val / base_rain
                for crop_name, category, season, base_area, base_yield in crop_specs:
                    # Gradual yield improvement over years + weather sensitivity (stronger for Kharif rainfed)
                    tech_gain = 1.0 + 0.011 * (year - 2015)
                    rain_sensitivity = 0.22 if season == "Kharif" else 0.08
                    if state == "Punjab" and crop_name in ("Wheat", "Rice"):
                        # High irrigation buffers Punjab yield slightly against rainfall dips
                        rain_sensitivity = 0.06
                    weather_effect = 1.0 + rain_sensitivity * (rain_ratio - 1.0)
                    area = base_area * dist_scale * (1.0 + 0.005 * (year - 2015)) * rng.uniform(0.93, 1.07)
                    yld = base_yield * tech_gain * weather_effect * rng.uniform(0.94, 1.06)
                    prod = area * yld

                    raw_crop = "Paddy" if (crop_name == "Rice" and rng.random() < 0.05) else crop_name
                    raw_season = "Whole Year" if (season == "Annual" and rng.random() < 0.1) else season
                    # Leave 5% yield values blank to showcase safe yield derivation
                    yield_entry = None if rng.random() < 0.05 else round(float(yld), 4)

                    rows.append(
                        {
                            "state_name": state,
                            "district_name": district,
                            "crop_name": raw_crop,
                            "crop_category": category,
                            "year": year,
                            "season": raw_season,
                            "area_hectares": round(float(area), 2),
                            "production_tonnes": round(float(prod), 2),
                            "yield_value": yield_entry,
                            "source_name": "DES / data.gov.in Reference Benchmark (Demo)",
                        }
                    )

    df = pd.DataFrame(rows)
    dup_sample = df.sample(n=15, random_state=7)
    return pd.concat([df, dup_sample], ignore_index=True)


def generate_raw_soil(rng: np.random.Generator) -> pd.DataFrame:
    """Generate district soil health records (30 of 36 districts covered to reflect real-world gaps)."""
    rows: list[dict] = []
    sample_years = [2016, 2018, 2020, 2022, 2024]
    for state, districts in STATE_DISTRICTS.items():
        # Deliberately omit last district in 6 states so coverage indicator is realistic (~83%)
        covered_districts = districts[:-1] if state in (
            "Uttar Pradesh", "Madhya Pradesh", "Maharashtra", "Rajasthan", "Gujarat", "Bihar"
        ) else districts
        for district in covered_districts:
            if state in ("Punjab", "Haryana"):
                ph_base, n_base, p_base, k_base = 7.75, 215.0, 22.0, 240.0
            elif state in ("West Bengal", "Bihar", "Tamil Nadu"):
                ph_base, n_base, p_base, k_base = 6.35, 255.0, 19.5, 195.0
            elif state in ("Maharashtra", "Madhya Pradesh", "Gujarat"):
                ph_base, n_base, p_base, k_base = 7.45, 195.0, 17.5, 285.0
            else:
                ph_base, n_base, p_base, k_base = 7.10, 225.0, 20.0, 230.0

            for yr in sample_years:
                n_val = None if rng.random() < 0.03 else round(float(max(80.0, n_base + rng.normal(0, 25))), 2)
                rows.append(
                    {
                        "state_name": state,
                        "district_name": district,
                        "sample_date": f"{yr}-04-10",
                        "soil_ph": round(float(np.clip(ph_base + rng.normal(0, 0.35), 4.8, 9.1)), 2),
                        "nitrogen_value": n_val,
                        "phosphorus_value": round(float(max(5.0, p_base + rng.normal(0, 4.5))), 2),
                        "potassium_value": round(float(max(70.0, k_base + rng.normal(0, 32))), 2),
                        "nutrient_unit": "kg/ha",
                        "source_name": "ICAR Soil Health Reference Benchmark (Demo)",
                    }
                )
    return pd.DataFrame(rows)


def generate_raw_market_prices(rng: np.random.Generator) -> pd.DataFrame:
    """Generate monthly mandi price & arrivals records (2018-2024) across major agricultural markets."""
    rows: list[dict] = []
    for state, districts in STATE_DISTRICTS.items():
        crop_specs = STATE_CROPS[state][:3]  # Top 3 commodities per state
        for district in districts[:2]:  # Two primary mandi hubs per state (24 mandis; Punjab gets 4)
            mandi = DISTRICT_MANDIS[district]
            for crop_name, category, season, _, _ in crop_specs:
                base_p = CROP_BASE_PRICE[crop_name]
                for year in range(2018, 2025):
                    inflation = 1.0 + 0.042 * (year - 2018)
                    for month in range(1, 13):
                        # Harvest months typically exhibit higher arrivals and moderated prices
                        harvest_months = (4, 5) if season == "Rabi" else (10, 11)
                        is_harvest = month in harvest_months
                        seasonal_factor = 0.91 if is_harvest else 1.04 + 0.03 * np.sin(month / 2.0)
                        modal = base_p * inflation * seasonal_factor * rng.uniform(0.94, 1.07)
                        spread_pct = rng.uniform(0.06, 0.14)
                        p_min = modal * (1.0 - spread_pct)
                        p_max = modal * (1.0 + spread_pct)
                        arrivals = (
                            rng.uniform(950, 3200) if is_harvest else rng.uniform(220, 880)
                        )
                        rows.append(
                            {
                                "crop_name": crop_name,
                                "crop_category": category,
                                "state_name": state,
                                "district_name": district,
                                "market_name": mandi,
                                "price_date": f"{year}-{month:02d}-20",
                                "min_price": round(float(p_min), 2),
                                "max_price": round(float(p_max), 2),
                                "modal_price": round(float(modal), 2),
                                "price_unit": "INR/Quintal",
                                "arrivals": round(float(arrivals), 2),
                                "source_name": "AGMARKNET / CEDA Price Benchmark (Demo)",
                            }
                        )
        # Ensure all 6 Punjab districts have mandi series for Punjab case-study comparisons
        if state == "Punjab":
            for district in districts[2:]:
                mandi = DISTRICT_MANDIS[district]
                for crop_name in ("Wheat", "Rice", "Cotton"):
                    base_p = CROP_BASE_PRICE[crop_name]
                    for year in range(2018, 2025):
                        inflation = 1.0 + 0.042 * (year - 2018)
                        for month in range(1, 13):
                            is_harvest = (crop_name == "Wheat" and month in (4, 5)) or (
                                crop_name in ("Rice", "Cotton") and month in (10, 11)
                            )
                            seasonal_factor = 0.92 if is_harvest else 1.03
                            modal = base_p * inflation * seasonal_factor * rng.uniform(0.95, 1.06)
                            rows.append(
                                {
                                    "crop_name": crop_name,
                                    "crop_category": "Cereal" if crop_name != "Cotton" else "Commercial / Fiber",
                                    "state_name": "Punjab",
                                    "district_name": district,
                                    "market_name": mandi,
                                    "price_date": f"{year}-{month:02d}-20",
                                    "min_price": round(float(modal * 0.92), 2),
                                    "max_price": round(float(modal * 1.08), 2),
                                    "modal_price": round(float(modal), 2),
                                    "price_unit": "INR/Quintal",
                                    "arrivals": round(float(rng.uniform(1100, 3600) if is_harvest else rng.uniform(250, 950)), 2),
                                    "source_name": "AGMARKNET / CEDA Price Benchmark (Demo)",
                                }
                            )
    df = pd.DataFrame(rows)
    dup_sample = df.sample(n=10, random_state=99)
    return pd.concat([df, dup_sample], ignore_index=True)


def create_sample_upload_files(
    clean_prod: pd.DataFrame, clean_market: pd.DataFrame
) -> None:
    """Write small reproducible demo upload files for Data Cleaning Studio evaluation."""
    sample_prod = clean_prod[clean_prod["state_name"] == "Punjab"].head(35).copy()
    sample_prod.loc[sample_prod.index[:3], "crop_name"] = "Paddy"
    sample_prod.loc[sample_prod.index[4:6], "yield_value"] = np.nan
    # Add 2 duplicate rows to showcase cleaning feedback
    sample_prod = pd.concat([sample_prod, sample_prod.iloc[:2]], ignore_index=True)
    sample_prod.to_csv(SAMPLE_DATA_DIR / "sample_punjab_production.csv", index=False)

    sample_mkt = clean_market[clean_market["state_name"] == "Punjab"].head(30).copy()
    sample_mkt.to_excel(SAMPLE_DATA_DIR / "sample_punjab_market_prices.xlsx", index=False)

    # Intentionally invalid sample (missing required columns) for negative validation testing
    pd.DataFrame(
        {"region": ["Punjab", "Haryana"], "notes": ["Missing crop and metrics", "Test file"]}
    ).to_csv(SAMPLE_DATA_DIR / "sample_invalid_missing_columns.csv", index=False)


def build_and_seed_all(db_path: Path | None = None) -> dict[str, int]:
    """Run full raw -> clean -> SQLite pipeline and return final table counts."""
    rng = np.random.default_rng(42)

    raw_weather = generate_raw_weather(rng)
    raw_prod = generate_raw_production(rng, raw_weather)
    raw_soil = generate_raw_soil(rng)
    raw_market = generate_raw_market_prices(rng)

    raw_weather.to_csv(RAW_DATA_DIR / "weather_rainfall_raw.csv", index=False)
    raw_prod.to_csv(RAW_DATA_DIR / "crop_production_raw.csv", index=False)
    raw_soil.to_csv(RAW_DATA_DIR / "soil_indicators_raw.csv", index=False)
    raw_market.to_csv(RAW_DATA_DIR / "market_prices_raw.csv", index=False)

    clean_prod, prod_sum = clean_dataset(raw_prod, "production")
    clean_weather, weather_sum = clean_dataset(raw_weather, "weather")
    clean_soil, soil_sum = clean_dataset(raw_soil, "soil")
    clean_market, market_sum = clean_dataset(raw_market, "market_prices")

    clean_prod.to_csv(PROCESSED_DATA_DIR / "crop_production_clean.csv", index=False)
    clean_weather.to_csv(PROCESSED_DATA_DIR / "weather_rainfall_clean.csv", index=False)
    clean_soil.to_csv(PROCESSED_DATA_DIR / "soil_indicators_clean.csv", index=False)
    clean_market.to_csv(PROCESSED_DATA_DIR / "market_prices_clean.csv", index=False)

    create_sample_upload_files(clean_prod, clean_market)

    target_db = db_path or SETTINGS.sqlite_path
    if target_db.exists():
        target_db.unlink()
    init_db(db_path=target_db, seed_users=True)

    sources_meta = [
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
    ]
    for s_name, s_url, s_date, s_notes in sources_meta:
        upsert_data_source("Administrator", s_name, s_url, s_date, s_notes, db_path=target_db)

    n_prod = insert_production_dataframe(
        clean_prod, actor_role="Administrator",
        source_name="DES / data.gov.in Reference Benchmark (Demo)",
        db_path=target_db,
    )
    n_weather = insert_weather_dataframe(
        clean_weather, actor_role="Administrator",
        source_name="IMD Reference Weather Benchmark (Demo)",
        db_path=target_db,
    )
    n_soil = insert_soil_dataframe(
        clean_soil, actor_role="Administrator",
        source_name="ICAR Soil Health Reference Benchmark (Demo)",
        db_path=target_db,
    )
    n_market = insert_market_dataframe(
        clean_market, actor_role="Administrator",
        source_name="AGMARKNET / CEDA Price Benchmark (Demo)",
        db_path=target_db,
    )

    log_upload(1, "crop_production_raw.csv", n_prod, "SUCCESS",
               f"Cleaned & loaded {n_prod} rows (dedup={prod_sum.duplicates_removed}, yield_derived={prod_sum.yield_values_derived}).",
               db_path=target_db)
    log_upload(1, "weather_rainfall_raw.csv", n_weather, "SUCCESS",
               f"Cleaned & loaded {n_weather} rows (dedup={weather_sum.duplicates_removed}).",
               db_path=target_db)
    log_upload(1, "soil_indicators_raw.csv", n_soil, "SUCCESS",
               f"Cleaned & loaded {n_soil} rows (missing N preserved={soil_sum.missing_values_preserved.get('nitrogen_value', 0)}).",
               db_path=target_db)
    log_upload(1, "market_prices_raw.csv", n_market, "SUCCESS",
               f"Cleaned & loaded {n_market} rows (dedup={market_sum.duplicates_removed}).",
               db_path=target_db)

    return fetch_table_counts(db_path=target_db)


if __name__ == "__main__":
    counts = build_and_seed_all()
    print("Seeded AgriInsight Analytics database successfully:")
    for tbl, cnt in counts.items():
        print(f"  {tbl}: {cnt}")
