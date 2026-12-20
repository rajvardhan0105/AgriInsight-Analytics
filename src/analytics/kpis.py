"""Core KPI calculations, YoY growth, descriptive statistics, and correlation analysis."""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd
from scipy import stats


def compute_yoy_change(current: float | None, previous: float | None) -> float | None:
    """Calculate percentage year-over-year change safely; returns None when baseline is 0 or missing."""
    if current is None or previous is None or pd.isna(current) or pd.isna(previous):
        return None
    if float(previous) == 0.0:
        return None
    return round(((float(current) - float(previous)) / float(previous)) * 100.0, 2)


def compute_production_kpis(df: pd.DataFrame) -> dict[str, Any]:
    """Calculate standardized headline KPIs from a production DataFrame."""
    if df.empty:
        return {
            "total_production_tonnes": 0.0,
            "total_area_hectares": 0.0,
            "weighted_yield_t_ha": None,
            "mean_record_yield_t_ha": None,
            "distinct_crops": 0,
            "distinct_states": 0,
            "distinct_districts": 0,
            "latest_year": None,
            "previous_year": None,
            "yoy_production_pct": None,
            "yoy_yield_pct": None,
            "record_count": 0,
        }

    total_prod = float(df["production_tonnes"].dropna().sum())
    total_area = float(df["area_hectares"].dropna().sum())
    weighted_yield = round(total_prod / total_area, 4) if total_area > 0 else None

    valid_yields = df["yield_value"].dropna() if "yield_value" in df.columns else pd.Series(dtype=float)
    mean_yield = round(float(valid_yields.mean()), 4) if not valid_yields.empty else None

    years = sorted(df["year"].dropna().astype(int).unique().tolist())
    latest_year = years[-1] if years else None
    prev_year = years[-2] if len(years) >= 2 else None

    yoy_prod = None
    yoy_yld = None
    if latest_year is not None and prev_year is not None:
        cur_df = df[df["year"] == latest_year]
        prv_df = df[df["year"] == prev_year]
        cur_p = float(cur_df["production_tonnes"].dropna().sum())
        prv_p = float(prv_df["production_tonnes"].dropna().sum())
        yoy_prod = compute_yoy_change(cur_p, prv_p)

        cur_a = float(cur_df["area_hectares"].dropna().sum())
        prv_a = float(prv_df["area_hectares"].dropna().sum())
        cur_y = (cur_p / cur_a) if cur_a > 0 else None
        prv_y = (prv_p / prv_a) if prv_a > 0 else None
        yoy_yld = compute_yoy_change(cur_y, prv_y)

    return {
        "total_production_tonnes": round(total_prod, 2),
        "total_area_hectares": round(total_area, 2),
        "weighted_yield_t_ha": weighted_yield,
        "mean_record_yield_t_ha": mean_yield,
        "distinct_crops": int(df["crop_name"].nunique()) if "crop_name" in df.columns else 0,
        "distinct_states": int(df["state_name"].nunique()) if "state_name" in df.columns else 0,
        "distinct_districts": int(df["district_name"].nunique()) if "district_name" in df.columns else 0,
        "latest_year": latest_year,
        "previous_year": prev_year,
        "yoy_production_pct": yoy_prod,
        "yoy_yield_pct": yoy_yld,
        "record_count": int(len(df)),
    }


def compute_descriptive_stats(
    df: pd.DataFrame, numeric_cols: list[str]
) -> pd.DataFrame:
    """Compute descriptive summary table (count, missing, mean, std, min, median, max, IQR)."""
    rows: list[dict[str, Any]] = []
    for col in numeric_cols:
        if col not in df.columns:
            continue
        series = pd.to_numeric(df[col], errors="coerce")
        valid = series.dropna()
        if valid.empty:
            rows.append(
                {
                    "metric": col,
                    "count": 0,
                    "missing": int(series.isna().sum()),
                    "mean": None,
                    "std": None,
                    "min": None,
                    "median": None,
                    "max": None,
                    "iqr": None,
                }
            )
            continue
        q1 = float(valid.quantile(0.25))
        q3 = float(valid.quantile(0.75))
        rows.append(
            {
                "metric": col,
                "count": int(valid.count()),
                "missing": int(series.isna().sum()),
                "mean": round(float(valid.mean()), 4),
                "std": round(float(valid.std(ddof=1)), 4) if len(valid) > 1 else 0.0,
                "min": round(float(valid.min()), 4),
                "median": round(float(valid.median()), 4),
                "max": round(float(valid.max()), 4),
                "iqr": round(q3 - q1, 4),
            }
        )
    return pd.DataFrame(rows)


def compute_correlation(
    df: pd.DataFrame,
    col_x: str,
    col_y: str,
    method: str = "pearson",
) -> dict[str, Any]:
    """Compute Pearson or Spearman correlation with sample size and non-causation note."""
    if df.empty or col_x not in df.columns or col_y not in df.columns:
        return {
            "method": method,
            "r": None,
            "p_value": None,
            "n": 0,
            "interpretation": "Insufficient overlapping columns or records.",
            "note": "Correlation measures statistical association only, not causation.",
        }

    pair = df[[col_x, col_y]].apply(pd.to_numeric, errors="coerce").dropna()
    n = int(len(pair))
    if n < 3 or pair[col_x].nunique() < 2 or pair[col_y].nunique() < 2:
        return {
            "method": method,
            "r": None,
            "p_value": None,
            "n": n,
            "interpretation": "Insufficient variation or fewer than 3 paired observations.",
            "note": "Correlation measures statistical association only, not causation.",
        }

    if method.lower() == "spearman":
        res = stats.spearmanr(pair[col_x], pair[col_y])
        r_val, p_val = float(res.statistic), float(res.pvalue)
    else:
        r_val, p_val = stats.pearsonr(pair[col_x], pair[col_y])
        r_val, p_val = float(r_val), float(p_val)

    abs_r = abs(r_val)
    strength = (
        "strong" if abs_r >= 0.7 else "moderate" if abs_r >= 0.4 else "weak" if abs_r >= 0.2 else "very weak"
    )
    direction = "positive" if r_val >= 0 else "negative"
    return {
        "method": method.lower(),
        "r": round(r_val, 4),
        "p_value": round(p_val, 6),
        "n": n,
        "interpretation": f"{strength.capitalize()} {direction} association (n={n})",
        "note": "Exploratory association only; correlation does not prove causation.",
    }


def generate_executive_observations(
    prod_df: pd.DataFrame,
    weather_df: pd.DataFrame | None = None,
    market_df: pd.DataFrame | None = None,
) -> list[str]:
    """Generate concise, evidence-based text observations directly from filtered data."""
    observations: list[str] = []
    if prod_df.empty:
        return ["No crop production records match the current filter selection."]

    kpis = compute_production_kpis(prod_df)
    observations.append(
        f"Selected production records span {kpis['distinct_states']} state(s) and "
        f"{kpis['distinct_districts']} district(s), totaling "
        f"{kpis['total_production_tonnes']:,.0f} tonnes across "
        f"{kpis['total_area_hectares']:,.0f} hectares "
        f"(weighted yield: {kpis['weighted_yield_t_ha']:.2f} tonnes/ha)."
        if kpis["weighted_yield_t_ha"] is not None
        else f"Selected production records total {kpis['total_production_tonnes']:,.0f} tonnes."
    )

    top_crop = (
        prod_df.groupby("crop_name", as_index=False)["production_tonnes"]
        .sum()
        .sort_values("production_tonnes", ascending=False)
    )
    if not top_crop.empty:
        c_row = top_crop.iloc[0]
        share = (
            (c_row["production_tonnes"] / kpis["total_production_tonnes"]) * 100.0
            if kpis["total_production_tonnes"] > 0
            else 0.0
        )
        observations.append(
            f"Leading crop by volume: {c_row['crop_name']} contributing "
            f"{c_row['production_tonnes']:,.0f} tonnes ({share:.1f}% of selected output)."
        )

    top_state = (
        prod_df.groupby("state_name", as_index=False)["production_tonnes"]
        .sum()
        .sort_values("production_tonnes", ascending=False)
    )
    if not top_state.empty:
        s_row = top_state.iloc[0]
        observations.append(
            f"Highest producing state in current view: {s_row['state_name']} "
            f"({s_row['production_tonnes']:,.0f} tonnes)."
        )

    if kpis["yoy_production_pct"] is not None:
        direction = "increased" if kpis["yoy_production_pct"] >= 0 else "decreased"
        observations.append(
            f"Latest year ({kpis['latest_year']}) total output {direction} by "
            f"{abs(kpis['yoy_production_pct']):.2f}% compared to {kpis['previous_year']}."
        )

    if weather_df is not None and not weather_df.empty:
        annual_rain = weather_df.groupby("year")["rainfall_mm"].sum()
        observations.append(
            f"Aligned weather coverage includes {len(weather_df):,} observations with mean annual "
            f"station-aggregate rainfall of {annual_rain.mean():,.1f} mm across recorded years."
        )

    if market_df is not None and not market_df.empty:
        valid_modal = market_df["modal_price"].dropna()
        if not valid_modal.empty:
            observations.append(
                f"Market intelligence spans {market_df['market_name'].nunique()} mandis with an overall "
                f"unweighted mean modal price of INR {valid_modal.mean():,.2f}/Quintal."
            )

    return observations
