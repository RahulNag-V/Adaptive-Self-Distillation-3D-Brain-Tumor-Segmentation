"""Authentication & case-level authorization with Clerk JWT and dev-only synthetic adapter."""

from typing import Optional
import jwt
from jwt import PyJWKClient
from fastapi import Header, HTTPException, status
from pydantic import BaseModel

from app.core.config import Settings, get_settings

DEV_SYNTHETIC_USERS = {
    "dev_user_1": {"role": "patient", "label": "Synthetic Patient 1"},
    "dev_user_2": {"role": "patient", "label": "Synthetic Patient 2"},
    "dev_clinician_1": {"role": "researcher", "label": "Synthetic Researcher"},
}


class UserContext(BaseModel):
    """Authenticated or guest caller identity."""

    user_id: str
    role: str
    is_authenticated: bool
    auth_provider: str
    raw_token: Optional[str] = None


def _verify_clerk_jwt(token: str, settings: Settings) -> UserContext:
    """Verify a Clerk-issued JWT using JWKS."""
    if not settings.clerk_jwks_url:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Authentication provider is not configured.",
        )
    try:
        jwks_client = PyJWKClient(settings.clerk_jwks_url)
        signing_key = jwks_client.get_signing_key_from_jwt(token)
        decode_kwargs = {
            "algorithms": ["RS256"],
            "options": {
                "require": ["exp", "iat", "iss", "sub"],
                "verify_signature": True,
                "verify_exp": True,
                "verify_nbf": True,
                "verify_iss": bool(settings.clerk_issuer_url),
                "verify_aud": bool(settings.clerk_audience),
            },
            "leeway": 5,
        }
        if settings.clerk_audience:
            decode_kwargs["audience"] = settings.clerk_audience
        if settings.clerk_issuer_url:
            decode_kwargs["issuer"] = settings.clerk_issuer_url

        payload = jwt.decode(token, signing_key.key, **decode_kwargs)
        azp = payload.get("azp")
        if azp and settings.clerk_authorized_parties:
            allowed_azp = {p.strip().rstrip("/") for p in settings.clerk_authorized_parties.split(",") if p.strip()}
            if allowed_azp and str(azp).strip().rstrip("/") not in allowed_azp:
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail="Session token authorized party is not permitted.",
                )
        sub = payload.get("sub")
        if not sub:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid authentication token.",
            )
        return UserContext(
            user_id=str(sub),
            role=str(payload.get("role", "authenticated_user")),
            is_authenticated=True,
            auth_provider="clerk_jwt",
            raw_token=token,
        )
    except HTTPException:
        raise
    except Exception:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication token verification failed.",
        )


async def get_current_user(
    authorization: Optional[str] = Header(default=None),
    x_dev_user_id: Optional[str] = Header(default=None),
) -> UserContext:
    """Resolve caller identity: Clerk JWT in production, optional synthetic adapter in dev, or guest."""
    settings = get_settings()

    # 1. Production / Clerk Bearer JWT
    if authorization and authorization.startswith("Bearer "):
        token = authorization.removeprefix("Bearer ").strip()
        if token.startswith("dev:"):
            if settings.app_env == "production" or not settings.enable_dev_auth_adapter:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Development authentication adapter is disabled.",
                )
            dev_id = token.removeprefix("dev:").strip()
            if dev_id not in DEV_SYNTHETIC_USERS:
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail="Unknown synthetic development user.",
                )
            return UserContext(
                user_id=dev_id,
                role=DEV_SYNTHETIC_USERS[dev_id]["role"],
                is_authenticated=True,
                auth_provider="dev_synthetic_adapter",
            )
        return _verify_clerk_jwt(token, settings)

    # 2. Optional X-Dev-User-Id header (strictly dev-only)
    if x_dev_user_id:
        if settings.app_env == "production" or not settings.enable_dev_auth_adapter:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Development authentication adapter is disabled.",
            )
        dev_id = x_dev_user_id.strip()
        if dev_id not in DEV_SYNTHETIC_USERS:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Unknown synthetic development user.",
            )
        return UserContext(
            user_id=dev_id,
            role=DEV_SYNTHETIC_USERS[dev_id]["role"],
            is_authenticated=True,
            auth_provider="dev_synthetic_adapter",
        )

    # 3. Default unauthenticated guest access
    return UserContext(
        user_id="guest",
        role="guest",
        is_authenticated=False,
        auth_provider="guest",
    )
