"""Central configuration for AgriInsight Analytics."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")


@dataclass(frozen=True)
class Settings:
    """Application configuration loaded from environment variables with safe defaults."""

    app_title: str = "AgriInsight Analytics"
    app_subtitle: str = "Agricultural Data Analytics & Crop Productivity Intelligence System"
    academic_category: str = "BCA Final-Year Major Project"
    db_backend: str = os.getenv("DB_BACKEND", "sqlite").lower()
    sqlite_path: Path = Path(
        os.getenv("SQLITE_DB_PATH", str(BASE_DIR / "data" / "agriinsight.db"))
    )
    mysql_host: str = os.getenv("MYSQL_HOST", "localhost")
    mysql_port: int = int(os.getenv("MYSQL_PORT", "3306"))
    mysql_user: str = os.getenv("MYSQL_USER", "agriinsight")
    mysql_password: str = os.getenv("MYSQL_PASSWORD", "")
    mysql_database: str = os.getenv("MYSQL_DATABASE", "agriinsight_db")
    max_upload_mb: int = int(os.getenv("MAX_UPLOAD_MB", "25"))
    default_theme_green: str = "#1B4332"
    accent_green: str = "#2D6A4F"
    soft_green: str = "#52B788"
    bg_offwhite: str = "#F8FAF7"
    accent_amber: str = "#D97706"
    seed_demo_users: bool = os.getenv("SEED_DEMO_USERS", "true").lower() == "true"


SETTINGS = Settings()

DATA_DIR = BASE_DIR / "data"
RAW_DATA_DIR = DATA_DIR / "raw"
PROCESSED_DATA_DIR = DATA_DIR / "processed"
SAMPLE_DATA_DIR = DATA_DIR / "sample"
ASSETS_DIR = BASE_DIR / "assets"
REPORTS_DIR = BASE_DIR / "reports"
DOCS_DIR = BASE_DIR / "docs"
SCHEMA_PATH = BASE_DIR / "src" / "database" / "schema.sql"
LOGO_PATH = ASSETS_DIR / "logo.png"
STYLES_PATH = ASSETS_DIR / "styles.css"

for _dir in (RAW_DATA_DIR, PROCESSED_DATA_DIR, SAMPLE_DATA_DIR, ASSETS_DIR, REPORTS_DIR):
    _dir.mkdir(parents=True, exist_ok=True)
