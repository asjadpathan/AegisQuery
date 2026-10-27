"""Test health check and root endpoints."""

from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_root_endpoint():
    """Verify root endpoint returns 200 with service pointers."""
    response = client.get("/")
    assert response.status_code == 200
    data = response.json()
    assert "message" in data
    assert data["docs"] == "/docs"
    assert data["health"] == "/health"


def test_health_check_endpoint():
    """Verify /health endpoint returns valid system status payload and request headers."""
    response = client.get("/health")
    assert response.status_code == 200
    data = response.json()
    assert "status" in data
    assert data["app"] == "AegisQuery"
    assert "database" in data
    assert "llm_provider" in data
    assert "timestamp" in data

    # Verify custom middleware headers
    assert "x-request-id" in response.headers
    assert "x-process-time-ms" in response.headers
