"""Shared Streamlit page chrome, authentication sidebar, RBAC guards, and UI cards."""

from __future__ import annotations

import html
from pathlib import Path

import streamlit as st

from config import LOGO_PATH, SETTINGS, STYLES_PATH
from src.auth.authentication import AuthenticatedUser, can_access_page
from src.database.repository import authenticate_user
from src.database.seed import ensure_seeded_database


def _ensure_db_initialized() -> None:
    if not st.session_state.get("_db_initialized", False):
        ensure_seeded_database()
        st.session_state["_db_initialized"] = True


def _inject_custom_css() -> None:
    if STYLES_PATH.exists():
        css = STYLES_PATH.read_text(encoding="utf-8")
        st.markdown(f"<style>{css}</style>", unsafe_allow_html=True)


def get_current_user() -> AuthenticatedUser | None:
    """Return the signed-in AuthenticatedUser stored in Streamlit session state."""
    return st.session_state.get("current_user")


def render_sidebar_auth() -> AuthenticatedUser | None:
    """Render sidebar branding and sign-in/sign-out controls."""
    with st.sidebar:
        if LOGO_PATH.exists():
            col_l, col_r = st.columns([1, 3])
            with col_l:
                st.image(str(LOGO_PATH), width=54)
            with col_r:
                st.markdown(f"**{SETTINGS.app_title}**")
                st.caption("Agricultural Analytics")
        else:
            st.markdown(f"### {SETTINGS.app_title}")

        st.divider()
        user = get_current_user()
        if user is not None:
            st.markdown(f"**Signed in as:** `{user.username}`")
            st.markdown(f"**Role:** `{user.role}`")
            if st.button("Sign Out", width="stretch", key="sidebar_sign_out"):
                st.session_state.pop("current_user", None)
                st.rerun()
        else:
            st.markdown("#### User Sign-In")
            with st.form("sidebar_login_form", clear_on_submit=False):
                uname = st.text_input("Username", placeholder="admin / analyst / viewer")
                pw = st.text_input("Password", type="password", placeholder="Enter password")
                submitted = st.form_submit_button("Sign In", width="stretch")
            if submitted:
                authed = authenticate_user(uname, pw)
                if authed is not None:
                    st.session_state["current_user"] = authed
                    st.rerun()
                else:
                    st.error("Invalid username or password.")

            if st.button("Demo Viewer Access", width="stretch", key="demo_viewer_btn"):
                authed = authenticate_user("viewer", "Viewer@123")
                if authed is not None:
                    st.session_state["current_user"] = authed
                    st.rerun()
        st.divider()
        st.caption("Academic Prototype | Python, SQL, Streamlit & Plotly")
    return get_current_user()


def setup_page(page_title: str, page_key: str | None = None) -> AuthenticatedUser | None:
    """Configure page settings, load CSS, initialize DB, and enforce page-level RBAC."""
    st.set_page_config(
        page_title=f"{page_title} | {SETTINGS.app_title}",
        page_icon="🌾",
        layout="wide",
        initial_sidebar_state="expanded",
    )
    _ensure_db_initialized()
    _inject_custom_css()
    user = render_sidebar_auth()

    if page_key is not None:
        if user is None:
            st.warning(
                "Please sign in from the left sidebar (or use **Demo Viewer Access**) "
                "to view this analytical module."
            )
            st.stop()
        if not can_access_page(user.role, page_key):
            st.error(
                f"Access Denied: Your current role (**{user.role}**) does not have permission "
                f"to access `{page_key}`. Please sign in with an authorized account."
            )
            st.stop()
    return user


def render_hero(title: str, subtitle: str, badge_text: str | None = None) -> None:
    """Render a branded deep-green hero header banner."""
    badge_html = (
        f'<div style="margin-top:0.55rem;"><span class="agri-badge">{html.escape(badge_text)}</span></div>'
        if badge_text
        else ""
    )
    st.markdown(
        f"""
        <div class="agri-hero">
            <h2>{html.escape(title)}</h2>
            <p class="agri-hero-subtitle">{html.escape(subtitle)}</p>
            {badge_html}
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_kpi_card(label: str, value: str, note: str = "") -> None:
    """Render a styled KPI metric card."""
    st.markdown(
        f"""
        <div class="agri-kpi-card">
            <div class="agri-kpi-label">{html.escape(label)}</div>
            <div class="agri-kpi-value">{html.escape(value)}</div>
            <div class="agri-kpi-note">{html.escape(note)}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_caveat_box(message: str) -> None:
    """Render an amber analytical caveat / limitation notice."""
    st.markdown(
        f'<div class="agri-caveat-box">{html.escape(message)}</div>',
        unsafe_allow_html=True,
    )


def render_info_box(message: str) -> None:
    """Render a soft-green analytical observation or coverage summary box."""
    st.markdown(
        f'<div class="agri-info-box">{html.escape(message)}</div>',
        unsafe_allow_html=True,
    )


def render_footer(coverage_note: str = "") -> None:
    """Render consistent bottom provenance and methodology footer."""
    note = coverage_note or "AgriInsight Analytics — Historical Regional Analysis Prototype"
    st.markdown(
        f"""
        <div class="agri-footer">
            <span>{html.escape(note)}</span>
            <span>Missing values preserved as NULL (never zero-imputed) | Correlation != Causation</span>
        </div>
        """,
        unsafe_allow_html=True,
    )
