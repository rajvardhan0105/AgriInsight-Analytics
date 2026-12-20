"""Password hashing and server-side role-based access control (RBAC)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerifyMismatchError

_PASSWORD_HASHER = PasswordHasher()

ROLES: tuple[str, ...] = ("Administrator", "Analyst", "Viewer")

ROLE_PERMISSIONS: dict[str, set[str]] = {
    "Viewer": {
        "view_dashboards",
        "explore_data",
        "download_filtered_csv",
        "view_published_reports",
    },
    "Analyst": {
        "view_dashboards",
        "explore_data",
        "download_filtered_csv",
        "view_published_reports",
        "upload_dataset",
        "clean_and_save_dataset",
        "run_predictive_models",
        "generate_reports",
    },
    "Administrator": {
        "view_dashboards",
        "explore_data",
        "download_filtered_csv",
        "view_published_reports",
        "upload_dataset",
        "clean_and_save_dataset",
        "run_predictive_models",
        "generate_reports",
        "manage_users",
        "manage_data_sources",
        "view_admin_logs",
        "reset_database",
    },
}

PAGE_ACCESS: dict[str, set[str]] = {
    "1_Executive_Dashboard": {"Administrator", "Analyst", "Viewer"},
    "2_Data_Explorer": {"Administrator", "Analyst", "Viewer"},
    "3_Data_Cleaning": {"Administrator", "Analyst"},
    "4_Crop_Production": {"Administrator", "Analyst", "Viewer"},
    "5_Weather_Rainfall": {"Administrator", "Analyst", "Viewer"},
    "6_Soil_Analytics": {"Administrator", "Analyst", "Viewer"},
    "7_Market_Intelligence": {"Administrator", "Analyst", "Viewer"},
    "8_Predictive_Analytics": {"Administrator", "Analyst"},
    "9_Reports": {"Administrator", "Analyst", "Viewer"},
    "10_Admin": {"Administrator"},
}


class AuthorizationError(PermissionError):
    """Raised when a user role attempts an unauthorized action or page."""


@dataclass(frozen=True)
class AuthenticatedUser:
    """Authenticated session user representation."""

    user_id: int
    username: str
    email: str
    role: str


def hash_password(plain_password: str) -> str:
    """Hash a plaintext password using Argon2id."""
    if not plain_password or len(plain_password) < 6:
        raise ValueError("Password must be at least 6 characters long.")
    return _PASSWORD_HASHER.hash(plain_password)


def verify_password(plain_password: str, password_hash: str) -> bool:
    """Verify a plaintext password against a stored Argon2 hash."""
    if not plain_password or not password_hash:
        return False
    try:
        return _PASSWORD_HASHER.verify(password_hash, plain_password)
    except (VerifyMismatchError, InvalidHashError):
        return False


def has_permission(role: str | None, action: str) -> bool:
    """Check whether the given role holds a permission string."""
    if not role or role not in ROLE_PERMISSIONS:
        return False
    return action in ROLE_PERMISSIONS[role]


def authorize_action(role: str | None, action: str) -> None:
    """Enforce server-side authorization; raises AuthorizationError if denied."""
    if not has_permission(role, action):
        raise AuthorizationError(
            f"Role '{role or 'Anonymous'}' is not authorized to perform '{action}'."
        )


def can_access_page(role: str | None, page_key: str) -> bool:
    """Return True if the role is permitted to access the given page key."""
    if not role:
        return False
    allowed_roles: Iterable[str] = PAGE_ACCESS.get(page_key, set())
    return role in allowed_roles
