# Dataset Inventory & Data Dictionary

All built-in datasets in `AgriInsight-Analytics` cover **2015–2024** across **12 Indian agricultural states** and **37 districts** (featuring **Punjab** with 6 districts: Ludhiana, Amritsar, Patiala, Jalandhar, Bathinda, Sangrur as the primary case-study region).

> **Provenance Transparency:** Built-in datasets (`data/raw/` and `data/processed/`) are deterministic curated academic benchmarks (`seed=42`) structured to match the official schemas and measurement units of public Indian agricultural portals (`data.gov.in`, `IMD`, `ICAR Soil Health Card`, `AGMARKNET / CEDA`). Live portal exports in `.csv` or `.xlsx` format can be uploaded directly via `pages/3_Data_Cleaning.py`.

---

## 1. Dataset Sources Inventory

| Dataset | Raw File | Processed File | Benchmark Model / Reference Portal | Retrieval Date | Units | Records (Cleaned) |
|---|---|---|---|---|---|---|
| Crop Production | `data/raw/crop_production_raw.csv` | `data/processed/crop_production_clean.csv` | DES / `https://data.gov.in/` | 2026-12-01 | Area: `hectares`, Production: `tonnes`, Yield: `tonnes/ha` | 1,700 |
| Weather & Rainfall | `data/raw/weather_rainfall_raw.csv` | `data/processed/weather_rainfall_clean.csv` | IMD / `https://www.imdpune.gov.in/` | 2026-12-01 | Rainfall: `mm`, Temperature: `°C` | 4,440 |
| Soil Indicators | `data/raw/soil_indicators_raw.csv` | `data/processed/soil_indicators_clean.csv` | ICAR Soil Health / `https://soilhealth.dac.gov.in/` | 2026-12-01 | pH: `0–14`, N/P/K: `kg/ha` | 155 |
| Market Prices | `data/raw/market_prices_raw.csv` | `data/processed/market_prices_clean.csv` | AGMARKNET / `https://agmarknet.gov.in/` | 2026-12-01 | Prices: `INR/Quintal`, Arrivals: `tonnes` | 6,720 |

### Reproducible Upload Demo Files (`data/sample/`)
- `sample_punjab_production.csv` — 37-row Punjab crop sample containing legacy aliases (`Paddy`), blank `yield_value`, and 2 duplicate rows to showcase automated cleaning.
- `sample_punjab_market_prices.xlsx` — 30-row Excel mandi dataset for `.xlsx` ingestion testing.
- `sample_invalid_missing_columns.csv` — Intentionally invalid CSV used to verify validation error handling.

---

## 2. Relational Table Data Dictionary (`src/database/schema.sql`)

- **`crops`**: `crop_id` (PK), `crop_name` (UNIQUE), `crop_category`
- **`regions`**: `region_id` (PK), `state_name`, `district_name`, `region_code` (UNIQUE `(state_name, district_name)`)
- **`data_sources`**: `source_id` (PK), `source_name` (UNIQUE), `source_url`, `retrieval_date`, `licence_notes`
- **`production`**: `production_id` (PK), `crop_id` (FK), `region_id` (FK), `year`, `season`, `area_hectares`, `production_tonnes`, `yield_value`, `source_id` (FK)
- **`weather`**: `weather_id` (PK), `region_id` (FK), `observation_date`, `year`, `rainfall_mm`, `temperature_c`, `source_id` (FK)
- **`soil`**: `soil_id` (PK), `region_id` (FK), `sample_date`, `soil_ph`, `nitrogen_value`, `phosphorus_value`, `potassium_value`, `nutrient_unit`, `source_id` (FK)
- **`market_prices`**: `price_id` (PK), `crop_id` (FK), `market_name`, `region_id` (FK), `price_date`, `min_price`, `max_price`, `modal_price`, `price_unit`, `arrivals`, `source_id` (FK)
- **`users`**: `user_id` (PK), `username` (UNIQUE), `email` (UNIQUE), `password_hash` (Argon2id), `role` (`Administrator | Analyst | Viewer`), `created_at`
- **`upload_history`**: `upload_id` (PK), `user_id` (FK), `file_name`, `uploaded_at`, `row_count`, `status`, `validation_message`
- **`analysis_history`**: `analysis_id` (PK), `user_id` (FK), `analysis_type`, `filter_summary`, `created_at`

---

## 3. Data Integration & Cleaning Rules Applied

1. **Standardized Aliases:** `"Paddy"` → `"Rice"`, `"Whole Year"` → `"Annual"`, `"orissa"` → `"Odisha"`, trimmed whitespace and consistent Title Case.
2. **Unit Normalization:** Acres → Hectares (`× 0.404686`), Quintals → Tonnes (`÷ 10`), Rainfall cm → mm (`× 10`), Price INR/kg → INR/Quintal (`× 100`).
3. **Zero vs Missing Rule:** Missing optional measurements (`temperature_c`, `nitrogen_value`) remain `NULL` in SQL and `NaN` in Pandas; they are never replaced with `0`.
4. **Safe Yield Computation:** `yield_value = production_tonnes / area_hectares` is derived only when both inputs are non-null and `area_hectares > 0`.
5. **Coverage Honesty:** Soil data intentionally covers 31 of 37 districts (~83.8%) to reflect authentic regional survey gaps.
