"""
Clerk authentication configuration helpers.
Reads environment variables without exposing secrets or allowing wildcard trusted origins.
"""
import os
from typing import List, Optional


DEFAULT_LOCAL_AUTHORIZED_PARTIES = [
    "http://localhost:3000",
    "http://127.0.0.1:3000",
    "http://localhost:5173",
    "http://127.0.0.1:5173",
]


def get_clerk_secret_key() -> str:
    return os.getenv("CLERK_SECRET_KEY", "").strip()


def get_clerk_jwt_issuer() -> str:
    return os.getenv("CLERK_JWT_ISSUER", "").strip().rstrip("/")


def get_clerk_jwks_url() -> str:
    explicit = os.getenv("CLERK_JWKS_URL", "").strip()
    if explicit:
        return explicit
    issuer = get_clerk_jwt_issuer()
    if issuer:
        return f"{issuer}/.well-known/jwks.json"
    return ""


def get_clerk_authorized_parties() -> List[str]:
    raw = os.getenv("CLERK_AUTHORIZED_PARTIES", "").strip()
    if not raw:
        return list(DEFAULT_LOCAL_AUTHORIZED_PARTIES)
    parties = [p.strip().rstrip("/") for p in raw.split(",") if p.strip() and p.strip() != "*"]
    return parties or list(DEFAULT_LOCAL_AUTHORIZED_PARTIES)


def is_clerk_configured() -> bool:
    return bool(get_clerk_secret_key() and get_clerk_jwt_issuer())


def get_clerk_api_base() -> str:
    return os.getenv("CLERK_API_BASE_URL", "https://api.clerk.com/v1").strip().rstrip("/")


def is_research_dataset_browsing_enabled() -> bool:
    """Returns True only when research dataset browsing is explicitly enabled."""
    return os.getenv("ENABLE_RESEARCH_DATASET_BROWSING", "false").strip().lower() in {"1", "true", "yes"}


def is_demo_cases_enabled() -> bool:
    """Returns True only when demonstration cases are explicitly enabled."""
    return os.getenv("ENABLE_DEMO_CASES", "false").strip().lower() in {"1", "true", "yes"}
