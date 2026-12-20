"""Data access and persistence repository with server-side RBAC enforcement."""

from __future__ import annotations

import sqlite3
from pathlib import Path
from typing import Any

import pandas as pd

from src.auth.authentication import (
    ROLES,
    AuthenticatedUser,
    authorize_action,
    hash_password,
    verify_password,
)
from src.database.connection import db_session

ALLOWED_DATASET_TABLES = frozenset({"production", "weather", "soil", "market_prices"})


def _to_float_or_none(value: Any) -> float | None:
    if value is None or (isinstance(value, float) and pd.isna(value)) or pd.isna(value):
        return None
    return float(value)


def _to_int_or_none(value: Any) -> int | None:
    if value is None or pd.isna(value):
        return None
    return int(value)


def authenticate_user(
    username: str, plain_password: str, db_path: Path | None = None
) -> AuthenticatedUser | None:
    """Authenticate a user by username and password against Argon2 hash in DB."""
    clean_username = (username or "").strip()
    if not clean_username or not plain_password:
        return None
    with db_session(db_path) as conn:
        row = conn.execute(
            "SELECT user_id, username, email, password_hash, role FROM users WHERE username = ?",
            (clean_username,),
        ).fetchone()
        if row is None:
            return None
        if not verify_password(plain_password, row["password_hash"]):
            return None
        return AuthenticatedUser(
            user_id=int(row["user_id"]),
            username=str(row["username"]),
            email=str(row["email"]),
            role=str(row["role"]),
        )


def list_users(actor_role: str, db_path: Path | None = None) -> pd.DataFrame:
    """Return user list (without password hashes) for Administrators."""
    authorize_action(actor_role, "manage_users")
    with db_session(db_path) as conn:
        return pd.read_sql_query(
            "SELECT user_id, username, email, role, created_at FROM users ORDER BY user_id",
            conn,
        )


def create_user(
    actor_role: str,
    username: str,
    email: str,
    plain_password: str,
    role: str,
    db_path: Path | None = None,
) -> int:
    """Create a new user account (Administrator only)."""
    authorize_action(actor_role, "manage_users")
    if role not in ROLES:
        raise ValueError(f"Invalid role '{role}'. Must be one of {ROLES}.")
    pw_hash = hash_password(plain_password)
    with db_session(db_path) as conn:
        cur = conn.execute(
            """
            INSERT INTO users (username, email, password_hash, role)
            VALUES (?, ?, ?, ?)
            """,
            (username.strip(), email.strip(), pw_hash, role),
        )
        return int(cur.lastrowid)


def update_user_role(
    actor_role: str, user_id: int, new_role: str, db_path: Path | None = None
) -> None:
    """Update a user's RBAC role (Administrator only)."""
    authorize_action(actor_role, "manage_users")
    if new_role not in ROLES:
        raise ValueError(f"Invalid role '{new_role}'.")
    with db_session(db_path) as conn:
        conn.execute(
            "UPDATE users SET role = ? WHERE user_id = ?",
            (new_role, int(user_id)),
        )


def reset_user_password(
    actor_role: str, user_id: int, new_password: str, db_path: Path | None = None
) -> None:
    """Reset a user's password hash (Administrator only)."""
    authorize_action(actor_role, "manage_users")
    pw_hash = hash_password(new_password)
    with db_session(db_path) as conn:
        conn.execute(
            "UPDATE users SET password_hash = ? WHERE user_id = ?",
            (pw_hash, int(user_id)),
        )


def get_or_create_crop(
    conn: sqlite3.Connection, crop_name: str, crop_category: str = "Other"
) -> int:
    name = crop_name.strip()
    row = conn.execute("SELECT crop_id FROM crops WHERE crop_name = ?", (name,)).fetchone()
    if row is not None:
        return int(row["crop_id"])
    cur = conn.execute(
        "INSERT INTO crops (crop_name, crop_category) VALUES (?, ?)",
        (name, crop_category.strip() or "Other"),
    )
    return int(cur.lastrowid)


def get_or_create_region(
    conn: sqlite3.Connection,
    state_name: str,
    district_name: str,
    region_code: str | None = None,
) -> int:
    state = state_name.strip()
    district = district_name.strip()
    row = conn.execute(
        "SELECT region_id FROM regions WHERE state_name = ? AND district_name = ?",
        (state, district),
    ).fetchone()
    if row is not None:
        return int(row["region_id"])
    code = region_code or f"{state[:2].upper()}-{district[:3].upper()}"
    cur = conn.execute(
        "INSERT INTO regions (state_name, district_name, region_code) VALUES (?, ?, ?)",
        (state, district, code),
    )
    return int(cur.lastrowid)


def get_or_create_data_source(
    conn: sqlite3.Connection,
    source_name: str,
    source_url: str = "",
    retrieval_date: str | None = None,
    licence_notes: str = "",
) -> int:
    name = source_name.strip() or "User Uploaded Dataset"
    row = conn.execute(
        "SELECT source_id FROM data_sources WHERE source_name = ?", (name,)
    ).fetchone()
    if row is not None:
        return int(row["source_id"])
    cur = conn.execute(
        """
        INSERT INTO data_sources (source_name, source_url, retrieval_date, licence_notes)
        VALUES (?, ?, ?, ?)
        """,
        (name, source_url, retrieval_date, licence_notes),
    )
    return int(cur.lastrowid)


def upsert_data_source(
    actor_role: str,
    source_name: str,
    source_url: str,
    retrieval_date: str,
    licence_notes: str,
    db_path: Path | None = None,
) -> int:
    """Insert or update a dataset provenance record (Administrator only)."""
    authorize_action(actor_role, "manage_data_sources")
    with db_session(db_path) as conn:
        existing = conn.execute(
            "SELECT source_id FROM data_sources WHERE source_name = ?",
            (source_name.strip(),),
        ).fetchone()
        if existing is not None:
            conn.execute(
                """
                UPDATE data_sources
                SET source_url = ?, retrieval_date = ?, licence_notes = ?
                WHERE source_id = ?
                """,
                (source_url.strip(), retrieval_date, licence_notes.strip(), int(existing["source_id"])),
            )
            return int(existing["source_id"])
        cur = conn.execute(
            """
            INSERT INTO data_sources (source_name, source_url, retrieval_date, licence_notes)
            VALUES (?, ?, ?, ?)
            """,
            (source_name.strip(), source_url.strip(), retrieval_date, licence_notes.strip()),
        )
        return int(cur.lastrowid)


def list_data_sources(db_path: Path | None = None) -> pd.DataFrame:
    """List all registered dataset provenance records."""
    with db_session(db_path) as conn:
        return pd.read_sql_query(
            "SELECT source_id, source_name, source_url, retrieval_date, licence_notes FROM data_sources ORDER BY source_id",
            conn,
        )


def log_upload(
    user_id: int | None,
    file_name: str,
    row_count: int,
    status: str,
    validation_message: str,
    db_path: Path | None = None,
) -> int:
    """Record a dataset upload attempt in upload_history."""
    with db_session(db_path) as conn:
        cur = conn.execute(
            """
            INSERT INTO upload_history (user_id, file_name, row_count, status, validation_message)
            VALUES (?, ?, ?, ?, ?)
            """,
            (user_id, file_name, int(row_count), status, validation_message),
        )
        return int(cur.lastrowid)


def list_upload_history(db_path: Path | None = None) -> pd.DataFrame:
    """Return upload history joined with username."""
    with db_session(db_path) as conn:
        return pd.read_sql_query(
            """
            SELECT u_log.upload_id, COALESCE(usr.username, 'system') AS username,
                   u_log.file_name, u_log.uploaded_at, u_log.row_count,
                   u_log.status, u_log.validation_message
            FROM upload_history u_log
            LEFT JOIN users usr ON u_log.user_id = usr.user_id
            ORDER BY u_log.upload_id DESC
            """,
            conn,
        )


def log_analysis(
    user_id: int | None,
    analysis_type: str,
    filter_summary: str,
    db_path: Path | None = None,
) -> int:
    """Record an analytical export or modeling run in analysis_history."""
    with db_session(db_path) as conn:
        cur = conn.execute(
            """
            INSERT INTO analysis_history (user_id, analysis_type, filter_summary)
            VALUES (?, ?, ?)
            """,
            (user_id, analysis_type, filter_summary),
        )
        return int(cur.lastrowid)


def list_analysis_history(db_path: Path | None = None) -> pd.DataFrame:
    """Return audit log of generated reports and predictive runs."""
    with db_session(db_path) as conn:
        return pd.read_sql_query(
            """
            SELECT a.analysis_id, COALESCE(u.username, 'system') AS username,
                   a.analysis_type, a.filter_summary, a.created_at
            FROM analysis_history a
            LEFT JOIN users u ON a.user_id = u.user_id
            ORDER BY a.analysis_id DESC
            """,
            conn,
        )


def insert_production_dataframe(
    df: pd.DataFrame,
    actor_role: str,
    source_name: str = "User Uploaded Dataset",
    source_url: str = "",
    retrieval_date: str | None = None,
    licence_notes: str = "",
    db_path: Path | None = None,
) -> int:
    """Persist cleaned production rows into normalized SQL tables."""
    authorize_action(actor_role, "clean_and_save_dataset")
    if df.empty:
        return 0
    inserted = 0
    with db_session(db_path) as conn:
        default_source_id = get_or_create_data_source(
            conn, source_name, source_url, retrieval_date, licence_notes
        )
        for row in df.to_dict(orient="records"):
            row_src = str(row.get("source_name") or source_name)
            src_id = (
                default_source_id
                if row_src == source_name
                else get_or_create_data_source(conn, row_src, source_url, retrieval_date, licence_notes)
            )
            crop_id = get_or_create_crop(
                conn, str(row["crop_name"]), str(row.get("crop_category") or "Other")
            )
            region_id = get_or_create_region(
                conn, str(row["state_name"]), str(row["district_name"])
            )
            area = _to_float_or_none(row.get("area_hectares"))
            prod = _to_float_or_none(row.get("production_tonnes"))
            yld = _to_float_or_none(row.get("yield_value"))
            if yld is None and area is not None and area > 0 and prod is not None:
                yld = round(prod / area, 4)

            cur = conn.execute(
                """
                INSERT OR REPLACE INTO production
                (crop_id, region_id, year, season, area_hectares, production_tonnes, yield_value, source_id)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    crop_id,
                    region_id,
                    int(row["year"]),
                    str(row["season"]),
                    area,
                    prod,
                    yld,
                    src_id,
                ),
            )
            if cur.rowcount:
                inserted += 1
    return inserted


def insert_weather_dataframe(
    df: pd.DataFrame,
    actor_role: str,
    source_name: str = "User Uploaded Dataset",
    source_url: str = "",
    retrieval_date: str | None = None,
    licence_notes: str = "",
    db_path: Path | None = None,
) -> int:
    """Persist cleaned weather rows into normalized SQL tables."""
    authorize_action(actor_role, "clean_and_save_dataset")
    if df.empty:
        return 0
    inserted = 0
    with db_session(db_path) as conn:
        default_source_id = get_or_create_data_source(
            conn, source_name, source_url, retrieval_date, licence_notes
        )
        for row in df.to_dict(orient="records"):
            row_src = str(row.get("source_name") or source_name)
            src_id = (
                default_source_id
                if row_src == source_name
                else get_or_create_data_source(conn, row_src, source_url, retrieval_date, licence_notes)
            )
            region_id = get_or_create_region(
                conn, str(row["state_name"]), str(row["district_name"])
            )
            obs_date = str(row["observation_date"])[:10]
            year_val = _to_int_or_none(row.get("year")) or int(obs_date[:4])
            cur = conn.execute(
                """
                INSERT OR REPLACE INTO weather
                (region_id, observation_date, year, rainfall_mm, temperature_c, source_id)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    region_id,
                    obs_date,
                    year_val,
                    _to_float_or_none(row.get("rainfall_mm")),
                    _to_float_or_none(row.get("temperature_c")),
                    src_id,
                ),
            )
            if cur.rowcount:
                inserted += 1
    return inserted


def insert_soil_dataframe(
    df: pd.DataFrame,
    actor_role: str,
    source_name: str = "User Uploaded Dataset",
    source_url: str = "",
    retrieval_date: str | None = None,
    licence_notes: str = "",
    db_path: Path | None = None,
) -> int:
    """Persist cleaned soil indicator rows into normalized SQL tables."""
    authorize_action(actor_role, "clean_and_save_dataset")
    if df.empty:
        return 0
    inserted = 0
    with db_session(db_path) as conn:
        default_source_id = get_or_create_data_source(
            conn, source_name, source_url, retrieval_date, licence_notes
        )
        for row in df.to_dict(orient="records"):
            row_src = str(row.get("source_name") or source_name)
            src_id = (
                default_source_id
                if row_src == source_name
                else get_or_create_data_source(conn, row_src, source_url, retrieval_date, licence_notes)
            )
            region_id = get_or_create_region(
                conn, str(row["state_name"]), str(row["district_name"])
            )
            sample_date = str(row["sample_date"])[:10]
            cur = conn.execute(
                """
                INSERT OR REPLACE INTO soil
                (region_id, sample_date, soil_ph, nitrogen_value, phosphorus_value,
                 potassium_value, nutrient_unit, source_id)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    region_id,
                    sample_date,
                    _to_float_or_none(row.get("soil_ph")),
                    _to_float_or_none(row.get("nitrogen_value")),
                    _to_float_or_none(row.get("phosphorus_value")),
                    _to_float_or_none(row.get("potassium_value")),
                    str(row.get("nutrient_unit") or "kg/ha"),
                    src_id,
                ),
            )
            if cur.rowcount:
                inserted += 1
    return inserted


def insert_market_dataframe(
    df: pd.DataFrame,
    actor_role: str,
    source_name: str = "User Uploaded Dataset",
    source_url: str = "",
    retrieval_date: str | None = None,
    licence_notes: str = "",
    db_path: Path | None = None,
) -> int:
    """Persist cleaned market price rows into normalized SQL tables."""
    authorize_action(actor_role, "clean_and_save_dataset")
    if df.empty:
        return 0
    inserted = 0
    with db_session(db_path) as conn:
        default_source_id = get_or_create_data_source(
            conn, source_name, source_url, retrieval_date, licence_notes
        )
        for row in df.to_dict(orient="records"):
            row_src = str(row.get("source_name") or source_name)
            src_id = (
                default_source_id
                if row_src == source_name
                else get_or_create_data_source(conn, row_src, source_url, retrieval_date, licence_notes)
            )
            crop_id = get_or_create_crop(
                conn, str(row["crop_name"]), str(row.get("crop_category") or "Other")
            )
            region_id = get_or_create_region(
                conn, str(row["state_name"]), str(row["district_name"])
            )
            price_date = str(row["price_date"])[:10]
            cur = conn.execute(
                """
                INSERT OR REPLACE INTO market_prices
                (crop_id, market_name, region_id, price_date, min_price, max_price,
                 modal_price, price_unit, arrivals, source_id)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    crop_id,
                    str(row["market_name"]).strip(),
                    region_id,
                    price_date,
                    _to_float_or_none(row.get("min_price")),
                    _to_float_or_none(row.get("max_price")),
                    _to_float_or_none(row.get("modal_price")),
                    str(row.get("price_unit") or "INR/Quintal"),
                    _to_float_or_none(row.get("arrivals")),
                    src_id,
                ),
            )
            if cur.rowcount:
                inserted += 1
    return inserted


def fetch_production_data(db_path: Path | None = None) -> pd.DataFrame:
    """Query joined production data with crop, region, and provenance details."""
    with db_session(db_path) as conn:
        return pd.read_sql_query(
            """
            SELECT p.production_id, c.crop_name, c.crop_category,
                   r.state_name, r.district_name, r.region_code,
                   p.year, p.season,
                   CAST(p.area_hectares AS REAL) AS area_hectares,
                   CAST(p.production_tonnes AS REAL) AS production_tonnes,
                   CAST(p.yield_value AS REAL) AS yield_value,
                   ds.source_name, ds.retrieval_date
            FROM production p
            JOIN crops c ON p.crop_id = c.crop_id
            JOIN regions r ON p.region_id = r.region_id
            LEFT JOIN data_sources ds ON p.source_id = ds.source_id
            ORDER BY p.year, r.state_name, r.district_name, c.crop_name
            """,
            conn,
        )


def fetch_weather_data(db_path: Path | None = None) -> pd.DataFrame:
    """Query joined weather observations with region and provenance details."""
    with db_session(db_path) as conn:
        return pd.read_sql_query(
            """
            SELECT w.weather_id, r.state_name, r.district_name, r.region_code,
                   w.observation_date, w.year,
                   CAST(w.rainfall_mm AS REAL) AS rainfall_mm,
                   CAST(w.temperature_c AS REAL) AS temperature_c,
                   ds.source_name, ds.retrieval_date
            FROM weather w
            JOIN regions r ON w.region_id = r.region_id
            LEFT JOIN data_sources ds ON w.source_id = ds.source_id
            ORDER BY w.observation_date, r.state_name, r.district_name
            """,
            conn,
        )


def fetch_soil_data(db_path: Path | None = None) -> pd.DataFrame:
    """Query joined soil indicator records with region and provenance details."""
    with db_session(db_path) as conn:
        return pd.read_sql_query(
            """
            SELECT s.soil_id, r.state_name, r.district_name, r.region_code,
                   s.sample_date,
                   CAST(s.soil_ph AS REAL) AS soil_ph,
                   CAST(s.nitrogen_value AS REAL) AS nitrogen_value,
                   CAST(s.phosphorus_value AS REAL) AS phosphorus_value,
                   CAST(s.potassium_value AS REAL) AS potassium_value,
                   s.nutrient_unit, ds.source_name, ds.retrieval_date
            FROM soil s
            JOIN regions r ON s.region_id = r.region_id
            LEFT JOIN data_sources ds ON s.source_id = ds.source_id
            ORDER BY s.sample_date, r.state_name, r.district_name
            """,
            conn,
        )


def fetch_market_data(db_path: Path | None = None) -> pd.DataFrame:
    """Query joined mandi price records with crop, region, and provenance details."""
    with db_session(db_path) as conn:
        return pd.read_sql_query(
            """
            SELECT m.price_id, c.crop_name, c.crop_category,
                   m.market_name, r.state_name, r.district_name,
                   m.price_date,
                   CAST(m.min_price AS REAL) AS min_price,
                   CAST(m.max_price AS REAL) AS max_price,
                   CAST(m.modal_price AS REAL) AS modal_price,
                   m.price_unit,
                   CAST(m.arrivals AS REAL) AS arrivals,
                   ds.source_name, ds.retrieval_date
            FROM market_prices m
            JOIN crops c ON m.crop_id = c.crop_id
            JOIN regions r ON m.region_id = r.region_id
            LEFT JOIN data_sources ds ON m.source_id = ds.source_id
            ORDER BY m.price_date, r.state_name, m.market_name, c.crop_name
            """,
            conn,
        )


def fetch_table_counts(db_path: Path | None = None) -> dict[str, int]:
    """Return record counts for core tables in the database."""
    tables = (
        "crops",
        "regions",
        "production",
        "weather",
        "soil",
        "market_prices",
        "data_sources",
        "users",
        "upload_history",
        "analysis_history",
    )
    counts: dict[str, int] = {}
    with db_session(db_path) as conn:
        for tbl in tables:
            row = conn.execute(f"SELECT COUNT(*) AS cnt FROM {tbl}").fetchone()
            counts[tbl] = int(row["cnt"])
    return counts


def fetch_dataset_preview(table_name: str, db_path: Path | None = None) -> pd.DataFrame:
    """Safely fetch one of the four whitelisted analytical datasets."""
    if table_name not in ALLOWED_DATASET_TABLES:
        raise ValueError(f"Unsupported dataset '{table_name}'.")
    dispatch = {
        "production": fetch_production_data,
        "weather": fetch_weather_data,
        "soil": fetch_soil_data,
        "market_prices": fetch_market_data,
    }
    return dispatch[table_name](db_path=db_path)
