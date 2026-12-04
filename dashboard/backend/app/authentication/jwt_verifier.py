"""
Official Clerk JWT session verification using JWKS + RS256 signature validation.
Follows https://clerk.com/docs/guides/sessions/manual-jwt-verification
"""
from dataclasses import dataclass
from functools import lru_cache
from typing import Any, Dict, Optional
import httpx
import jwt
from jwt import PyJWKClient, InvalidTokenError
from fastapi import HTTPException, status

from app.authentication.config import (
    get_clerk_api_base,
    get_clerk_authorized_parties,
    get_clerk_jwks_url,
    get_clerk_jwt_issuer,
    get_clerk_secret_key,
    is_clerk_configured,
)


@dataclass(frozen=True)
class AuthenticatedClerkUser:
    user_id: str
    session_id: Optional[str]
    email: Optional[str]
    email_verified: bool
    full_name: str
    image_url: Optional[str]
    raw_user: Dict[str, Any]


@lru_cache(maxsize=4)
def _get_jwk_client(jwks_url: str) -> PyJWKClient:
    return PyJWKClient(jwks_url, cache_keys=True, lifespan=300)


def verify_clerk_session_token(token: str) -> Dict[str, Any]:
    """
    Verifies a Clerk session JWT (signature via JWKS, exp, nbf, iss, and azp).
    Fails closed when Clerk configuration is missing or token is invalid.
    """
    if not is_clerk_configured():
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Authentication service is not configured on the backend.",
        )

    if not token or not token.strip():
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing authentication token.",
        )

    issuer = get_clerk_jwt_issuer()
    jwks_url = get_clerk_jwks_url()
    authorized_parties = get_clerk_authorized_parties()

    try:
        jwk_client = _get_jwk_client(jwks_url)
        signing_key = jwk_client.get_signing_key_from_jwt(token)
        claims = jwt.decode(
            token,
            signing_key.key,
            algorithms=["RS256"],
            issuer=issuer,
            options={
                "require": ["exp", "iat", "iss", "sub"],
                "verify_signature": True,
                "verify_exp": True,
                "verify_nbf": True,
                "verify_iss": True,
                "verify_aud": False,
            },
            leeway=5,
        )
    except InvalidTokenError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=f"Invalid or expired session token: {exc}",
        ) from exc
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Unable to verify session token.",
        ) from exc

    azp = claims.get("azp")
    if azp:
        azp_norm = str(azp).strip().rstrip("/")
        if azp_norm not in authorized_parties:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Session token authorized party (azp) is not permitted.",
            )

    return claims


def fetch_clerk_user_record(user_id: str) -> Dict[str, Any]:
    """Fetches authoritative user record from Clerk Backend API using CLERK_SECRET_KEY."""
    secret_key = get_clerk_secret_key()
    if not secret_key:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Clerk backend secret key is not configured.",
        )

    url = f"{get_clerk_api_base()}/users/{user_id}"
    try:
        resp = httpx.get(
            url,
            headers={
                "Authorization": f"Bearer {secret_key}",
                "Content-Type": "application/json",
            },
            timeout=10.0,
        )
    except httpx.HTTPError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Unable to reach Clerk user directory.",
        ) from exc

    if resp.status_code == 404:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authenticated user account not found.",
        )
    if resp.status_code >= 400:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Clerk user verification failed.",
        )
    return resp.json()


def build_authenticated_user(claims: Dict[str, Any], user_record: Dict[str, Any]) -> AuthenticatedClerkUser:
    user_id = str(claims.get("sub") or user_record.get("id") or "")
    primary_email_id = user_record.get("primary_email_address_id")
    email = None
    email_verified = False

    for email_obj in user_record.get("email_addresses") or []:
        if not primary_email_id or email_obj.get("id") == primary_email_id:
            email = email_obj.get("email_address")
            verification = email_obj.get("verification") or {}
            email_verified = verification.get("status") == "verified"
            if email_obj.get("id") == primary_email_id:
                break

    first = (user_record.get("first_name") or "").strip()
    last = (user_record.get("last_name") or "").strip()
    full_name = " ".join(part for part in [first, last] if part).strip()
    if not full_name:
        full_name = (user_record.get("username") or email or "Authenticated User").strip()

    return AuthenticatedClerkUser(
        user_id=user_id,
        session_id=claims.get("sid"),
        email=email,
        email_verified=email_verified,
        full_name=full_name,
        image_url=user_record.get("image_url"),
        raw_user=user_record,
    )
