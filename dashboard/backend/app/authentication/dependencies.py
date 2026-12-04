"""FastAPI authentication and role-based authorization dependencies for protected routes."""
import os
from typing import Optional, Set
from fastapi import Depends, Header, HTTPException, status

from app.authentication.jwt_verifier import (
    AuthenticatedClerkUser,
    build_authenticated_user,
    fetch_clerk_user_record,
    verify_clerk_session_token,
)

ADMIN_ROLE_NAMES: Set[str] = {"admin", "ml_admin", "superadmin"}
REVIEWER_ROLE_NAMES: Set[str] = {"admin", "ml_admin", "superadmin", "reviewer", "clinician_reviewer", "radiologist"}


def _parse_csv_env(var_name: str) -> Set[str]:
    raw = os.getenv(var_name, "").strip()
    if not raw:
        return set()
    return {item.strip() for item in raw.split(",") if item.strip()}


def require_authenticated_user(
    authorization: Optional[str] = Header(default=None, alias="Authorization"),
) -> AuthenticatedClerkUser:
    """
    Validates Bearer Clerk JWT and loads authoritative user record from Clerk Backend API.
    Fails closed (401/503) on missing, invalid, or unconfigured authentication.
    """
    if not authorization or not authorization.lower().startswith("bearer "):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required. Please sign in to continue.",
        )

    token = authorization[7:].strip()
    claims = verify_clerk_session_token(token)
    user_id = claims.get("sub")
    if not user_id:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authenticated token is missing subject claim.",
        )

    user_record = fetch_clerk_user_record(str(user_id))
    return build_authenticated_user(claims, user_record)


def get_optional_authenticated_user(
    authorization: Optional[str] = Header(default=None, alias="Authorization"),
) -> Optional[AuthenticatedClerkUser]:
    """
    Returns AuthenticatedClerkUser if Authorization header is supplied, otherwise None.
    If an Authorization header IS supplied, it must be valid (fails closed with 401).
    """
    if not authorization:
        return None
    return require_authenticated_user(authorization=authorization)


def _get_trusted_server_role(user: AuthenticatedClerkUser) -> str:
    """
    Extracts server-trusted role from Clerk private_metadata or system_role.
    Never trusts self-reported clinical_profile.role or client-supplied headers.
    """
    private_meta = user.raw_user.get("private_metadata") or {}
    public_meta = user.raw_user.get("public_metadata") or {}
    role = private_meta.get("role") or public_meta.get("system_role") or ""
    return str(role).strip().lower()


def is_admin_user(user: AuthenticatedClerkUser) -> bool:
    """Checks whether the verified user has server-assigned administrative privileges."""
    if user.user_id in _parse_csv_env("ADMIN_USER_IDS"):
        return True
    if user.email and user.email_verified and user.email.lower() in {e.lower() for e in _parse_csv_env("ADMIN_EMAILS")}:
        return True
    private_meta = user.raw_user.get("private_metadata") or {}
    if private_meta.get("is_admin") is True:
        return True
    return _get_trusted_server_role(user) in ADMIN_ROLE_NAMES


def is_reviewer_user(user: AuthenticatedClerkUser) -> bool:
    """Checks whether the verified user has server-assigned clinical reviewer or admin privileges."""
    if is_admin_user(user):
        return True
    if user.user_id in _parse_csv_env("REVIEWER_USER_IDS"):
        return True
    if user.email and user.email_verified and user.email.lower() in {e.lower() for e in _parse_csv_env("REVIEWER_EMAILS")}:
        return True
    return _get_trusted_server_role(user) in REVIEWER_ROLE_NAMES


def require_admin_user(
    user: AuthenticatedClerkUser = Depends(require_authenticated_user),
) -> AuthenticatedClerkUser:
    """Requires verified administrative privileges (403 Forbidden otherwise)."""
    if not is_admin_user(user):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Administrator privileges are required for this operation.",
        )
    return user


def require_reviewer_user(
    user: AuthenticatedClerkUser = Depends(require_authenticated_user),
) -> AuthenticatedClerkUser:
    """Requires verified clinical reviewer or administrator privileges (403 Forbidden otherwise)."""
    if not is_reviewer_user(user):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Authorized clinical reviewer or administrator privileges are required.",
        )
    return user
