from fastapi.testclient import TestClient

from app.config import Settings
from app.main import app


def test_health_reports_liveness() -> None:
    response = TestClient(app).get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_missing_secrets_are_reported_without_values(monkeypatch) -> None:
    for name in Settings.model_fields:
        monkeypatch.delenv(name.upper(), raising=False)
    monkeypatch.delenv("DATABASE_URL_UNPOOLED", raising=False)
    settings = Settings(_env_file=None)
    assert "gemini_api_key" in settings.missing_services()
    assert "database_url" in settings.missing_services()


def test_neon_urls_select_psycopg_and_unpooled_migration_connection(monkeypatch) -> None:
    monkeypatch.setenv("DATABASE_URL", "postgresql://test@localhost/db")
    monkeypatch.setenv("DATABASE_URL_UNPOOLED", "postgres://test@localhost/direct")
    monkeypatch.setenv("DATABASE_DIRECT_URL", "")
    settings = Settings(_env_file=None)
    assert settings.database_url == "postgresql+psycopg://test@localhost/db"
    assert settings.database_direct_url == "postgresql+psycopg://test@localhost/direct"
