"""Crop production, area, yield, seasonal composition, and growth analytics."""

from __future__ import annotations

import pandas as pd

from src.analytics.kpis import compute_yoy_change


def _add_weighted_yield(grouped: pd.DataFrame) -> pd.DataFrame:
    out = grouped.copy()
    out["weighted_yield_t_ha"] = (
        out["total_production_tonnes"] / out["total_area_hectares"].replace(0, pd.NA)
    ).round(4)
    return out


def summarize_by_crop(df: pd.DataFrame) -> pd.DataFrame:
    """Aggregate area, production, and weighted yield by crop."""
    if df.empty:
        return pd.DataFrame()
    grouped = (
        df.groupby(["crop_name", "crop_category"], as_index=False)
        .agg(
            total_area_hectares=("area_hectares", "sum"),
            total_production_tonnes=("production_tonnes", "sum"),
            records=("production_id", "count") if "production_id" in df.columns else ("year", "count"),
        )
        .sort_values("total_production_tonnes", ascending=False)
    )
    return _add_weighted_yield(grouped)


def summarize_by_state(df: pd.DataFrame) -> pd.DataFrame:
    """Aggregate area, production, and weighted yield by state."""
    if df.empty:
        return pd.DataFrame()
    grouped = (
        df.groupby("state_name", as_index=False)
        .agg(
            total_area_hectares=("area_hectares", "sum"),
            total_production_tonnes=("production_tonnes", "sum"),
            distinct_districts=("district_name", "nunique"),
            distinct_crops=("crop_name", "nunique"),
        )
        .sort_values("total_production_tonnes", ascending=False)
    )
    return _add_weighted_yield(grouped)


def summarize_by_district(df: pd.DataFrame) -> pd.DataFrame:
    """Aggregate area, production, and weighted yield by state and district."""
    if df.empty:
        return pd.DataFrame()
    grouped = (
        df.groupby(["state_name", "district_name"], as_index=False)
        .agg(
            total_area_hectares=("area_hectares", "sum"),
            total_production_tonnes=("production_tonnes", "sum"),
            distinct_crops=("crop_name", "nunique"),
        )
        .sort_values("total_production_tonnes", ascending=False)
    )
    return _add_weighted_yield(grouped)


def annual_production_trend(df: pd.DataFrame) -> pd.DataFrame:
    """Compute annual production, area, weighted yield, and YoY production change."""
    if df.empty:
        return pd.DataFrame()
    trend = (
        df.groupby("year", as_index=False)
        .agg(
            total_area_hectares=("area_hectares", "sum"),
            total_production_tonnes=("production_tonnes", "sum"),
        )
        .sort_values("year")
    )
    trend = _add_weighted_yield(trend)
    yoy_list: list[float | None] = [None]
    prods = trend["total_production_tonnes"].tolist()
    for idx in range(1, len(prods)):
        yoy_list.append(compute_yoy_change(prods[idx], prods[idx - 1]))
    trend["yoy_production_pct"] = yoy_list
    return trend


def seasonal_composition(df: pd.DataFrame) -> pd.DataFrame:
    """Compute seasonal production breakdown per crop."""
    if df.empty:
        return pd.DataFrame()
    grouped = (
        df.groupby(["crop_name", "season"], as_index=False)
        .agg(
            total_area_hectares=("area_hectares", "sum"),
            total_production_tonnes=("production_tonnes", "sum"),
        )
        .sort_values(["total_production_tonnes"], ascending=False)
    )
    return _add_weighted_yield(grouped)


def compute_crop_region_movers(df: pd.DataFrame) -> pd.DataFrame:
    """Compare earliest vs latest year production & yield for each (state, crop) pair."""
    if df.empty or df["year"].nunique() < 2:
        return pd.DataFrame()

    first_yr = int(df["year"].min())
    last_yr = int(df["year"].max())

    agg = (
        df[df["year"].isin([first_yr, last_yr])]
        .groupby(["state_name", "crop_name", "year"], as_index=False)
        .agg(
            area_hectares=("area_hectares", "sum"),
            production_tonnes=("production_tonnes", "sum"),
        )
    )
    agg["yield_t_ha"] = agg["production_tonnes"] / agg["area_hectares"].replace(0, pd.NA)

    early = agg[agg["year"] == first_yr].set_index(["state_name", "crop_name"])
    late = agg[agg["year"] == last_yr].set_index(["state_name", "crop_name"])
    common_idx = early.index.intersection(late.index)

    rows: list[dict] = []
    for state, crop in common_idx:
        p0 = float(early.loc[(state, crop), "production_tonnes"])
        p1 = float(late.loc[(state, crop), "production_tonnes"])
        y0 = early.loc[(state, crop), "yield_t_ha"]
        y1 = late.loc[(state, crop), "yield_t_ha"]
        rows.append(
            {
                "state_name": state,
                "crop_name": crop,
                "start_year": first_yr,
                "end_year": last_yr,
                "start_production_tonnes": round(p0, 2),
                "end_production_tonnes": round(p1, 2),
                "production_change_pct": compute_yoy_change(p1, p0),
                "yield_change_pct": compute_yoy_change(
                    None if pd.isna(y1) else float(y1),
                    None if pd.isna(y0) else float(y0),
                ),
            }
        )
    result = pd.DataFrame(rows)
    if not result.empty:
        result = result.sort_values("production_change_pct", ascending=False)
    return result


def benchmark_state_vs_national(
    df: pd.DataFrame, target_state: str = "Punjab"
) -> pd.DataFrame:
    """Compare weighted crop yield in a benchmark state against the rest of India."""
    if df.empty or "state_name" not in df.columns:
        return pd.DataFrame()
    state_df = df[df["state_name"] == target_state]
    rest_df = df[df["state_name"] != target_state]
    if state_df.empty or rest_df.empty:
        return pd.DataFrame()

    st_agg = state_df.groupby("crop_name", as_index=False).agg(
        state_prod=("production_tonnes", "sum"),
        state_area=("area_hectares", "sum"),
    )
    rest_agg = rest_df.groupby("crop_name", as_index=False).agg(
        rest_prod=("production_tonnes", "sum"),
        rest_area=("area_hectares", "sum"),
    )
    merged = pd.merge(st_agg, rest_agg, on="crop_name", how="inner")
    if merged.empty:
        return pd.DataFrame()

    merged[f"{target_state}_yield_t_ha"] = (
        merged["state_prod"] / merged["state_area"].replace(0, pd.NA)
    ).round(3)
    merged["rest_of_india_yield_t_ha"] = (
        merged["rest_prod"] / merged["rest_area"].replace(0, pd.NA)
    ).round(3)
    merged["yield_diff_pct"] = [
        compute_yoy_change(
            None if pd.isna(s) else float(s),
            None if pd.isna(r) else float(r),
        )
        for s, r in zip(
            merged[f"{target_state}_yield_t_ha"],
            merged["rest_of_india_yield_t_ha"],
        )
    ]
    return merged[
        [
            "crop_name",
            f"{target_state}_yield_t_ha",
            "rest_of_india_yield_t_ha",
            "yield_diff_pct",
        ]
    ].sort_values(f"{target_state}_yield_t_ha", ascending=False).reset_index(drop=True)
