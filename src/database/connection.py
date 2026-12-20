"""Database connection management for SQLite (default) and optional MySQL."""

from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator

from config import SCHEMA_PATH, SETTINGS


def get_sqlite_connection(db_path: Path | None = None) -> sqlite3.Connection:
    """Create a configured SQLite connection with foreign keys and Row factory enabled."""
    target = Path(db_path) if db_path is not None else SETTINGS.sqlite_path
    target.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(target))
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


@contextmanager
def db_session(db_path: Path | None = None) -> Iterator[sqlite3.Connection]:
    """Context manager yielding a transactional database connection."""
    if SETTINGS.db_backend == "mysql" and db_path is None:
        import pymysql

        conn = pymysql.connect(
            host=SETTINGS.mysql_host,
            port=SETTINGS.mysql_port,
            user=SETTINGS.mysql_user,
            password=SETTINGS.mysql_password,
            database=SETTINGS.mysql_database,
            cursorclass=pymysql.cursors.DictCursor,
            autocommit=False,
        )
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()
        return

    conn = get_sqlite_connection(db_path)
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db(db_path: Path | None = None, seed_users: bool | None = None) -> None:
    """Initialize database schema and optionally seed default demo user accounts."""
    schema_sql = SCHEMA_PATH.read_text(encoding="utf-8")
    with db_session(db_path) as conn:
        conn.executescript(schema_sql)

    should_seed = SETTINGS.seed_demo_users if seed_users is None else seed_users
    if should_seed:
        ensure_default_users(db_path)


def ensure_default_users(db_path: Path | None = None) -> None:
    """Seed initial academic demo accounts with Argon2-hashed passwords if absent."""
    from src.auth.authentication import hash_password

    demo_accounts = [
        ("admin", "admin@agriinsight.local", "Admin@123", "Administrator"),
        ("analyst", "analyst@agriinsight.local", "Analyst@123", "Analyst"),
        ("viewer", "viewer@agriinsight.local", "Viewer@123", "Viewer"),
    ]
    with db_session(db_path) as conn:
        for username, email, plain_pw, role in demo_accounts:
            existing = conn.execute(
                "SELECT user_id FROM users WHERE username = ?", (username,)
            ).fetchone()
            if existing is None:
                conn.execute(
                    """
                    INSERT INTO users (username, email, password_hash, role)
                    VALUES (?, ?, ?, ?)
                    """,
                    (username, email, hash_password(plain_pw), role),
                )
