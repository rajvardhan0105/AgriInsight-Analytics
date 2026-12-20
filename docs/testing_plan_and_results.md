# Testing Plan, Checklist Mapping & Automated Verification

This testing specification directly addresses every verification item in **Section 13.1** of the AgriInsight Analytics Project Blueprint.

## Test Case Matrix

| ID | Blueprint Checklist Requirement | Automated Test Module / Function | Expected Result |
|---|---|---|---|
| TC-01 | Valid CSV and Excel files upload successfully | `tests/test_validation.py::test_valid_csv_and_excel_upload` | Both `.csv` and `.xlsx` parse cleanly and pass schema validation. |
| TC-02 | Unsupported file formats and missing required columns produce helpful errors | `tests/test_validation.py::test_unsupported_file_format_raises_helpful_error`, `test_missing_required_columns_produces_clear_errors` | `.exe` rejected with `UploadValidationError`; missing columns listed explicitly. |
| TC-03 | Missing values and duplicate records are detected correctly | `tests/test_validation.py::test_detects_missing_values_duplicates_and_domain_anomalies` | Exact duplicates, invalid dates, out-of-range pH, and NULL counts captured. |
| TC-04 | Units and date formats are handled consistently without replacing missing values with 0 | `tests/test_cleaning.py` | Acres→ha, Quintals→t, cm→mm, INR/kg→INR/Quintal, mixed dates→ISO `YYYY-MM-DD`, missing values kept as `NaN`/`NULL`. |
| TC-05 | Database inserts, updates, and queries return expected results | `tests/test_database_and_auth.py::test_database_init_insert_and_query` | Normalized SQLite inserts and joined queries preserve foreign keys & values. |
| TC-06 | KPI calculations match manually verified sample calculations | `tests/test_kpis.py::test_kpis_match_manual_calculations`, `test_yoy_handles_zero_and_missing_safely` | Weighted yield, totals, YoY % (safe zero handling), and Pearson `r` match exact hand calculations. |
| TC-07 | Empty filters and unavailable data do not crash the application | `tests/test_kpis.py::test_empty_dataframes_do_not_crash_kpis_or_charts` | Empty KPI dicts and graceful empty-state Plotly figures returned cleanly. |
| TC-08 | PDF and Excel exports contain selected filters and correct units | `tests/test_reporting.py::test_excel_and_pdf_exports_contain_filters_and_units` | Valid `%PDF-` binary and multi-sheet `.xlsx` workbook embed filters and units. |
| TC-09 | User roles cannot access pages or actions outside their permissions | `tests/test_database_and_auth.py::test_argon2_authentication_and_rbac_enforcement` | Argon2 verification works; `Viewer`/`Analyst` blocked from unauthorized pages & DB writes with `AuthorizationError`. |
| TC-10 | Prediction metrics are calculated on a chronological holdout dataset | `tests/test_predictive.py` | Yield and market models split strictly chronologically and compare MAE/RMSE/R² against baselines. |
