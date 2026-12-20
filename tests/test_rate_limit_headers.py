from unittest.mock import AsyncMock

from fastapi.testclient import TestClient

from app.main import app
from app.rate_limiter.service import rate_limit_service

client = TestClient(app)


def test_successful_request_includes_rate_limit_headers(monkeypatch):
    monkeypatch.setattr(
        rate_limit_service,
        "check_request",
        AsyncMock(return_value=(True, 0, 60, 59)),
    )

    response = client.get("/api/products")

    assert response.status_code == 200
    assert response.headers["X-RateLimit-Limit"] == "60"
    assert response.headers["X-RateLimit-Remaining"] == "59"


def test_rejected_request_includes_retry_after(monkeypatch):
    monkeypatch.setattr(
        rate_limit_service,
        "check_request",
        AsyncMock(return_value=(False, 45, 60, 0)),
    )

    response = client.get("/api/products")

    assert response.status_code == 429
    assert response.headers["Retry-After"] == "45"
    assert response.headers["X-RateLimit-Limit"] == "60"
    assert response.headers["X-RateLimit-Remaining"] == "0"


def test_fail_open_response_omits_unknown_remaining(monkeypatch):
    monkeypatch.setattr(
        rate_limit_service,
        "check_request",
        AsyncMock(return_value=(True, 0, 60, None)),
    )

    response = client.get("/api/products")

    assert response.status_code == 200
    assert response.headers["X-RateLimit-Limit"] == "60"
    assert "X-RateLimit-Remaining" not in response.headers
