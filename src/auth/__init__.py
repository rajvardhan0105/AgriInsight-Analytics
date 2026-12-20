"""Authentication and role-based access control package."""

from src.auth.authentication import (
    PAGE_ACCESS,
    ROLE_PERMISSIONS,
    ROLES,
    AuthorizationError,
    authorize_action,
    can_access_page,
    hash_password,
    verify_password,
)

__all__ = [
    "AuthorizationError",
    "PAGE_ACCESS",
    "ROLE_PERMISSIONS",
    "ROLES",
    "authorize_action",
    "can_access_page",
    "hash_password",
    "verify_password",
]
