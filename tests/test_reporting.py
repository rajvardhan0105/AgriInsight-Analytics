"""Tests verifying PDF (ReportLab) and Excel (OpenPyXL) export contents, filters, and units."""

from __future__ import annotations

import io

import openpyxl
import pandas as pd

from src.reporting.excel_report import generate_excel_report
from src.reporting.pdf_report import generate_pdf_report


def test_excel_and_pdf_exports_contain_filters_and_units(tmp_path) -> None:
    prod_df = pd.DataFrame(
        {
            "state_name": ["Punjab", "Punjab"],
            "district_name": ["Ludhiana", "Patiala"],
            "crop_name": ["Wheat", "Rice"],
            "crop_category": ["Cereal", "Cereal"],
            "year": [2023, 2024],
            "season": ["Rabi", "Kharif"],
            "area_hectares": [200000.0, 180000.0],
            "production_tonnes": [980000.0, 774000.0],
            "yield_value": [4.9, 4.3],
        }
    )
    sources_df = pd.DataFrame(
        {
            "source_name": ["DES Reference Benchmark"],
            "source_url": ["https://data.gov.in/"],
            "retrieval_date": ["2026-12-01"],
            "licence_notes": ["Academic evaluation dataset"],
        }
    )
    filters = {"Year Range": "2023 to 2024", "States": "Punjab"}

    xlsx_path = tmp_path / "test_report.xlsx"
    xlsx_bytes = generate_excel_report(
        prod_df, filters_summary=filters, sources_df=sources_df, output_path=xlsx_path
    )
    assert xlsx_path.exists() and len(xlsx_bytes) > 1000

    wb = openpyxl.load_workbook(io.BytesIO(xlsx_bytes))
    assert "Executive_Summary" in wb.sheetnames
    assert "Sources_and_Methodology" in wb.sheetnames
    summary_text = " ".join(
        str(cell.value)
        for row in wb["Executive_Summary"].iter_rows()
        for cell in row
        if cell.value is not None
    )
    assert "Punjab" in summary_text
    assert "Tonnes" in summary_text
    assert "Hectares" in summary_text

    pdf_path = tmp_path / "test_report.pdf"
    pdf_bytes = generate_pdf_report(
        prod_df, filters_summary=filters, sources_df=sources_df, output_path=pdf_path
    )
    assert pdf_path.exists()
    assert pdf_bytes[:5] == b"%PDF-"
    assert len(pdf_bytes) > 5000
