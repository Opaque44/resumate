"""Tests for the Phase 3 backend foundation and health endpoint."""

from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app


def test_health_endpoint_returns_ok() -> None:
    """GET /api/health returns 200 with a simple status payload and no secrets."""
    app = create_app()
    with TestClient(app) as client:
        response = client.get("/api/health")

    assert response.status_code == 200
    data = response.json()
    assert data == {
        "status": "ok",
        "service": "ResuMate API",
        "environment": "development",
    }
    assert "groq_api_key" not in str(data).lower()


def test_cors_supports_multiple_comma_separated_origins() -> None:
    """CORS_ORIGINS parses comma-separated origins and allows configured origins."""
    settings = Settings(
        cors_origins="https://resumate.vercel.app, http://localhost:5173"
    )
    assert settings.cors_origins == [
        "https://resumate.vercel.app",
        "http://localhost:5173",
    ]

    app = create_app(settings_override=settings)
    with TestClient(app) as client:
        allowed_resp = client.get(
            "/api/health",
            headers={"Origin": "https://resumate.vercel.app"},
        )
        disallowed_resp = client.get(
            "/api/health",
            headers={"Origin": "https://evil.example.com"},
        )

    assert allowed_resp.headers.get("access-control-allow-origin") == "https://resumate.vercel.app"
    assert "access-control-allow-origin" not in disallowed_resp.headers


def test_cors_supports_json_array_format() -> None:
    """CORS_ORIGINS also supports JSON-encoded lists of origins."""
    settings = Settings(
        cors_origins='["http://localhost:5173", "https://app.example.com"]'
    )
    assert settings.cors_origins == [
        "http://localhost:5173",
        "https://app.example.com",
    ]


def test_not_found_returns_consistent_error_payload() -> None:
    """Unknown routes return our standard ErrorResponse structure."""
    app = create_app()
    with TestClient(app) as client:
        response = client.get("/api/does-not-exist")

    assert response.status_code == 404
    assert response.json() == {
        "detail": "Not Found",
        "error_code": "http_404",
    }


def test_health_endpoint_reports_configured_environment_override() -> None:
    """GET /api/health reflects the app's configured runtime environment settings."""
    settings = Settings(app_name="ResuMate API", app_env="production")
    app = create_app(settings_override=settings)
    with TestClient(app) as client:
        response = client.get("/api/health")

    assert response.status_code == 200
    assert response.json() == {
        "status": "ok",
        "service": "ResuMate API",
        "environment": "production",
    }
