"""Tests for SQLite relational integrity, CRUD queries, Argon2 hashing, and RBAC."""

from __future__ import annotations

import pandas as pd
import pytest

from src.auth.authentication import AuthorizationError, can_access_page
from src.database.connection import init_db
from src.database.repository import (
    authenticate_user,
    create_user,
    fetch_production_data,
    fetch_table_counts,
    insert_production_dataframe,
)


def test_database_init_insert_and_query(tmp_path) -> None:
    db_file = tmp_path / "test_agri.db"
    init_db(db_path=db_file, seed_users=True)

    df = pd.DataFrame(
        {
            "state_name": ["Punjab"],
            "district_name": ["Ludhiana"],
            "crop_name": ["Wheat"],
            "crop_category": ["Cereal"],
            "year": [2024],
            "season": ["Rabi"],
            "area_hectares": [250000.0],
            "production_tonnes": [1250000.0],
            "yield_value": [5.0],
        }
    )
    inserted = insert_production_dataframe(
        df, actor_role="Analyst", source_name="Unit Test Source", db_path=db_file
    )
    assert inserted == 1

    fetched = fetch_production_data(db_path=db_file)
    assert len(fetched) == 1
    assert fetched.loc[0, "district_name"] == "Ludhiana"
    assert fetched.loc[0, "yield_value"] == 5.0

    counts = fetch_table_counts(db_path=db_file)
    assert counts["users"] == 3
    assert counts["production"] == 1


def test_argon2_authentication_and_rbac_enforcement(tmp_path) -> None:
    db_file = tmp_path / "test_auth.db"
    init_db(db_path=db_file, seed_users=True)

    admin = authenticate_user("admin", "Admin@123", db_path=db_file)
    assert admin is not None and admin.role == "Administrator"
    assert authenticate_user("admin", "wrong_pw", db_path=db_file) is None

    # Page access controls
    assert can_access_page("Viewer", "1_Executive_Dashboard") is True
    assert can_access_page("Viewer", "3_Data_Cleaning") is False
    assert can_access_page("Viewer", "8_Predictive_Analytics") is False
    assert can_access_page("Viewer", "10_Admin") is False
    assert can_access_page("Analyst", "3_Data_Cleaning") is True
    assert can_access_page("Analyst", "10_Admin") is False
    assert can_access_page("Administrator", "10_Admin") is True

    # Server-side repository mutation checks
    df = pd.DataFrame(
        {
            "state_name": ["Punjab"],
            "district_name": ["Patiala"],
            "crop_name": ["Rice"],
            "year": [2024],
            "season": ["Kharif"],
            "area_hectares": [1000.0],
            "production_tonnes": [4200.0],
        }
    )
    with pytest.raises(AuthorizationError):
        insert_production_dataframe(df, actor_role="Viewer", db_path=db_file)

    with pytest.raises(AuthorizationError):
        create_user(
            "Analyst", "unauth_user", "u@test.local", "Pass@123", "Viewer", db_path=db_file
        )
