-- AgriInsight Analytics Relational Schema (SQLite-compatible, ANSI SQL)
-- Follows Section 8 of the Project Blueprint with primary keys, foreign keys,
-- numeric precision types, date/year fields, and filter indexes.

PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS crops (
    crop_id INTEGER PRIMARY KEY AUTOINCREMENT,
    crop_name TEXT NOT NULL UNIQUE,
    crop_category TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS regions (
    region_id INTEGER PRIMARY KEY AUTOINCREMENT,
    state_name TEXT NOT NULL,
    district_name TEXT NOT NULL,
    region_code TEXT,
    UNIQUE(state_name, district_name)
);

CREATE TABLE IF NOT EXISTS data_sources (
    source_id INTEGER PRIMARY KEY AUTOINCREMENT,
    source_name TEXT NOT NULL UNIQUE,
    source_url TEXT,
    retrieval_date DATE,
    licence_notes TEXT
);

CREATE TABLE IF NOT EXISTS users (
    user_id INTEGER PRIMARY KEY AUTOINCREMENT,
    username TEXT NOT NULL UNIQUE,
    email TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL,
    role TEXT NOT NULL CHECK(role IN ('Administrator', 'Analyst', 'Viewer')),
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS production (
    production_id INTEGER PRIMARY KEY AUTOINCREMENT,
    crop_id INTEGER NOT NULL,
    region_id INTEGER NOT NULL,
    year INTEGER NOT NULL,
    season TEXT NOT NULL,
    area_hectares DECIMAL(14, 2),
    production_tonnes DECIMAL(14, 2),
    yield_value DECIMAL(12, 4),
    source_id INTEGER,
    FOREIGN KEY (crop_id) REFERENCES crops(crop_id) ON DELETE CASCADE,
    FOREIGN KEY (region_id) REFERENCES regions(region_id) ON DELETE CASCADE,
    FOREIGN KEY (source_id) REFERENCES data_sources(source_id) ON DELETE SET NULL,
    UNIQUE(crop_id, region_id, year, season, source_id)
);

CREATE TABLE IF NOT EXISTS weather (
    weather_id INTEGER PRIMARY KEY AUTOINCREMENT,
    region_id INTEGER NOT NULL,
    observation_date DATE NOT NULL,
    year INTEGER NOT NULL,
    rainfall_mm DECIMAL(10, 2),
    temperature_c DECIMAL(6, 2),
    source_id INTEGER,
    FOREIGN KEY (region_id) REFERENCES regions(region_id) ON DELETE CASCADE,
    FOREIGN KEY (source_id) REFERENCES data_sources(source_id) ON DELETE SET NULL,
    UNIQUE(region_id, observation_date, source_id)
);

CREATE TABLE IF NOT EXISTS soil (
    soil_id INTEGER PRIMARY KEY AUTOINCREMENT,
    region_id INTEGER NOT NULL,
    sample_date DATE NOT NULL,
    soil_ph DECIMAL(5, 2),
    nitrogen_value DECIMAL(10, 2),
    phosphorus_value DECIMAL(10, 2),
    potassium_value DECIMAL(10, 2),
    nutrient_unit TEXT NOT NULL DEFAULT 'kg/ha',
    source_id INTEGER,
    FOREIGN KEY (region_id) REFERENCES regions(region_id) ON DELETE CASCADE,
    FOREIGN KEY (source_id) REFERENCES data_sources(source_id) ON DELETE SET NULL,
    UNIQUE(region_id, sample_date, source_id)
);

CREATE TABLE IF NOT EXISTS market_prices (
    price_id INTEGER PRIMARY KEY AUTOINCREMENT,
    crop_id INTEGER NOT NULL,
    market_name TEXT NOT NULL,
    region_id INTEGER NOT NULL,
    price_date DATE NOT NULL,
    min_price DECIMAL(12, 2),
    max_price DECIMAL(12, 2),
    modal_price DECIMAL(12, 2),
    price_unit TEXT NOT NULL DEFAULT 'INR/Quintal',
    arrivals DECIMAL(12, 2),
    source_id INTEGER,
    FOREIGN KEY (crop_id) REFERENCES crops(crop_id) ON DELETE CASCADE,
    FOREIGN KEY (region_id) REFERENCES regions(region_id) ON DELETE CASCADE,
    FOREIGN KEY (source_id) REFERENCES data_sources(source_id) ON DELETE SET NULL,
    UNIQUE(crop_id, market_name, region_id, price_date, source_id)
);

CREATE TABLE IF NOT EXISTS upload_history (
    upload_id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER,
    file_name TEXT NOT NULL,
    uploaded_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    row_count INTEGER NOT NULL DEFAULT 0,
    status TEXT NOT NULL,
    validation_message TEXT,
    FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE SET NULL
);

CREATE TABLE IF NOT EXISTS analysis_history (
    analysis_id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER,
    analysis_type TEXT NOT NULL,
    filter_summary TEXT,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE SET NULL
);

-- Indexes on frequently filtered columns (Section 8.1)
CREATE INDEX IF NOT EXISTS idx_production_crop_region_year ON production(crop_id, region_id, year);
CREATE INDEX IF NOT EXISTS idx_production_year_season ON production(year, season);
CREATE INDEX IF NOT EXISTS idx_weather_region_date ON weather(region_id, observation_date);
CREATE INDEX IF NOT EXISTS idx_weather_year ON weather(year);
CREATE INDEX IF NOT EXISTS idx_soil_region_date ON soil(region_id, sample_date);
CREATE INDEX IF NOT EXISTS idx_market_crop_region_date ON market_prices(crop_id, region_id, price_date);
CREATE INDEX IF NOT EXISTS idx_market_price_date ON market_prices(price_date);
