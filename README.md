# AgriInsight Analytics

[![Live Explorer](https://img.shields.io/badge/Live%20Explorer-GitHub%20Pages-1B4332?logo=githubpages&logoColor=white)](https://rajvardhan0105.github.io/AgriInsight-Analytics/)
![Python](https://img.shields.io/badge/Python-3.11%20%7C%203.12-1B4332?logo=python&logoColor=white)
![Streamlit](https://img.shields.io/badge/Streamlit-1.36+-FF4B4B?logo=streamlit&logoColor=white)
![SQLite](https://img.shields.io/badge/Database-SQLite%20%2F%20MySQL-2D6A4F)
![Tests](https://img.shields.io/badge/Pytest-21%20Passing-15803D)

> **Live Interactive Browser Explorer (GitHub Pages):** [https://rajvardhan0105.github.io/AgriInsight-Analytics/](https://rajvardhan0105.github.io/AgriInsight-Analytics/)  
> Explore the real `data/processed/*.csv` datasets, Punjab benchmark, monsoon anomalies, soil N-P-K bands, seasonal mandi indices, and sample PDF/Excel reports directly in your browser. Run `streamlit run app.py` (or Docker / Streamlit Cloud) for the full 10-page Python edition with Argon2 RBAC, Cleaning Studio, and Scikit-Learn forecasting.

**Agricultural Data Analytics & Crop Productivity Intelligence System**  
*BCA Final-Year Major Project*

---

## 1. Project Overview

**AgriInsight Analytics** is a web-based agricultural data analytics platform built with **Python, SQL (SQLite / MySQL), Streamlit, Pandas, NumPy, Plotly, Scikit-Learn, ReportLab, and OpenPyXL**. It consolidates crop production, cultivated area, yield, monthly rainfall and temperature, soil health indicators, and mandi market prices into a normalized relational database with an interactive multi-page dashboard.

On first launch (including fresh clones, Docker containers, or Streamlit Community Cloud), the application **automatically initializes the SQLite schema, Argon2id user accounts, and seeds the curated benchmark datasets** from `data/processed/`.

> **Project Positioning:** Data cleaning, exploratory data analysis, descriptive statistics, and interactive visualization are the primary focus. Machine Learning (chronological yield and mandi price forecasting) is included strictly as an optional extension evaluated against naive baselines.

---

## 2. Key Functional Modules

| Page | Module | Primary Capabilities |
|---|---|---|
| `app.py` | Home & Auth Hub | Project overview, live DB summary, 1-click demo role sign-in + Argon2 login, provenance table |
| `1_Executive_Dashboard.py` | Executive Dashboard | Global filters, **Punjab Case Study vs Rest-of-India Yield Benchmark**, KPI cards, YoY trend, top crops & states |
| `2_Data_Explorer.py` | Data Explorer | Inspect all 4 analytical tables, schema & `NULL` completeness charts, descriptive stats, CSV export |
| `3_Data_Cleaning.py` | Data Cleaning Studio | Downloadable CSV schema templates, CSV/Excel upload, validation, alias/unit standardization, safe SQL commit *(Analyst/Admin)* |
| `4_Crop_Production.py` | Crop Production | Multi-filter trends, seasonal composition, State × Crop heatmap, top/declining movers, India district geo map |
| `5_Weather_Rainfall.py` | Weather & Rainfall | Annual & seasonal rainfall, **Monsoon Deficit/Normal/Excess Anomaly Classifier**, aligned rainfall–yield scatter & correlation |
| `6_Soil_Analytics.py` | Soil Analytics | Soil pH band breakdown, **ICAR-style N-P-K Adequacy Band Distribution**, regional box plots, district coverage gauge |
| `7_Market_Intelligence.py` | Market Intelligence | Commodity & mandi filters, modal price band, **Month-of-Year Seasonal Price Index**, **Mandi Volatility vs Arrivals Quadrant** |
| `8_Predictive_Analytics.py` | Predictive Analytics | Chronological holdout yield & mandi price forecasting vs naive baselines, **±1 RMSE band**, **Feature Contribution chart**, CSV export *(Analyst/Admin)* |
| `9_Reports.py` | Reports & Exports | Pre-generated library + custom **ReportLab PDF** & **OpenPyXL Excel** report builder |
| `10_Admin.py` | Admin Console | User/role governance, dataset provenance registry, upload/analysis logs, DB reseed *(Admin only)* |

---

## 3. Setup & Local Run Instructions

### Windows (PowerShell)
```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
streamlit run app.py
```
Or simply double-click **`RUN_AGRIINSIGHT.bat`** inside the project folder (or run `python launch.py` to auto-open on an available port).

### macOS / Linux
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
streamlit run app.py
```

### Docker
```bash
docker build -t agriinsight-analytics .
docker run -p 8501:8501 agriinsight-analytics
```

### Streamlit Community Cloud Deployment
1. Push or fork `rajvardhan0105/AgriInsight-Analytics` on GitHub.
2. Open [share.streamlit.io](https://share.streamlit.io/) → **New app**.
3. Select repository `rajvardhan0105/AgriInsight-Analytics`, branch `main`, and main file path `app.py`.
4. Click **Deploy** — the SQLite database auto-seeds on initial boot with zero manual setup.

---

## 4. Academic Demo Accounts

Passwords are stored solely as **Argon2id** hashes in `users` (1-click Demo buttons are also available on the Home screen):

| Role | Username | Demo Password | Access Scope |
|---|---|---|---|
| Administrator | `admin` | `Admin@123` | All modules, user management, data sources, logs, DB reseed |
| Analyst | `analyst` | `Analyst@123` | Dashboards, Explorer, Data Cleaning Upload, Forecasting, PDF/Excel Report Generation |
| Viewer | `viewer` | `Viewer@123` | Read-only Dashboards, Data Explorer, and Published Reports |

---

## 5. Folder Structure

- `app.py`, `config.py`, `launch.py`, `requirements.txt`, `Dockerfile`, `RUN_AGRIINSIGHT.bat`
- `pages/` — 10 Streamlit application pages
- `src/auth/` — Argon2 password hashing and server-side RBAC enforcement
- `src/database/` — `schema.sql`, `schema_mysql.sql`, `connection.py`, `repository.py`, `seed.py`
- `src/ingestion/` — CSV/Excel upload parser and schema/domain validation
- `src/preprocessing/` — Alias & unit standardization, explicit `NULL` preservation, alignment utilities
- `src/analytics/` — KPIs, YoY growth, Pearson/Spearman correlations, Punjab benchmark, weather anomalies, NPK adequacy, seasonal price index
- `src/visualization/` — Branded Plotly charts and India district geo-scatter map
- `src/models/` — Chronological holdout forecasting vs baselines + feature importance extraction
- `src/reporting/` — Styled OpenPyXL Excel & ReportLab PDF generators
- `data/` — `raw/`, `processed/`, `sample/`, `generate_sample_data.py`
- `reports/` — Sample and user-exported PDF & Excel analytical reports
- `tests/` — Automated `pytest` verification suite
- `docs/` — Dataset inventory, architecture/ER diagrams, test plan, and final academic report

---

## 6. Running Automated Tests

```powershell
pytest -v
```

> A ready-to-use GitHub Actions CI template is included in [`docs/workflows/ci.yml`](./docs/workflows/ci.yml); copy it to `.github/workflows/ci.yml` if you want automated workflow runs on push.

---

## 7. Honest Scope & Known Limitations

1. Built-in datasets are curated academic benchmarks modeled on `data.gov.in` (DES), `IMD`, `ICAR Soil Health Card`, and `AGMARKNET` schemas; real institutional CSV/Excel files can be uploaded via **Data Cleaning Studio**.
2. Missing values are preserved explicitly as `NULL` and are never silently replaced with `0`.
3. Correlations between rainfall, soil, and yield indicate statistical association only, never causation.
4. Historical regional averages and forecasting models are for analytical exploration, not farm-level prescriptions.
