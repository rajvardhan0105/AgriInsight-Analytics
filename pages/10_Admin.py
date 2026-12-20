"""Page 10: Administrator Console — users, roles, data sources, logs, and DB maintenance."""

from __future__ import annotations

from datetime import date

import streamlit as st

from data.generate_sample_data import build_and_seed_all
from src.auth.authentication import ROLES
from src.database.repository import (
    create_user,
    fetch_table_counts,
    list_analysis_history,
    list_data_sources,
    list_upload_history,
    list_users,
    reset_user_password,
    update_user_role,
    upsert_data_source,
)
from src.ui.layout import (
    render_caveat_box,
    render_footer,
    render_hero,
    setup_page,
)

user = setup_page("Admin Console", page_key="10_Admin")

render_hero(
    "Administration & Governance Console",
    "Manage RBAC accounts, register dataset provenance, audit upload/analysis logs, and maintain the database.",
    badge_text=f"Administrator Access ({user.username})",
)

tab_users, tab_sources, tab_logs, tab_db = st.tabs(
    ["Users & Roles", "Data Sources", "Upload & Analysis Logs", "Database Maintenance"]
)

with tab_users:
    st.subheader("Registered Accounts")
    users_df = list_users(actor_role=user.role)
    st.dataframe(users_df, width="stretch", hide_index=True)

    c1, c2 = st.columns(2)
    with c1:
        st.markdown("#### Create New Account")
        with st.form("admin_create_user"):
            new_u = st.text_input("Username")
            new_e = st.text_input("Email")
            new_p = st.text_input("Password (min 6 chars)", type="password")
            new_r = st.selectbox("Role", options=list(ROLES), index=2)
            if st.form_submit_button("Create User", type="primary"):
                try:
                    uid = create_user(user.role, new_u, new_e, new_p, new_r)
                    st.success(f"Created user `{new_u}` (ID {uid}) with Argon2 password hash.")
                    st.rerun()
                except Exception as exc:
                    st.error(f"Could not create user: {exc}")

    with c2:
        st.markdown("#### Update Role or Reset Password")
        if not users_df.empty:
            selected_uid = st.selectbox(
                "Select User",
                options=users_df["user_id"].tolist(),
                format_func=lambda uid: f"{users_df.loc[users_df['user_id'] == uid, 'username'].iloc[0]} (ID {uid})",
            )
            upd_role = st.selectbox("New Role", options=list(ROLES), key="upd_role_sel")
            if st.button("Update User Role"):
                update_user_role(user.role, int(selected_uid), upd_role)
                st.success("Role updated.")
                st.rerun()

            new_pw = st.text_input("New Password", type="password", key="reset_pw_input")
            if st.button("Reset Password"):
                try:
                    reset_user_password(user.role, int(selected_uid), new_pw)
                    st.success("Password hash updated securely.")
                except Exception as exc:
                    st.error(f"Error: {exc}")

with tab_sources:
    st.subheader("Dataset Source Registry")
    st.dataframe(list_data_sources(), width="stretch", hide_index=True)

    st.markdown("#### Add or Update Data Source Metadata")
    with st.form("admin_upsert_source"):
        s_name = st.text_input("Source Name")
        s_url = st.text_input("Source URL")
        s_date = st.date_input("Retrieval Date", value=date.today())
        s_notes = st.text_area("Licence & Attribution Notes")
        if st.form_submit_button("Save Data Source", type="primary"):
            if not s_name.strip():
                st.error("Source name is required.")
            else:
                upsert_data_source(
                    user.role, s_name, s_url, s_date.strftime("%Y-%m-%d"), s_notes
                )
                st.success(f"Saved source metadata for `{s_name}`.")
                st.rerun()

with tab_logs:
    st.subheader("Upload History Audit Trail")
    st.dataframe(list_upload_history(), width="stretch", hide_index=True)
    st.subheader("Report & Predictive Analysis Audit Log")
    st.dataframe(list_analysis_history(), width="stretch", hide_index=True)

with tab_db:
    st.subheader("SQLite Table Record Counts")
    counts = fetch_table_counts()
    st.json(counts)

    render_caveat_box(
        "Danger Zone: Re-seeding resets the local SQLite database back to the curated benchmark datasets "
        "(removing custom user uploads and custom accounts)."
    )
    if st.button("Rebuild & Re-Seed Default Benchmark Database"):
        new_counts = build_and_seed_all()
        st.success(f"Database rebuilt cleanly: {new_counts}")
        st.rerun()

render_footer("Administrator Governance Console")
