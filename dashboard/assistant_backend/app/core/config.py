"""Application configuration with strict environment and security validation."""

from functools import lru_cache
from pathlib import Path
from typing import List, Optional
from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    """Centralized backend configuration loaded from environment variables."""

    model_config = SettingsConfigDict(
        env_file=str(PROJECT_ROOT / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "Neuro AI Assistant"
    app_version: str = "1.0.0"
    app_env: str = Field(default="development", pattern="^(development|staging|production)$")
    log_level: str = "INFO"

    backend_host: str = "127.0.0.1"
    backend_port: int = 8001
    main_backend_url: str = "http://127.0.0.1:8000"
    cors_origins: str = "http://127.0.0.1:3000,http://localhost:3000,http://127.0.0.1:5173,http://localhost:5173"

    # Auth & Security
    enable_dev_auth_adapter: bool = False
    clerk_issuer_url: str = ""
    clerk_jwks_url: str = ""
    clerk_audience: str = ""
    clerk_authorized_parties: str = "http://localhost:3000,http://127.0.0.1:3000,http://localhost:5173,http://127.0.0.1:5173"
    session_ttl_minutes: int = 30
    rate_limit_requests_per_minute: int = 30
    max_request_size_bytes: int = 16384

    # AI Providers (never exposed in API responses or logs)
    gemini_api_key: str = ""
    gemini_model: str = "gemini-3.8-flash"
    gemini_timeout_seconds: int = 25

    groq_api_key: str = ""
    groq_model: str = "qwen/qwen3.8-27b"
    groq_timeout_seconds: int = 20

    # Privacy controls
    allow_cloud_ai_for_synthetic_reports: bool = True
    allow_cloud_ai_for_real_reports: bool = False

    # RAG & Knowledge Base
    embedding_model_name: str = "sentence-transformers/all-MiniLM-L6-v2"
    rag_top_k: int = 4
    rag_min_score: float = 0.22

    # Paths (synthetic_reports_dir is None in normal runtime; only set in isolated test fixtures)
    knowledge_base_dir: Path = PROJECT_ROOT / "knowledge_base"
    synthetic_reports_dir: Optional[Path] = None
    enable_test_fixtures: bool = False

    @model_validator(mode="after")
    def validate_production_safety(self) -> "Settings":
        """Ensure development-only auth adapter cannot be enabled in production."""
        if self.app_env == "production" and self.enable_dev_auth_adapter:
            raise ValueError(
                "SECURITY VIOLATION: ENABLE_DEV_AUTH_ADAPTER must be false in production."
            )
        if self.app_env == "production" and not self.clerk_jwks_url:
            raise ValueError(
                "CONFIGURATION ERROR: CLERK_JWKS_URL is required in production."
            )
        return self

    @property
    def cors_origin_list(self) -> List[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]


@lru_cache
def get_settings() -> Settings:
    """Return cached Settings instance."""
    return Settings()
