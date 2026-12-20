"""Soil pH, nutrient profiles, and coverage indicator analytics."""

from __future__ import annotations

import pandas as pd

from src.preprocessing.transformations import classify_soil_ph


def soil_coverage_summary(soil_df: pd.DataFrame, all_regions_count: int) -> dict:
    """Summarize geographic and temporal coverage of soil sampling records."""
    if soil_df.empty:
        return {
            "samples_count": 0,
            "states_covered": 0,
            "districts_covered": 0,
            "total_known_districts": int(all_regions_count),
            "district_coverage_pct": 0.0,
            "missing_nitrogen_count": 0,
        }

    districts_covered = int(soil_df[["state_name", "district_name"]].drop_duplicates().shape[0])
    cov_pct = (
        round((districts_covered / all_regions_count) * 100.0, 1)
        if all_regions_count > 0
        else 0.0
    )
    return {
        "samples_count": int(len(soil_df)),
        "states_covered": int(soil_df["state_name"].nunique()),
        "districts_covered": districts_covered,
        "total_known_districts": int(all_regions_count),
        "district_coverage_pct": cov_pct,
        "missing_nitrogen_count": int(soil_df["nitrogen_value"].isna().sum()),
    }


def soil_ph_distribution(soil_df: pd.DataFrame) -> pd.DataFrame:
    """Count soil samples across Acidic, Neutral, and Alkaline bands."""
    if soil_df.empty:
        return pd.DataFrame()
    out = soil_df.copy()
    out["ph_category"] = out["soil_ph"].apply(classify_soil_ph)
    return (
        out.groupby("ph_category", as_index=False)
        .agg(sample_count=("soil_ph", "count"), mean_ph=("soil_ph", "mean"))
        .sort_values("sample_count", ascending=False)
    )


def regional_nutrient_summary(soil_df: pd.DataFrame) -> pd.DataFrame:
    """Compute regional averages for soil pH and N-P-K (kg/ha) using valid non-null values."""
    if soil_df.empty:
        return pd.DataFrame()
    return (
        soil_df.groupby("state_name", as_index=False)
        .agg(
            districts_sampled=("district_name", "nunique"),
            samples=("soil_ph", "count"),
            mean_ph=("soil_ph", "mean"),
            mean_nitrogen=("nitrogen_value", "mean"),
            mean_phosphorus=("phosphorus_value", "mean"),
            mean_potassium=("potassium_value", "mean"),
        )
        .round(2)
        .sort_values("state_name")
    )


def _classify_npk_band(value: float, low_max: float, med_max: float) -> str:
    if value < low_max:
        return "Low"
    if value <= med_max:
        return "Medium"
    return "High"


def classify_nutrient_adequacy(soil_df: pd.DataFrame) -> pd.DataFrame:
    """Classify valid non-null N-P-K readings into ICAR-style Low/Medium/High reference bands."""
    if soil_df.empty:
        return pd.DataFrame()
    thresholds = {
        "Nitrogen (N)": ("nitrogen_value", 280.0, 560.0),
        "Phosphorus (P)": ("phosphorus_value", 10.0, 25.0),
        "Potassium (K)": ("potassium_value", 110.0, 280.0),
    }
    rows: list[dict] = []
    for label, (col, low_cut, med_cut) in thresholds.items():
        if col not in soil_df.columns:
            continue
        valid = pd.to_numeric(soil_df[col], errors="coerce").dropna()
        total = int(len(valid))
        if total == 0:
            continue
        bands = valid.apply(lambda v: _classify_npk_band(float(v), low_cut, med_cut))
        counts = bands.value_counts()
        for band_name in ("Low", "Medium", "High"):
            cnt = int(counts.get(band_name, 0))
            rows.append(
                {
                    "nutrient": label,
                    "adequacy_band": band_name,
                    "sample_count": cnt,
                    "share_pct": round((cnt / total) * 100.0, 1),
                }
            )
    return pd.DataFrame(rows)
