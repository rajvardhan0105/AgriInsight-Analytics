"""Tests for CSV/Excel upload validation, error reporting, and schema checks."""

from __future__ import annotations

import pandas as pd
import pytest

from src.ingestion.upload import UploadValidationError, load_uploaded_file
from src.ingestion.validation import validate_dataset


def test_valid_csv_and_excel_upload(tmp_path) -> None:
    df = pd.DataFrame(
        {
            "State": ["Punjab", "Haryana"],
            "District": ["Ludhiana", "Karnal"],
            "Crop": ["Wheat", "Rice"],
            "Year": [2023, 2023],
            "Season": ["Rabi", "Kharif"],
            "Area_Ha": [1000.0, 800.0],
            "Production_Tonnes": [4800.0, 2800.0],
        }
    )
    csv_path = tmp_path / "valid_prod.csv"
    xlsx_path = tmp_path / "valid_prod.xlsx"
    df.to_csv(csv_path, index=False)
    df.to_excel(xlsx_path, index=False)

    loaded_csv, meta_csv = load_uploaded_file(csv_path)
    loaded_xlsx, meta_xlsx = load_uploaded_file(xlsx_path)

    assert len(loaded_csv) == 2
    assert meta_csv["extension"] == ".csv"
    assert len(loaded_xlsx) == 2
    assert meta_xlsx["extension"] == ".xlsx"

    report_csv = validate_dataset(loaded_csv, "production")
    report_xlsx = validate_dataset(loaded_xlsx, "production")
    assert report_csv.is_valid is True
    assert report_xlsx.is_valid is True


def test_unsupported_file_format_raises_helpful_error(tmp_path) -> None:
    bad_file = tmp_path / "malicious.exe"
    bad_file.write_bytes(b"MZ_FAKE_EXECUTABLE")

    with pytest.raises(UploadValidationError, match="Unsupported file format"):
        load_uploaded_file(bad_file)


def test_missing_required_columns_produces_clear_errors() -> None:
    incomplete_df = pd.DataFrame({"state": ["Punjab"], "crop": ["Wheat"]})
    report = validate_dataset(incomplete_df, "production")

    assert report.is_valid is False
    assert "area_hectares" in report.missing_columns
    assert "production_tonnes" in report.missing_columns
    assert len(report.errors) == 1
    assert "Missing required columns" in report.errors[0]


def test_detects_missing_values_duplicates_and_domain_anomalies() -> None:
    df = pd.DataFrame(
        {
            "state_name": ["Punjab", "Punjab", "Punjab"],
            "district_name": ["Ludhiana", "Ludhiana", "Amritsar"],
            "sample_date": ["2023-05-01", "2023-05-01", "not-a-date"],
            "soil_ph": [7.5, 7.5, 18.2],  # 18.2 invalid pH
            "nitrogen_value": [210.0, 210.0, None],
        }
    )
    report = validate_dataset(df, "soil")
    assert report.duplicate_count == 1
    assert report.missing_value_counts["nitrogen_value"] == 1
    assert report.invalid_date_counts["sample_date"] == 1
    assert report.domain_rule_violations["invalid_soil_ph_range"] == 1
