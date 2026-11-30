import os

os.environ.setdefault("APP_ENV", "test")
os.environ.setdefault("APP_VERSION", "0.1.0-test")
os.environ.setdefault("SECRET_KEY", "test-secret-key-at-least-32-characters-long")
os.environ.setdefault(
    "DATABASE_URL",
    "postgresql+psycopg://datapivot:datapivot@localhost:5432/datapivot_test",
)
os.environ.setdefault("REDIS_URL", "redis://localhost:6379/15")
os.environ.setdefault("CORS_ORIGINS", '["http://localhost:5173"]')

import pytest
from fastapi.testclient import TestClient

from app.main import create_app
from app.modules.admin.health import get_checks


@pytest.fixture
def app():
    application = create_app()
    application.dependency_overrides[get_checks] = lambda: {
        "database": lambda: None,
        "redis": lambda: None,
    }
    yield application
    application.dependency_overrides.clear()


@pytest.fixture
def client(app):
    return TestClient(app)
