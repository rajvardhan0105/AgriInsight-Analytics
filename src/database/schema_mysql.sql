-- AgriInsight Analytics Relational Schema (MySQL 8.x Reference DDL)
-- Use this script when migrating DB_BACKEND from sqlite to mysql.

CREATE DATABASE IF NOT EXISTS agriinsight_db CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
USE agriinsight_db;

CREATE TABLE IF NOT EXISTS crops (
    crop_id INT AUTO_INCREMENT PRIMARY KEY,
    crop_name VARCHAR(120) NOT NULL UNIQUE,
    crop_category VARCHAR(80) NOT NULL
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS regions (
    region_id INT AUTO_INCREMENT PRIMARY KEY,
    state_name VARCHAR(120) NOT NULL,
    district_name VARCHAR(120) NOT NULL,
    region_code VARCHAR(32),
    UNIQUE KEY uq_state_district (state_name, district_name)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS data_sources (
    source_id INT AUTO_INCREMENT PRIMARY KEY,
    source_name VARCHAR(180) NOT NULL UNIQUE,
    source_url VARCHAR(500),
    retrieval_date DATE,
    licence_notes TEXT
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS users (
    user_id INT AUTO_INCREMENT PRIMARY KEY,
    username VARCHAR(80) NOT NULL UNIQUE,
    email VARCHAR(180) NOT NULL UNIQUE,
    password_hash VARCHAR(255) NOT NULL,
    role ENUM('Administrator', 'Analyst', 'Viewer') NOT NULL DEFAULT 'Viewer',
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS production (
    production_id BIGINT AUTO_INCREMENT PRIMARY KEY,
    crop_id INT NOT NULL,
    region_id INT NOT NULL,
    year INT NOT NULL,
    season VARCHAR(40) NOT NULL,
    area_hectares DECIMAL(14, 2) NULL,
    production_tonnes DECIMAL(14, 2) NULL,
    yield_value DECIMAL(12, 4) NULL,
    source_id INT NULL,
    CONSTRAINT fk_prod_crop FOREIGN KEY (crop_id) REFERENCES crops(crop_id) ON DELETE CASCADE,
    CONSTRAINT fk_prod_region FOREIGN KEY (region_id) REFERENCES regions(region_id) ON DELETE CASCADE,
    CONSTRAINT fk_prod_source FOREIGN KEY (source_id) REFERENCES data_sources(source_id) ON DELETE SET NULL,
    UNIQUE KEY uq_production_record (crop_id, region_id, year, season, source_id),
    INDEX idx_production_crop_region_year (crop_id, region_id, year)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS weather (
    weather_id BIGINT AUTO_INCREMENT PRIMARY KEY,
    region_id INT NOT NULL,
    observation_date DATE NOT NULL,
    year INT NOT NULL,
    rainfall_mm DECIMAL(10, 2) NULL,
    temperature_c DECIMAL(6, 2) NULL,
    source_id INT NULL,
    CONSTRAINT fk_weather_region FOREIGN KEY (region_id) REFERENCES regions(region_id) ON DELETE CASCADE,
    CONSTRAINT fk_weather_source FOREIGN KEY (source_id) REFERENCES data_sources(source_id) ON DELETE SET NULL,
    UNIQUE KEY uq_weather_record (region_id, observation_date, source_id),
    INDEX idx_weather_region_date (region_id, observation_date)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS soil (
    soil_id BIGINT AUTO_INCREMENT PRIMARY KEY,
    region_id INT NOT NULL,
    sample_date DATE NOT NULL,
    soil_ph DECIMAL(5, 2) NULL,
    nitrogen_value DECIMAL(10, 2) NULL,
    phosphorus_value DECIMAL(10, 2) NULL,
    potassium_value DECIMAL(10, 2) NULL,
    nutrient_unit VARCHAR(32) NOT NULL DEFAULT 'kg/ha',
    source_id INT NULL,
    CONSTRAINT fk_soil_region FOREIGN KEY (region_id) REFERENCES regions(region_id) ON DELETE CASCADE,
    CONSTRAINT fk_soil_source FOREIGN KEY (source_id) REFERENCES data_sources(source_id) ON DELETE SET NULL,
    UNIQUE KEY uq_soil_record (region_id, sample_date, source_id),
    INDEX idx_soil_region_date (region_id, sample_date)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS market_prices (
    price_id BIGINT AUTO_INCREMENT PRIMARY KEY,
    crop_id INT NOT NULL,
    market_name VARCHAR(160) NOT NULL,
    region_id INT NOT NULL,
    price_date DATE NOT NULL,
    min_price DECIMAL(12, 2) NULL,
    max_price DECIMAL(12, 2) NULL,
    modal_price DECIMAL(12, 2) NULL,
    price_unit VARCHAR(40) NOT NULL DEFAULT 'INR/Quintal',
    arrivals DECIMAL(12, 2) NULL,
    source_id INT NULL,
    CONSTRAINT fk_market_crop FOREIGN KEY (crop_id) REFERENCES crops(crop_id) ON DELETE CASCADE,
    CONSTRAINT fk_market_region FOREIGN KEY (region_id) REFERENCES regions(region_id) ON DELETE CASCADE,
    CONSTRAINT fk_market_source FOREIGN KEY (source_id) REFERENCES data_sources(source_id) ON DELETE SET NULL,
    UNIQUE KEY uq_market_record (crop_id, market_name, region_id, price_date, source_id),
    INDEX idx_market_crop_region_date (crop_id, region_id, price_date)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS upload_history (
    upload_id BIGINT AUTO_INCREMENT PRIMARY KEY,
    user_id INT NULL,
    file_name VARCHAR(255) NOT NULL,
    uploaded_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    row_count INT NOT NULL DEFAULT 0,
    status VARCHAR(40) NOT NULL,
    validation_message TEXT,
    CONSTRAINT fk_upload_user FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE SET NULL
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS analysis_history (
    analysis_id BIGINT AUTO_INCREMENT PRIMARY KEY,
    user_id INT NULL,
    analysis_type VARCHAR(100) NOT NULL,
    filter_summary TEXT,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_analysis_user FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE SET NULL
) ENGINE=InnoDB;
