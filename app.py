"""AgriInsight Analytics — Main Streamlit Application Entry Point."""

from __future__ import annotations

import streamlit as st

from config import SETTINGS
from src.database.repository import (
    authenticate_user,
    fetch_table_counts,
    list_data_sources,
)
from src.ui.layout import (
    get_current_user,
    render_caveat_box,
    render_footer,
    render_hero,
    render_info_box,
    render_kpi_card,
    setup_page,
)

setup_page("Home")

render_hero(
    f"{SETTINGS.app_title} — {SETTINGS.app_subtitle}",
    "Unified agricultural data cleaning, relational SQL storage, exploratory analytics, interactive visualization, and PDF/Excel reporting.",
    badge_text=SETTINGS.academic_category,
)

user = get_current_user()
counts = fetch_table_counts()
sources_df = list_data_sources()

c1, c2, c3, c4 = st.columns(4)
with c1:
    render_kpi_card(
        "Crop Production Rows",
        f"{counts['production']:,}",
        f"{counts['crops']} crops across {counts['regions']} districts",
    )
with c2:
    render_kpi_card(
        "Weather Observations",
        f"{counts['weather']:,}",
        "Monthly rainfall (mm) & temp (°C)",
    )
with c3:
    render_kpi_card(
        "Soil Health Records",
        f"{counts['soil']:,}",
        "pH & N-P-K indicators (kg/ha)",
    )
with c4:
    render_kpi_card(
        "Market Price Entries",
        f"{counts['market_prices']:,}",
        "Min, Max, Modal (INR/Quintal)",
    )

st.markdown("---")
left_col, right_col = st.columns([1.25, 1.0])

with left_col:
    st.subheader("System Architecture & Analytical Workflow")
    st.markdown(
        """
        **AgriInsight Analytics** consolidates multi-source agricultural datasets into a normalized
        relational SQL database (`SQLite` / `MySQL`) with strict validation, transparent preprocessing,
        and domain-specific interactive dashboards:

        1. **Ingestion & Validation (`Data Cleaning Studio`)**: Upload `.csv` / `.xlsx` files, inspect schema & missing values, standardize aliases/units, and preserve missing values as `NULL` rather than silently imputing zeros.
        2. **Exploratory & Domain Dashboards**:
           - **Executive Dashboard**: Headline KPIs, YoY shifts, top crops/states, and **Punjab Case Study**.
           - **Crop Production**: Multi-filter trends, seasonal composition, yield movers, heatmap, and India geographic map.
           - **Weather & Rainfall**: Monsoon/seasonal patterns and exploratory rainfall-yield correlations.
           - **Soil Analytics**: Soil pH classification, N-P-K regional comparisons, and coverage indicators.
           - **Market Intelligence**: Mandi price bands, arrivals volume, and volatility comparisons.
        3. **Optional Predictive Analytics**: Chronological holdout yield & mandi price forecasting benchmarked against naive baselines.
        4. **Reports & Administration**: Styled **PDF (`ReportLab`)** and **Excel (`OpenPyXL`)** exports plus role-based user & source governance.
        """
    )
    render_caveat_box(
        "Analytical Positioning: Data cleaning, descriptive statistics, and interactive visualization form the core of this platform. "
        "Correlation metrics do not prove causation, and historical regional analyses do not constitute farm-level prescriptions."
    )

with right_col:
    st.subheader("User Access & Role-Based Authentication")
    if user is not None:
        render_info_box(
            f"Currently signed in as '{user.username}' with role '{user.role}'. "
            "Use the left sidebar navigation to open any authorized module."
        )
    else:
        st.info("Sign in below, use a 1-click demo role, or use the sidebar to unlock dashboards.")
        if SETTINGS.seed_demo_users:
            st.markdown("**1-Click Academic Demo Sign-In**")
            dc1, dc2, dc3 = st.columns(3)
            if dc1.button("Demo Viewer", width="stretch", key="home_demo_viewer"):
                st.session_state["current_user"] = authenticate_user("viewer", "Viewer@123")
                st.rerun()
            if dc2.button("Demo Analyst", width="stretch", key="home_demo_analyst"):
                st.session_state["current_user"] = authenticate_user("analyst", "Analyst@123")
                st.rerun()
            if dc3.button("Demo Admin", width="stretch", key="home_demo_admin"):
                st.session_state["current_user"] = authenticate_user("admin", "Admin@123")
                st.rerun()

        with st.form("home_login_form"):
            u_input = st.text_input("Username", placeholder="admin, analyst, or viewer")
            p_input = st.text_input("Password", type="password")
            if st.form_submit_button("Sign In", width="stretch"):
                authed = authenticate_user(u_input, p_input)
                if authed is not None:
                    st.session_state["current_user"] = authed
                    st.rerun()
                else:
                    st.error("Authentication failed. Check username and password.")

    st.markdown("**Academic Evaluation Accounts (Argon2-Hashed in SQLite)**")
    st.table(
        {
            "Role": ["Administrator", "Analyst", "Viewer"],
            "Username": ["admin", "analyst", "viewer"],
            "Demo Password": ["Admin@123", "Analyst@123", "Viewer@123"],
            "Permissions": [
                "All modules + User/Source Admin & DB maintenance",
                "Dashboards, Explorer, Data Cleaning Upload, ML & Report Generation",
                "Read-only Dashboards, Data Explorer & Published Reports",
            ],
        }
    )

st.subheader("Registered Dataset Provenance")
if not sources_df.empty:
    st.dataframe(sources_df, width="stretch", hide_index=True)

render_footer("AgriInsight Analytics | BCA Final-Year Major Project")
