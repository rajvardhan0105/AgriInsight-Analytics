# System Architecture, Data Flow & Database ER Diagrams

## 1. Logical Architecture & Data Flow

```mermaid
flowchart TD
    A["Public Portals / CSV & Excel Uploads"] --> B["Ingestion & Validation (src/ingestion/)"]
    B -->|"Schema, Dtypes, Bounds, Duplicates"| C["Cleaning & Standardization (src/preprocessing/)"]
    C -->|"Preserve NULLs, Normalize Units & Aliases"| D["Relational SQL Database (SQLite / MySQL)"]
    D --> E["Analytics Engine (src/analytics/)"]
    E --> F["Streamlit Presentation Layer (app.py + 10 pages/)"]
    F --> G["Interactive Plotly Charts & India Map"]
    F --> H["Optional Chronological ML Forecasting (src/models/)"]
    F --> I["PDF (ReportLab) & Excel (OpenPyXL) Reports (src/reporting/)"]
```

---

## 2. Relational Database ER Diagram

```mermaid
erDiagram
    crops ||--o{ production : "classified in"
    crops ||--o{ market_prices : "traded in"
    regions ||--o{ production : "located in"
    regions ||--o{ weather : "observed at"
    regions ||--o{ soil : "sampled at"
    regions ||--o{ market_prices : "mandi in"
    data_sources ||--o{ production : "sourced from"
    data_sources ||--o{ weather : "sourced from"
    data_sources ||--o{ soil : "sourced from"
    data_sources ||--o{ market_prices : "sourced from"
    users ||--o{ upload_history : "uploads"
    users ||--o{ analysis_history : "runs"

    crops {
        int crop_id PK
        string crop_name UK
        string crop_category
    }
    regions {
        int region_id PK
        string state_name
        string district_name
        string region_code
    }
    data_sources {
        int source_id PK
        string source_name UK
        string source_url
        date retrieval_date
        string licence_notes
    }
    production {
        int production_id PK
        int crop_id FK
        int region_id FK
        int year
        string season
        decimal area_hectares
        decimal production_tonnes
        decimal yield_value
        int source_id FK
    }
    weather {
        int weather_id PK
        int region_id FK
        date observation_date
        int year
        decimal rainfall_mm
        decimal temperature_c
        int source_id FK
    }
    soil {
        int soil_id PK
        int region_id FK
        date sample_date
        decimal soil_ph
        decimal nitrogen_value
        decimal phosphorus_value
        decimal potassium_value
        string nutrient_unit
        int source_id FK
    }
    market_prices {
        int price_id PK
        int crop_id FK
        string market_name
        int region_id FK
        date price_date
        decimal min_price
        decimal max_price
        decimal modal_price
        string price_unit
        decimal arrivals
        int source_id FK
    }
    users {
        int user_id PK
        string username UK
        string email UK
        string password_hash
        string role
        datetime created_at
    }
    upload_history {
        int upload_id PK
        int user_id FK
        string file_name
        datetime uploaded_at
        int row_count
        string status
        string validation_message
    }
    analysis_history {
        int analysis_id PK
        int user_id FK
        string analysis_type
        string filter_summary
        datetime created_at
    }
```
