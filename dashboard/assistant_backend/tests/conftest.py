"""Pytest configuration: loads isolated synthetic test fixtures for tests only."""

from pathlib import Path
import pytest

from app.api.v1 import routes as v1_routes
from app.core.config import Settings

FIXTURES_DIR = Path(__file__).resolve().parent / "fixtures" / "synthetic_reports"


@pytest.fixture(autouse=True, scope="session")
def load_isolated_test_fixtures():
    """Point the test ReportService to isolated test fixtures (never used in production)."""
    v1_routes._report_service.reports_dir = FIXTURES_DIR
    v1_routes._report_service.reload()
    yield
    v1_routes._report_service.reports_dir = None
    v1_routes._report_service.reload()


@pytest.fixture(autouse=True)
def reset_rate_limiter_per_test():
    """Reset in-memory rate-limit buckets between tests so high-volume suites don't hit 429."""
    v1_routes._rate_limiter._buckets.clear()
    yield


def make_test_settings(**kwargs) -> Settings:
    """Create Settings pre-wired to isolated test fixtures."""
    kwargs.setdefault("synthetic_reports_dir", FIXTURES_DIR)
    return Settings(**kwargs)
