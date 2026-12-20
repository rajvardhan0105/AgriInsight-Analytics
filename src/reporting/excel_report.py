"""Styled OpenPyXL analytical Excel report generator."""

from __future__ import annotations

import io
from datetime import datetime
from pathlib import Path
from typing import Any

import pandas as pd
from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

from src.analytics.kpis import compute_production_kpis, generate_executive_observations
from src.analytics.production import summarize_by_crop, summarize_by_state

_HEADER_FILL = PatternFill(start_color="1B4332", end_color="1B4332", fill_type="solid")
_SUBHEADER_FILL = PatternFill(start_color="D8F3DC", end_color="D8F3DC", fill_type="solid")
_HEADER_FONT = Font(color="FFFFFF", bold=True, size=11)
_TITLE_FONT = Font(color="1B4332", bold=True, size=15)
_SECTION_FONT = Font(color="1B4332", bold=True, size=12)
_BOLD_FONT = Font(bold=True, size=10)
_THIN_BORDER = Border(
    left=Side(style="thin", color="CBD5E1"),
    right=Side(style="thin", color="CBD5E1"),
    top=Side(style="thin", color="CBD5E1"),
    bottom=Side(style="thin", color="CBD5E1"),
)


def _auto_fit_columns(ws, max_width: int = 42) -> None:
    for col in ws.columns:
        max_len = 0
        col_letter = get_column_letter(col[0].column)
        for cell in col:
            val_len = len(str(cell.value or ""))
            if val_len > max_len:
                max_len = val_len
        ws.column_dimensions[col_letter].width = min(max(max_len + 4, 12), max_width)


def _write_dataframe_sheet(ws, df: pd.DataFrame, start_row: int = 1) -> None:
    if df.empty:
        ws.cell(row=start_row, column=1, value="No records match the selected filters.")
        return
    headers = list(df.columns)
    for c_idx, col_name in enumerate(headers, start=1):
        cell = ws.cell(row=start_row, column=c_idx, value=str(col_name))
        cell.fill = _HEADER_FILL
        cell.font = _HEADER_FONT
        cell.alignment = Alignment(horizontal="center", vertical="center")
        cell.border = _THIN_BORDER

    for r_offset, row in enumerate(df.itertuples(index=False), start=1):
        r_idx = start_row + r_offset
        for c_idx, val in enumerate(row, start=1):
            clean_val = None if pd.isna(val) else val
            cell = ws.cell(row=r_idx, column=c_idx, value=clean_val)
            cell.border = _THIN_BORDER
            if isinstance(clean_val, float):
                cell.number_format = "#,##0.00"
    _auto_fit_columns(ws)


def generate_excel_report(
    prod_df: pd.DataFrame,
    filters_summary: dict[str, Any],
    sources_df: pd.DataFrame | None = None,
    weather_df: pd.DataFrame | None = None,
    market_df: pd.DataFrame | None = None,
    output_path: Path | None = None,
) -> bytes:
    """Create a multi-sheet styled Excel analytical report and return raw bytes."""
    wb = Workbook()
    ws_summary = wb.active
    ws_summary.title = "Executive_Summary"

    ws_summary["A1"] = "AgriInsight Analytics — Analytical Report"
    ws_summary["A1"].font = _TITLE_FONT
    ws_summary["A2"] = f"Generated On: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}"

    row_cursor = 4
    ws_summary.cell(row=row_cursor, column=1, value="Active Filter Criteria").font = _SECTION_FONT
    row_cursor += 1
    for k, v in filters_summary.items():
        c1 = ws_summary.cell(row=row_cursor, column=1, value=str(k))
        c1.font = _BOLD_FONT
        c1.fill = _SUBHEADER_FILL
        c1.border = _THIN_BORDER
        c2 = ws_summary.cell(row=row_cursor, column=2, value=str(v))
        c2.border = _THIN_BORDER
        row_cursor += 1

    row_cursor += 1
    ws_summary.cell(row=row_cursor, column=1, value="Headline KPIs & Units").font = _SECTION_FONT
    row_cursor += 1
    kpis = compute_production_kpis(prod_df)
    kpi_rows = [
        ("Total Production", kpis["total_production_tonnes"], "Tonnes"),
        ("Total Cultivated Area", kpis["total_area_hectares"], "Hectares"),
        ("Weighted Yield", kpis["weighted_yield_t_ha"], "Tonnes / Hectare"),
        ("Distinct Crops Covered", kpis["distinct_crops"], "Count"),
        ("Distinct States Covered", kpis["distinct_states"], "Count"),
        ("Distinct Districts Covered", kpis["distinct_districts"], "Count"),
        (
            f"Latest YoY Production Change ({kpis['previous_year']} -> {kpis['latest_year']})",
            kpis["yoy_production_pct"],
            "%",
        ),
        ("Filtered Record Count", kpis["record_count"], "Rows"),
    ]
    for c_idx, h in enumerate(("Metric", "Value", "Unit"), start=1):
        cell = ws_summary.cell(row=row_cursor, column=c_idx, value=h)
        cell.fill = _HEADER_FILL
        cell.font = _HEADER_FONT
        cell.border = _THIN_BORDER
    row_cursor += 1
    for metric, val, unit in kpi_rows:
        ws_summary.cell(row=row_cursor, column=1, value=metric).border = _THIN_BORDER
        v_cell = ws_summary.cell(
            row=row_cursor, column=2, value=val if val is not None else "N/A"
        )
        v_cell.border = _THIN_BORDER
        if isinstance(val, (int, float)):
            v_cell.number_format = "#,##0.00"
        ws_summary.cell(row=row_cursor, column=3, value=unit).border = _THIN_BORDER
        row_cursor += 1

    row_cursor += 1
    ws_summary.cell(row=row_cursor, column=1, value="Key Analytical Observations").font = _SECTION_FONT
    row_cursor += 1
    for obs in generate_executive_observations(prod_df, weather_df=weather_df, market_df=market_df):
        ws_summary.cell(row=row_cursor, column=1, value=f"• {obs}")
        row_cursor += 1
    _auto_fit_columns(ws_summary, max_width=70)

    # Breakdown sheets
    ws_state = wb.create_sheet("State_Summary")
    _write_dataframe_sheet(ws_state, summarize_by_state(prod_df))

    ws_crop = wb.create_sheet("Crop_Summary")
    _write_dataframe_sheet(ws_crop, summarize_by_crop(prod_df))

    ws_data = wb.create_sheet("Filtered_Records")
    export_df = prod_df.head(5000).copy()
    _write_dataframe_sheet(ws_data, export_df)

    if market_df is not None and not market_df.empty:
        ws_mkt = wb.create_sheet("Market_Prices")
        _write_dataframe_sheet(ws_mkt, market_df.head(3000))

    ws_meta = wb.create_sheet("Sources_and_Methodology")
    ws_meta["A1"] = "Dataset Provenance & Analytical Caveats"
    ws_meta["A1"].font = _TITLE_FONT
    ws_meta["A3"] = (
        "Note: Yield is computed as Production (Tonnes) / Area (Hectares). "
        "Missing values are preserved as blank/NULL and never silently replaced with 0. "
        "Correlations with rainfall or soil indicators measure association only, not causation."
    )
    if sources_df is not None and not sources_df.empty:
        _write_dataframe_sheet(ws_meta, sources_df, start_row=5)
    _auto_fit_columns(ws_meta, max_width=65)

    buffer = io.BytesIO()
    wb.save(buffer)
    raw_bytes = buffer.getvalue()

    if output_path is not None:
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_bytes(raw_bytes)
    return raw_bytes
