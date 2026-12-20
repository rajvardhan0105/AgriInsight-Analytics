"""ReportLab PDF analytical report generator with embedded Matplotlib summary charts."""

from __future__ import annotations

import io
from datetime import datetime
from pathlib import Path
from typing import Any

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import Image, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from config import LOGO_PATH
from src.analytics.kpis import compute_production_kpis, generate_executive_observations
from src.analytics.production import (
    annual_production_trend,
    summarize_by_crop,
    summarize_by_state,
)

AGRI_DARK_GREEN = colors.HexColor("#1B4332")
AGRI_MID_GREEN = colors.HexColor("#2D6A4F")
AGRI_MINT = colors.HexColor("#E8F5E9")
SLATE_BORDER = colors.HexColor("#CBD5E1")


def _render_trend_chart_png(prod_df: pd.DataFrame) -> io.BytesIO | None:
    trend = annual_production_trend(prod_df)
    if trend.empty:
        return None
    fig, ax1 = plt.subplots(figsize=(7.2, 2.8), dpi=160)
    ax1.bar(
        trend["year"].astype(str),
        trend["total_production_tonnes"] / 1_000_000.0,
        color="#2D6A4F",
        alpha=0.85,
        label="Production (Million Tonnes)",
    )
    ax1.set_ylabel("Production (Million Tonnes)", color="#1B4332", fontsize=9)
    ax1.tick_params(axis="x", labelsize=8)
    ax1.tick_params(axis="y", labelsize=8)
    ax1.set_title("Annual Production & Weighted Yield Trend", fontsize=10, fontweight="bold", color="#1B4332")

    ax2 = ax1.twinx()
    ax2.plot(
        trend["year"].astype(str),
        trend["weighted_yield_t_ha"],
        color="#D97706",
        marker="o",
        linewidth=2.0,
        label="Yield (Tonnes/Ha)",
    )
    ax2.set_ylabel("Weighted Yield (Tonnes/Ha)", color="#B45309", fontsize=9)
    ax2.tick_params(axis="y", labelsize=8)
    fig.tight_layout()

    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=160)
    plt.close(fig)
    buf.seek(0)
    return buf


def _render_top_states_chart_png(prod_df: pd.DataFrame) -> io.BytesIO | None:
    state_df = summarize_by_state(prod_df).head(8)
    if state_df.empty:
        return None
    state_df = state_df.sort_values("total_production_tonnes", ascending=True)
    fig, ax = plt.subplots(figsize=(7.2, 2.8), dpi=160)
    ax.barh(
        state_df["state_name"],
        state_df["total_production_tonnes"] / 1_000_000.0,
        color="#1B4332",
    )
    ax.set_xlabel("Total Production (Million Tonnes)", fontsize=9)
    ax.set_title("Top Producing States (Filtered Selection)", fontsize=10, fontweight="bold", color="#1B4332")
    ax.tick_params(axis="both", labelsize=8)
    fig.tight_layout()

    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=160)
    plt.close(fig)
    buf.seek(0)
    return buf


def generate_pdf_report(
    prod_df: pd.DataFrame,
    filters_summary: dict[str, Any],
    sources_df: pd.DataFrame | None = None,
    weather_df: pd.DataFrame | None = None,
    market_df: pd.DataFrame | None = None,
    output_path: Path | None = None,
) -> bytes:
    """Generate a formatted A4 PDF analytical summary with KPIs, tables, charts, and sources."""
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        leftMargin=1.6 * cm,
        rightMargin=1.6 * cm,
        topMargin=1.4 * cm,
        bottomMargin=1.4 * cm,
        title="AgriInsight Analytics Report",
    )
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "AgriTitle",
        parent=styles["Heading1"],
        fontSize=17,
        textColor=AGRI_DARK_GREEN,
        spaceAfter=4,
    )
    heading_style = ParagraphStyle(
        "AgriHeading",
        parent=styles["Heading2"],
        fontSize=12,
        textColor=AGRI_DARK_GREEN,
        spaceBefore=10,
        spaceAfter=4,
    )
    body_style = ParagraphStyle(
        "AgriBody",
        parent=styles["Normal"],
        fontSize=9.2,
        leading=13,
        textColor=colors.HexColor("#1E293B"),
    )

    elements: list[Any] = []

    # Header with optional brand logo
    if LOGO_PATH.exists():
        logo = Image(str(LOGO_PATH), width=1.4 * cm, height=1.4 * cm)
        header_tbl = Table(
            [
                [
                    logo,
                    Paragraph(
                        "<b>AgriInsight Analytics</b><br/>"
                        "<font size='9' color='#475569'>Agricultural Data Analytics &amp; "
                        "Crop Productivity Intelligence Summary</font>",
                        title_style,
                    ),
                ]
            ],
            colWidths=[1.7 * cm, 15.8 * cm],
        )
        header_tbl.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "MIDDLE")]))
        elements.append(header_tbl)
    else:
        elements.append(Paragraph("AgriInsight Analytics — Analytical Summary Report", title_style))

    elements.append(
        Paragraph(
            f"Generated on: {datetime.now().strftime('%Y-%m-%d %H:%M')} | "
            f"Units: Area (Hectares), Production (Tonnes), Yield (Tonnes/Ha)",
            body_style,
        )
    )
    elements.append(Spacer(1, 8))

    # Filter Summary Table
    elements.append(Paragraph("1. Active Filter Criteria", heading_style))
    filter_rows = [["Filter", "Applied Selection"]] + [
        [str(k), str(v)] for k, v in filters_summary.items()
    ]
    f_tbl = Table(filter_rows, colWidths=[5.0 * cm, 12.5 * cm])
    f_tbl.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), AGRI_DARK_GREEN),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 8.5),
                ("GRID", (0, 0), (-1, -1), 0.5, SLATE_BORDER),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, AGRI_MINT]),
            ]
        )
    )
    elements.append(f_tbl)

    # Headline KPIs
    elements.append(Paragraph("2. Headline Performance Indicators (KPIs)", heading_style))
    kpis = compute_production_kpis(prod_df)
    kpi_rows = [
        ["Metric", "Value", "Unit"],
        ["Total Production", f"{kpis['total_production_tonnes']:,.2f}", "Tonnes"],
        ["Total Cultivated Area", f"{kpis['total_area_hectares']:,.2f}", "Hectares"],
        [
            "Weighted Yield",
            f"{kpis['weighted_yield_t_ha']:.3f}" if kpis["weighted_yield_t_ha"] is not None else "N/A",
            "Tonnes / Ha",
        ],
        [
            f"YoY Production Change ({kpis['previous_year']} -> {kpis['latest_year']})",
            f"{kpis['yoy_production_pct']:+.2f}%" if kpis["yoy_production_pct"] is not None else "N/A",
            "Percent",
        ],
        [
            "Geographic & Crop Scope",
            f"{kpis['distinct_states']} states, {kpis['distinct_districts']} districts, {kpis['distinct_crops']} crops",
            "Count",
        ],
    ]
    k_tbl = Table(kpi_rows, colWidths=[7.5 * cm, 6.5 * cm, 3.5 * cm])
    k_tbl.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), AGRI_MID_GREEN),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 8.5),
                ("GRID", (0, 0), (-1, -1), 0.5, SLATE_BORDER),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F8FAF7")]),
            ]
        )
    )
    elements.append(k_tbl)

    # Key observations
    elements.append(Paragraph("3. Key Data-Derived Observations", heading_style))
    for obs in generate_executive_observations(prod_df, weather_df=weather_df, market_df=market_df):
        elements.append(Paragraph(f"• {obs}", body_style))

    # Visual charts
    trend_png = _render_trend_chart_png(prod_df)
    states_png = _render_top_states_chart_png(prod_df)
    if trend_png or states_png:
        elements.append(Paragraph("4. Visual Analytics Summary", heading_style))
        if trend_png:
            elements.append(Image(trend_png, width=16.8 * cm, height=6.5 * cm))
            elements.append(Spacer(1, 6))
        if states_png:
            elements.append(Image(states_png, width=16.8 * cm, height=6.5 * cm))

    # Top crops table
    crop_summary = summarize_by_crop(prod_df).head(8)
    if not crop_summary.empty:
        elements.append(Paragraph("5. Top Crops Breakdown", heading_style))
        c_rows = [["Crop", "Category", "Area (Ha)", "Production (Tonnes)", "Yield (t/ha)"]]
        for r in crop_summary.itertuples(index=False):
            c_rows.append(
                [
                    str(r.crop_name),
                    str(r.crop_category),
                    f"{r.total_area_hectares:,.0f}",
                    f"{r.total_production_tonnes:,.0f}",
                    f"{r.weighted_yield_t_ha:.2f}" if pd.notna(r.weighted_yield_t_ha) else "N/A",
                ]
            )
        c_tbl = Table(c_rows, colWidths=[3.5 * cm, 3.8 * cm, 3.4 * cm, 4.0 * cm, 2.8 * cm])
        c_tbl.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), AGRI_DARK_GREEN),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, -1), 8.2),
                    ("GRID", (0, 0), (-1, -1), 0.5, SLATE_BORDER),
                    ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, AGRI_MINT]),
                ]
            )
        )
        elements.append(c_tbl)

    # Sources & Methodology
    elements.append(Paragraph("6. Dataset Sources, Retrieval Dates & Methodology Notes", heading_style))
    if sources_df is not None and not sources_df.empty:
        s_rows = [["Dataset Source", "Retrieval Date", "Reference URL / Notes"]]
        for r in sources_df.itertuples(index=False):
            s_rows.append(
                [
                    Paragraph(str(r.source_name), body_style),
                    str(r.retrieval_date or "N/A"),
                    Paragraph(str(r.source_url or r.licence_notes or ""), body_style),
                ]
            )
        s_tbl = Table(s_rows, colWidths=[5.5 * cm, 3.0 * cm, 9.0 * cm])
        s_tbl.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), AGRI_MID_GREEN),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, -1), 8.0),
                    ("GRID", (0, 0), (-1, -1), 0.5, SLATE_BORDER),
                ]
            )
        )
        elements.append(s_tbl)
        elements.append(Spacer(1, 6))

    elements.append(
        Paragraph(
            "<b>Limitations &amp; Interpretation Caveat:</b> This report summarizes historical regional "
            "records for academic &amp; analytical decision support. It is not intended as farm-level "
            "agronomic prescription. Missing records remain NULL and are never replaced with zeros.",
            body_style,
        )
    )

    doc.build(elements)
    raw_bytes = buffer.getvalue()
    if output_path is not None:
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_bytes(raw_bytes)
    return raw_bytes
