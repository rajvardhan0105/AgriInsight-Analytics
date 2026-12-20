"""Schema and data quality validation for agricultural datasets."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

import pandas as pd

REQUIRED_COLUMNS: dict[str, tuple[str, ...]] = {
    "production": (
        "state_name",
        "district_name",
        "crop_name",
        "year",
        "season",
        "area_hectares",
        "production_tonnes",
    ),
    "weather": (
        "state_name",
        "district_name",
        "observation_date",
        "rainfall_mm",
    ),
    "soil": (
        "state_name",
        "district_name",
        "sample_date",
        "soil_ph",
    ),
    "market_prices": (
        "crop_name",
        "state_name",
        "district_name",
        "market_name",
        "price_date",
        "min_price",
        "max_price",
        "modal_price",
    ),
}

NUMERIC_COLUMNS: dict[str, tuple[str, ...]] = {
    "production": ("year", "area_hectares", "production_tonnes", "yield_value"),
    "weather": ("year", "rainfall_mm", "temperature_c"),
    "soil": ("soil_ph", "nitrogen_value", "phosphorus_value", "potassium_value"),
    "market_prices": ("min_price", "max_price", "modal_price", "arrivals"),
}

DATE_COLUMNS: dict[str, tuple[str, ...]] = {
    "production": (),
    "weather": ("observation_date",),
    "soil": ("sample_date",),
    "market_prices": ("price_date",),
}

COLUMN_ALIASES: dict[str, str] = {
    "state": "state_name",
    "state_name": "state_name",
    "statename": "state_name",
    "district": "district_name",
    "district_name": "district_name",
    "districtname": "district_name",
    "crop": "crop_name",
    "crop_name": "crop_name",
    "commodity": "crop_name",
    "crop_category": "crop_category",
    "category": "crop_category",
    "crop_year": "year",
    "year": "year",
    "season": "season",
    "area": "area_hectares",
    "area_ha": "area_hectares",
    "area_hectares": "area_hectares",
    "area_unit": "area_unit",
    "production": "production_tonnes",
    "prod_tonnes": "production_tonnes",
    "production_tonnes": "production_tonnes",
    "production_unit": "production_unit",
    "yield": "yield_value",
    "yield_value": "yield_value",
    "yield_tonnes_per_ha": "yield_value",
    "date": "observation_date",
    "obs_date": "observation_date",
    "observation_date": "observation_date",
    "rainfall": "rainfall_mm",
    "rainfall_mm": "rainfall_mm",
    "rainfall_unit": "rainfall_unit",
    "temperature": "temperature_c",
    "temp": "temperature_c",
    "temp_c": "temperature_c",
    "temperature_c": "temperature_c",
    "sample_date": "sample_date",
    "ph": "soil_ph",
    "soil_ph": "soil_ph",
    "n": "nitrogen_value",
    "nitrogen": "nitrogen_value",
    "nitrogen_value": "nitrogen_value",
    "p": "phosphorus_value",
    "phosphorus": "phosphorus_value",
    "phosphorus_value": "phosphorus_value",
    "k": "potassium_value",
    "potassium": "potassium_value",
    "potassium_value": "potassium_value",
    "nutrient_unit": "nutrient_unit",
    "market": "market_name",
    "mandi": "market_name",
    "market_name": "market_name",
    "price_date": "price_date",
    "arrival_date": "price_date",
    "min_price": "min_price",
    "max_price": "max_price",
    "modal_price": "modal_price",
    "price_unit": "price_unit",
    "arrivals": "arrivals",
    "arrival_tonnes": "arrivals",
    "source": "source_name",
    "source_name": "source_name",
}


@dataclass
class ValidationReport:
    """Structured validation outcome for an uploaded dataset."""

    dataset_type: str
    is_valid: bool
    row_count: int
    column_count: int
    missing_columns: list[str] = field(default_factory=list)
    missing_value_counts: dict[str, int] = field(default_factory=dict)
    duplicate_count: int = 0
    invalid_numeric_counts: dict[str, int] = field(default_factory=dict)
    invalid_date_counts: dict[str, int] = field(default_factory=dict)
    domain_rule_violations: dict[str, int] = field(default_factory=dict)
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "dataset_type": self.dataset_type,
            "is_valid": self.is_valid,
            "row_count": self.row_count,
            "column_count": self.column_count,
            "missing_columns": self.missing_columns,
            "missing_value_counts": self.missing_value_counts,
            "duplicate_count": self.duplicate_count,
            "invalid_numeric_counts": self.invalid_numeric_counts,
            "invalid_date_counts": self.invalid_date_counts,
            "domain_rule_violations": self.domain_rule_violations,
            "errors": self.errors,
            "warnings": self.warnings,
        }


def normalize_column_names(df: pd.DataFrame, dataset_type: str | None = None) -> pd.DataFrame:
    """Standardize DataFrame header names using canonical aliases."""
    renamed: dict[str, str] = {}
    for col in df.columns:
        key = (
            str(col)
            .strip()
            .lower()
            .replace("(", "")
            .replace(")", "")
            .replace("/", "_")
            .replace("-", "_")
            .replace(" ", "_")
        )
        while "__" in key:
            key = key.replace("__", "_")
        key = key.strip("_")
        mapped = COLUMN_ALIASES.get(key, key)
        if mapped == "observation_date" and dataset_type == "soil" and key == "date":
            mapped = "sample_date"
        elif mapped == "observation_date" and dataset_type == "market_prices" and key == "date":
            mapped = "price_date"
        renamed[col] = mapped
    out = df.copy()
    out.columns = [renamed[c] for c in df.columns]
    # Remove accidental duplicate columns introduced by aliases by keeping first
    out = out.loc[:, ~out.columns.duplicated()]
    return out


def _parse_dates_series(series: pd.Series) -> pd.Series:
    parsed = pd.to_datetime(series, errors="coerce", format="mixed", dayfirst=True)
    return parsed


def validate_dataset(df: pd.DataFrame, dataset_type: str) -> ValidationReport:
    """Validate uploaded DataFrame structure, types, missing values, duplicates, and domain bounds."""
    if dataset_type not in REQUIRED_COLUMNS:
        return ValidationReport(
            dataset_type=dataset_type,
            is_valid=False,
            row_count=len(df),
            column_count=len(df.columns),
            errors=[f"Unknown dataset type '{dataset_type}'."],
        )

    norm_df = normalize_column_names(df, dataset_type=dataset_type)
    required = REQUIRED_COLUMNS[dataset_type]
    missing_cols = [c for c in required if c not in norm_df.columns]

    errors: list[str] = []
    warnings: list[str] = []

    if missing_cols:
        errors.append(
            f"Missing required columns for '{dataset_type}': {', '.join(missing_cols)}."
        )

    missing_counts = {
        str(col): int(norm_df[col].isna().sum())
        for col in norm_df.columns
        if int(norm_df[col].isna().sum()) > 0
    }
    duplicate_count = int(norm_df.duplicated().sum())
    if duplicate_count > 0:
        warnings.append(f"Detected {duplicate_count} exact duplicate row(s).")

    invalid_numeric_counts: dict[str, int] = {}
    for col in NUMERIC_COLUMNS[dataset_type]:
        if col in norm_df.columns:
            raw_non_null = norm_df[col].notna()
            coerced = pd.to_numeric(norm_df[col], errors="coerce")
            bad_count = int((raw_non_null & coerced.isna()).sum())
            if bad_count > 0:
                invalid_numeric_counts[col] = bad_count
                warnings.append(
                    f"Column '{col}' has {bad_count} non-numeric value(s) that will become NULL/dropped."
                )

    invalid_date_counts: dict[str, int] = {}
    for col in DATE_COLUMNS[dataset_type]:
        if col in norm_df.columns:
            raw_non_null = norm_df[col].notna()
            parsed = _parse_dates_series(norm_df[col])
            bad_count = int((raw_non_null & parsed.isna()).sum())
            if bad_count > 0:
                invalid_date_counts[col] = bad_count
                warnings.append(
                    f"Date column '{col}' has {bad_count} unparseable date value(s)."
                )

    domain_violations: dict[str, int] = {}
    if not missing_cols:
        if dataset_type == "production":
            area = pd.to_numeric(norm_df["area_hectares"], errors="coerce")
            prod = pd.to_numeric(norm_df["production_tonnes"], errors="coerce")
            yr = pd.to_numeric(norm_df["year"], errors="coerce")
            neg_area = int((area < 0).sum())
            neg_prod = int((prod < 0).sum())
            bad_yr = int(((yr < 1950) | (yr > 2035)).sum())
            if neg_area:
                domain_violations["negative_area_hectares"] = neg_area
            if neg_prod:
                domain_violations["negative_production_tonnes"] = neg_prod
            if bad_yr:
                domain_violations["out_of_range_year"] = bad_yr
        elif dataset_type == "weather":
            rain = pd.to_numeric(norm_df["rainfall_mm"], errors="coerce")
            neg_rain = int((rain < 0).sum())
            if neg_rain:
                domain_violations["negative_rainfall_mm"] = neg_rain
            if "temperature_c" in norm_df.columns:
                temp = pd.to_numeric(norm_df["temperature_c"], errors="coerce")
                bad_temp = int(((temp < -25) | (temp > 60)).sum())
                if bad_temp:
                    domain_violations["extreme_temperature_c"] = bad_temp
        elif dataset_type == "soil":
            ph = pd.to_numeric(norm_df["soil_ph"], errors="coerce")
            bad_ph = int(((ph < 0) | (ph > 14)).sum())
            if bad_ph:
                domain_violations["invalid_soil_ph_range"] = bad_ph
            for nutrient in ("nitrogen_value", "phosphorus_value", "potassium_value"):
                if nutrient in norm_df.columns:
                    val = pd.to_numeric(norm_df[nutrient], errors="coerce")
                    neg_n = int((val < 0).sum())
                    if neg_n:
                        domain_violations[f"negative_{nutrient}"] = neg_n
        elif dataset_type == "market_prices":
            pmin = pd.to_numeric(norm_df["min_price"], errors="coerce")
            pmax = pd.to_numeric(norm_df["max_price"], errors="coerce")
            pmodal = pd.to_numeric(norm_df["modal_price"], errors="coerce")
            neg_price = int(((pmin < 0) | (pmax < 0) | (pmodal < 0)).sum())
            inverted = int((pmin > pmax).sum())
            if neg_price:
                domain_violations["negative_prices"] = neg_price
            if inverted:
                domain_violations["min_price_exceeds_max_price"] = inverted

        if domain_violations:
            warnings.append(
                "Domain range anomalies found: "
                + ", ".join(f"{k}={v}" for k, v in domain_violations.items())
            )

    if any(missing_counts.values()):
        warnings.append(
            "Missing values detected (missing values are preserved as NULL, never silently replaced with 0)."
        )

    is_valid = len(errors) == 0
    return ValidationReport(
        dataset_type=dataset_type,
        is_valid=is_valid,
        row_count=int(len(norm_df)),
        column_count=int(len(norm_df.columns)),
        missing_columns=missing_cols,
        missing_value_counts=missing_counts,
        duplicate_count=duplicate_count,
        invalid_numeric_counts=invalid_numeric_counts,
        invalid_date_counts=invalid_date_counts,
        domain_rule_violations=domain_violations,
        errors=errors,
        warnings=warnings,
    )
