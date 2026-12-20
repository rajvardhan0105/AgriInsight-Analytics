"""Reusable cleaning and standardization workflows for agricultural datasets."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

import numpy as np
import pandas as pd

from src.ingestion.validation import DATE_COLUMNS, NUMERIC_COLUMNS, REQUIRED_COLUMNS, normalize_column_names

STATE_ALIASES: dict[str, str] = {
    "pb": "Punjab",
    "punjab": "Punjab",
    "hr": "Haryana",
    "haryana": "Haryana",
    "up": "Uttar Pradesh",
    "uttar pradesh": "Uttar Pradesh",
    "mp": "Madhya Pradesh",
    "madhya pradesh": "Madhya Pradesh",
    "mh": "Maharashtra",
    "maharashtra": "Maharashtra",
    "rj": "Rajasthan",
    "rajasthan": "Rajasthan",
    "gj": "Gujarat",
    "gujarat": "Gujarat",
    "wb": "West Bengal",
    "west bengal": "West Bengal",
    "ap": "Andhra Pradesh",
    "andhra pradesh": "Andhra Pradesh",
    "ka": "Karnataka",
    "karnataka": "Karnataka",
    "tn": "Tamil Nadu",
    "tamil nadu": "Tamil Nadu",
    "br": "Bihar",
    "bihar": "Bihar",
    "orissa": "Odisha",
    "odisha": "Odisha",
    "uttaranchal": "Uttarakhand",
    "uttarakhand": "Uttarakhand",
    "pondicherry": "Puducherry",
    "puducherry": "Puducherry",
}

DISTRICT_ALIASES: dict[str, str] = {
    "firozpur": "Ferozepur",
    "ferozpur": "Ferozepur",
    "sri ganganagar": "Sri Ganganagar",
    "ganganagar": "Sri Ganganagar",
    "belgaum": "Belagavi",
    "belagavi": "Belagavi",
    "mysore": "Mysuru",
    "mysuru": "Mysuru",
    "burdwan": "Bardhaman",
    "bardhaman": "Bardhaman",
    "purba bardhaman": "Bardhaman",
    "benares": "Varanasi",
    "varanasi": "Varanasi",
}

CROP_ALIASES: dict[str, str] = {
    "paddy": "Rice",
    "rice": "Rice",
    "wheat": "Wheat",
    "maize": "Maize",
    "corn": "Maize",
    "bajra": "Bajra",
    "pearl millet": "Bajra",
    "gram": "Chickpea (Gram)",
    "chickpea": "Chickpea (Gram)",
    "chickpea (gram)": "Chickpea (Gram)",
    "tur": "Arhar/Tur",
    "arhar": "Arhar/Tur",
    "arhar/tur": "Arhar/Tur",
    "rapeseed & mustard": "Mustard",
    "mustard": "Mustard",
    "soyabean": "Soybean",
    "soybean": "Soybean",
    "groundnut": "Groundnut",
    "cotton": "Cotton",
    "cotton(lint)": "Cotton",
    "sugarcane": "Sugarcane",
    "potato": "Potato",
    "onion": "Onion",
}

CROP_CATEGORY_MAP: dict[str, str] = {
    "Wheat": "Cereal",
    "Rice": "Cereal",
    "Maize": "Cereal",
    "Bajra": "Cereal",
    "Chickpea (Gram)": "Pulse",
    "Arhar/Tur": "Pulse",
    "Mustard": "Oilseed",
    "Soybean": "Oilseed",
    "Groundnut": "Oilseed",
    "Cotton": "Commercial / Fiber",
    "Sugarcane": "Commercial / Sugar",
    "Potato": "Horticulture",
    "Onion": "Horticulture",
}

SEASON_ALIASES: dict[str, str] = {
    "kharif": "Kharif",
    "rabi": "Rabi",
    "zaid": "Zaid",
    "summer": "Zaid",
    "whole year": "Annual",
    "annual": "Annual",
    "autumn": "Kharif",
    "winter": "Rabi",
}


@dataclass
class CleaningSummary:
    """Audit summary of transformations applied during data cleaning."""

    dataset_type: str
    rows_before: int
    rows_after: int
    duplicates_removed: int = 0
    missing_required_dropped: int = 0
    invalid_rows_removed: int = 0
    text_fields_standardized: int = 0
    units_converted: list[str] = field(default_factory=list)
    yield_values_derived: int = 0
    missing_values_preserved: dict[str, int] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "dataset_type": self.dataset_type,
            "rows_before": self.rows_before,
            "rows_after": self.rows_after,
            "duplicates_removed": self.duplicates_removed,
            "missing_required_dropped": self.missing_required_dropped,
            "invalid_rows_removed": self.invalid_rows_removed,
            "text_fields_standardized": self.text_fields_standardized,
            "units_converted": self.units_converted,
            "yield_values_derived": self.yield_values_derived,
            "missing_values_preserved": self.missing_values_preserved,
        }


def standardize_label(value: Any, alias_map: dict[str, str]) -> Any:
    """Trim whitespace, collapse inner spaces, and map known aliases while preserving NaN."""
    if value is None or pd.isna(value):
        return np.nan
    cleaned = " ".join(str(value).strip().split())
    if not cleaned:
        return np.nan
    lowered = cleaned.lower()
    if lowered in alias_map:
        return alias_map[lowered]
    return cleaned.title()


def standardize_date_column(series: pd.Series) -> pd.Series:
    """Parse mixed date formats into ISO YYYY-MM-DD strings, leaving invalid dates as None."""
    parsed = pd.to_datetime(series, errors="coerce", format="mixed", dayfirst=True)
    return parsed.dt.strftime("%Y-%m-%d").where(parsed.notna(), None)


def _standardize_units(df: pd.DataFrame, dataset_type: str) -> tuple[pd.DataFrame, list[str]]:
    out = df.copy()
    notes: list[str] = []
    if dataset_type == "production":
        if "area_unit" in out.columns and "area_hectares" in out.columns:
            mask_acres = out["area_unit"].astype(str).str.lower().str.contains("acre", na=False)
            if mask_acres.any():
                out.loc[mask_acres, "area_hectares"] = (
                    pd.to_numeric(out.loc[mask_acres, "area_hectares"], errors="coerce") * 0.404686
                )
                out.loc[mask_acres, "area_unit"] = "hectares"
                notes.append("Converted acres to hectares (* 0.404686)")
        if "production_unit" in out.columns and "production_tonnes" in out.columns:
            mask_q = out["production_unit"].astype(str).str.lower().str.contains("quintal", na=False)
            if mask_q.any():
                out.loc[mask_q, "production_tonnes"] = (
                    pd.to_numeric(out.loc[mask_q, "production_tonnes"], errors="coerce") / 10.0
                )
                out.loc[mask_q, "production_unit"] = "tonnes"
                notes.append("Converted quintals to tonnes (/ 10)")
    elif dataset_type == "weather":
        if "rainfall_unit" in out.columns and "rainfall_mm" in out.columns:
            mask_cm = out["rainfall_unit"].astype(str).str.lower().str.strip() == "cm"
            if mask_cm.any():
                out.loc[mask_cm, "rainfall_mm"] = (
                    pd.to_numeric(out.loc[mask_cm, "rainfall_mm"], errors="coerce") * 10.0
                )
                out.loc[mask_cm, "rainfall_unit"] = "mm"
                notes.append("Converted rainfall cm to mm (* 10)")
    elif dataset_type == "market_prices":
        if "price_unit" in out.columns:
            mask_kg = out["price_unit"].astype(str).str.lower().str.contains("/kg|per kg", na=False)
            if mask_kg.any():
                for col in ("min_price", "max_price", "modal_price"):
                    if col in out.columns:
                        out.loc[mask_kg, col] = (
                            pd.to_numeric(out.loc[mask_kg, col], errors="coerce") * 100.0
                        )
                out.loc[mask_kg, "price_unit"] = "INR/Quintal"
                notes.append("Converted INR/kg prices to INR/Quintal (* 100)")
        else:
            out["price_unit"] = "INR/Quintal"
    elif dataset_type == "soil" and "nutrient_unit" not in out.columns:
        out["nutrient_unit"] = "kg/ha"

    return out, notes


def clean_dataset(
    df: pd.DataFrame,
    dataset_type: str,
    drop_duplicates: bool = True,
    standardize_names: bool = True,
    convert_units: bool = True,
    drop_missing_required: bool = True,
    drop_invalid_values: bool = True,
) -> tuple[pd.DataFrame, CleaningSummary]:
    """Clean and standardize an agricultural dataset without silently zeroing missing data."""
    if dataset_type not in REQUIRED_COLUMNS:
        raise ValueError(f"Unsupported dataset_type '{dataset_type}'.")

    out = normalize_column_names(df, dataset_type=dataset_type)
    rows_before = int(len(out))
    text_changes = 0

    if standardize_names:
        if "state_name" in out.columns:
            before = out["state_name"].astype(str)
            out["state_name"] = out["state_name"].apply(lambda v: standardize_label(v, STATE_ALIASES))
            text_changes += int((before != out["state_name"].astype(str)).sum())
        if "district_name" in out.columns:
            before = out["district_name"].astype(str)
            out["district_name"] = out["district_name"].apply(
                lambda v: standardize_label(v, DISTRICT_ALIASES)
            )
            text_changes += int((before != out["district_name"].astype(str)).sum())
        if "crop_name" in out.columns:
            before = out["crop_name"].astype(str)
            out["crop_name"] = out["crop_name"].apply(lambda v: standardize_label(v, CROP_ALIASES))
            text_changes += int((before != out["crop_name"].astype(str)).sum())
            if "crop_category" not in out.columns:
                out["crop_category"] = out["crop_name"].map(CROP_CATEGORY_MAP).fillna("Other")
            else:
                out["crop_category"] = out["crop_category"].fillna(
                    out["crop_name"].map(CROP_CATEGORY_MAP)
                ).fillna("Other")
        if "season" in out.columns:
            out["season"] = out["season"].apply(lambda v: standardize_label(v, SEASON_ALIASES))
        if "market_name" in out.columns:
            out["market_name"] = out["market_name"].apply(lambda v: standardize_label(v, {}))

    for col in NUMERIC_COLUMNS[dataset_type]:
        if col in out.columns:
            out[col] = pd.to_numeric(out[col], errors="coerce")

    for col in DATE_COLUMNS[dataset_type]:
        if col in out.columns:
            out[col] = standardize_date_column(out[col])

    if dataset_type == "weather" and "observation_date" in out.columns:
        derived_year = pd.to_datetime(out["observation_date"], errors="coerce").dt.year
        if "year" not in out.columns:
            out["year"] = derived_year
        else:
            out["year"] = out["year"].fillna(derived_year)

    units_notes: list[str] = []
    if convert_units:
        out, units_notes = _standardize_units(out, dataset_type)

    duplicates_removed = 0
    if drop_duplicates:
        before_dedup = len(out)
        out = out.drop_duplicates().reset_index(drop=True)
        duplicates_removed = int(before_dedup - len(out))

    missing_required_dropped = 0
    if drop_missing_required:
        req_cols = [c for c in REQUIRED_COLUMNS[dataset_type] if c in out.columns]
        before_req = len(out)
        out = out.dropna(subset=req_cols).reset_index(drop=True)
        missing_required_dropped = int(before_req - len(out))

    invalid_removed = 0
    if drop_invalid_values:
        before_inv = len(out)
        valid_mask = pd.Series(True, index=out.index)
        if dataset_type == "production":
            valid_mask &= out["area_hectares"].ge(0) & out["production_tonnes"].ge(0)
            valid_mask &= out["year"].between(1950, 2035)
            out["year"] = out["year"].astype("Int64")
        elif dataset_type == "weather":
            valid_mask &= out["rainfall_mm"].ge(0)
            if "temperature_c" in out.columns:
                valid_mask &= out["temperature_c"].isna() | out["temperature_c"].between(-25, 60)
            if "year" in out.columns:
                out["year"] = out["year"].astype("Int64")
        elif dataset_type == "soil":
            valid_mask &= out["soil_ph"].between(0, 14)
            for col in ("nitrogen_value", "phosphorus_value", "potassium_value"):
                if col in out.columns:
                    valid_mask &= out[col].isna() | out[col].ge(0)
        elif dataset_type == "market_prices":
            valid_mask &= (
                out["min_price"].ge(0) & out["max_price"].ge(0) & out["modal_price"].ge(0)
            )
            valid_mask &= out["min_price"] <= out["max_price"]
            if "arrivals" in out.columns:
                valid_mask &= out["arrivals"].isna() | out["arrivals"].ge(0)
        out = out[valid_mask].reset_index(drop=True)
        invalid_removed = int(before_inv - len(out))

    yield_derived = 0
    if dataset_type == "production":
        if "yield_value" not in out.columns:
            out["yield_value"] = np.nan
        derive_mask = (
            out["yield_value"].isna()
            & out["area_hectares"].notna()
            & out["production_tonnes"].notna()
            & (out["area_hectares"] > 0)
        )
        if derive_mask.any():
            out.loc[derive_mask, "yield_value"] = (
                out.loc[derive_mask, "production_tonnes"] / out.loc[derive_mask, "area_hectares"]
            ).round(4)
            yield_derived = int(derive_mask.sum())

    missing_preserved = {
        str(c): int(out[c].isna().sum())
        for c in out.columns
        if int(out[c].isna().sum()) > 0
    }

    summary = CleaningSummary(
        dataset_type=dataset_type,
        rows_before=rows_before,
        rows_after=int(len(out)),
        duplicates_removed=duplicates_removed,
        missing_required_dropped=missing_required_dropped,
        invalid_rows_removed=invalid_removed,
        text_fields_standardized=text_changes,
        units_converted=units_notes,
        yield_values_derived=yield_derived,
        missing_values_preserved=missing_preserved,
    )
    return out, summary
