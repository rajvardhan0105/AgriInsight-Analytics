# AgriInsight Analytics – Agricultural Data Analytics & Crop Productivity Intelligence System
**BCA Final-Year Major Project Report**

---

## Abstract
Agricultural outcomes across India depend on an interplay of cropping choices, cultivated land area, monsoon and seasonal rainfall, temperature, soil nutrient status, and wholesale market pricing. However, relevant agricultural data is fragmented across independent portals with heterogeneous file formats, inconsistent regional spelling, mixed measurement units, and missing observations. **AgriInsight Analytics** addresses this problem by delivering an integrated, Python- and SQL-backed web analytics platform built with **Streamlit, Pandas, NumPy, Plotly, ReportLab, and OpenPyXL**. The system implements an end-to-end analytical pipeline covering data ingestion and validation, standardized cleaning that explicitly preserves missing values as `NULL`, normalized relational storage (`SQLite` with `MySQL` schema compatibility), domain-focused dashboards (Crop Production, Weather & Rainfall, Soil Analytics, Market Intelligence), role-based access control (`Administrator`, `Analyst`, `Viewer`) secured with Argon2id hashing, optional chronological machine-learning forecasting benchmarked against baselines, and downloadable PDF and Excel analytical reports.

---

## 1. Problem Statement, Aim & Objectives

### 1.1 Problem Statement
Agricultural researchers, students, and analysts often struggle to combine crop production tables, meteorological rainfall logs, soil nutrient surveys, and APMC mandi price records because sources differ in file format, geographic naming, date structure, and measurement units.

### 1.2 Aim
To design and implement an interactive agricultural data analytics platform that cleans, stores, analyzes, visualizes, and exports insights across crop production, weather, soil, and market datasets.

### 1.3 Objectives
1. Consolidate multi-domain agricultural datasets modeled on public Indian institutional schemas (`data.gov.in`, `IMD`, `ICAR`, `AGMARKNET`).
2. Build a reusable data validation and cleaning pipeline covering missing values, duplicates, date normalization, alias standardization, and unit conversion.
3. Store structured records in a 10-table normalized SQL database with foreign-key constraints and filter indexes.
4. Provide interactive KPI cards, exploratory comparisons, correlation diagnostics, and spatial visualization across 10 Streamlit pages.
5. Support downloadable PDF (`ReportLab`) and Excel (`OpenPyXL`) reports embedding active filters, units, and dataset provenance.
6. Provide optional predictive experiments using strictly chronological holdout evaluation against baseline models.

---

## 2. Scope & Intended Users
- **Scope:** Historical regional agricultural analysis across 12 Indian states and 37 districts (2015–2024), featuring a 6-district **Punjab Case Study** alongside CSV/Excel user upload support. Not intended as guaranteed farm-level agronomic advice.
- **Intended Users:**
  - **Administrator:** Manages user accounts, roles, source metadata, upload/analysis logs, and database initialization.
  - **Analyst / Student:** Explores datasets, uploads and cleans new CSV/Excel files, runs forecasting experiments, and generates custom PDF/Excel reports.
  - **Viewer:** Views published dashboards, Data Explorer views, and archived analytical reports.

---

## 3. System Architecture & Technology Stack
- **Language & Runtime:** Python 3.12
- **Web Interface:** Streamlit multi-page application (`app.py` + `pages/1_*` through `10_*`)
- **Data Processing:** Pandas, NumPy, SciPy
- **Visualization:** Plotly (interactive line, bar, stacked bar, scatter, heatmap, box plot, India geo-scatter map) + Matplotlib (PDF snapshots)
- **Database:** SQLite (`src/database/schema.sql`, default local engine) with MySQL reference DDL (`src/database/schema_mysql.sql`)
- **Security:** Argon2id password hashing (`argon2-cffi`) and server-side RBAC checks (`src/auth/authentication.py` & `src/database/repository.py`)
- **Reporting:** OpenPyXL (styled multi-sheet `.xlsx`) & ReportLab (A4 `.pdf`)
- **Optional Machine Learning:** Scikit-learn (`LinearRegression`, `RandomForestRegressor`, `GradientBoostingRegressor`)

---

## 4. Analytical Methodology & Key KPI Definitions
- **Total Production (Tonnes):** Sum of valid `production_tonnes` over filtered records.
- **Total Cultivated Area (Hectares):** Sum of valid `area_hectares` over filtered records.
- **Weighted Yield (Tonnes/Hectare):** `Total Production ÷ Total Cultivated Area` (guarded when area ≤ 0).
- **Year-over-Year Change (%):** `((Current Year − Previous Year) ÷ Previous Year) × 100`, safely returning `N/A` if previous year is zero or missing.
- **Correlation (Pearson `r` / Spearman `ρ`):** Strictly exploratory measure of association on aligned `(state, district, year)` aggregates; correlation does not prove causation.
- **Missing Value Integrity:** Missing measurements are never silently replaced with `0`.

---

## 5. Known Limitations & Future Enhancements
### Honest Project Limitations
1. Built-in datasets are curated academic benchmarks structured on institutional schemas; live government portal feeds vary in update cadence and district completeness.
2. Soil indicators cover 31 of 37 database districts (~83.8%), demonstrating incomplete regional sampling coverage.
3. Market prices vary by commodity grade, moisture, and local mandi rules; modal prices are averaged transparently with explicit unit labeling (`INR/Quintal`).
4. Correlation and regional forecasting cannot capture individual field soil micro-variability, pest events, or policy shocks.

### Future Scope
- Integrate district-level polygon GeoJSON choropleths for verified administrative boundaries.
- Connect scheduled automated ingestion pipelines to official APIs where licensing permits.
- Add multilingual dashboard labels (e.g., Punjabi, Hindi, English) and saved user workspace presets.
