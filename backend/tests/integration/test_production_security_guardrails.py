from __future__ import annotations

import asyncio

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app import main as main_module
from app.core.config import Settings


VALID_TEST_FIELD_ENCRYPTION_KEY = "MDAwMDAwMDAwMDAwMDAwMDAwMDAwMDAwMDAwMDAwMDA="


def _production_settings(**overrides) -> Settings:
    values = {
        "ENVIRONMENT": "production",
        "SECRET_KEY": "production-secret-with-enough-entropy",
        "FIELD_ENCRYPTION_KEY": VALID_TEST_FIELD_ENCRYPTION_KEY,
        "SESSION_COOKIE_SECURE": True,
        "BACKEND_CORS_ORIGINS": "https://app.example.test",
        "BACKEND_ALLOWED_HOSTS": "api.example.test",
    }
    values.update(overrides)
    return Settings(**values)


def _app_for(settings: Settings, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr(main_module, "settings", settings)
    return main_module.create_app()


def _client_for(app, *, host: str = "api.example.test") -> TestClient:
    return TestClient(app, base_url=f"https://{host}")


async def _raw_asgi_request(app, *, headers: list[tuple[bytes, bytes]], path: str = "/api/v1/health"):
    messages = []
    receive_messages = [{"type": "http.request", "body": b"", "more_body": False}]

    async def receive():
        if receive_messages:
            return receive_messages.pop(0)
        return {"type": "http.disconnect"}

    async def send(message):
        messages.append(message)

    await app(
        {
            "type": "http",
            "asgi": {"version": "3.0"},
            "http_version": "1.1",
            "method": "POST",
            "scheme": "http",
            "path": path,
            "raw_path": path.encode("ascii", errors="ignore"),
            "query_string": b"",
            "headers": headers,
            "client": ("127.0.0.1", 50000),
            "server": ("testserver", 80),
        },
        receive,
        send,
    )
    return messages


def _raw_status(messages) -> int:
    return next(message["status"] for message in messages if message["type"] == "http.response.start")


def test_local_docs_and_cors_defaults_remain_available(monkeypatch: pytest.MonkeyPatch) -> None:
    app = _app_for(Settings(ENVIRONMENT="local"), monkeypatch)
    client = TestClient(app)

    docs_response = client.get("/docs")
    openapi_response = client.get("/api/v1/openapi.json")
    cors_response = client.options(
        "/api/v1/auth/login",
        headers={
            "Origin": "http://localhost:3000",
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "content-type,x-csrf-token,x-hospital-id",
        },
    )

    assert docs_response.status_code == 200
    assert openapi_response.status_code == 200
    assert cors_response.status_code == 200
    assert cors_response.headers["access-control-allow-origin"] == "http://localhost:3000"
    assert "Strict-Transport-Security" not in client.get("/api/v1/health").headers


def test_security_headers_are_set_without_local_hsts(monkeypatch: pytest.MonkeyPatch) -> None:
    app = _app_for(Settings(ENVIRONMENT="local"), monkeypatch)

    response = TestClient(app).get("/api/v1/health")

    assert response.headers["X-Content-Type-Options"] == "nosniff"
    assert response.headers["Referrer-Policy"] == "strict-origin-when-cross-origin"
    assert response.headers["X-Frame-Options"] == "DENY"
    assert "Strict-Transport-Security" not in response.headers


def test_production_disables_docs_and_sets_hsts_by_default(monkeypatch: pytest.MonkeyPatch) -> None:
    app = _app_for(_production_settings(), monkeypatch)
    client = _client_for(app)

    health_response = client.get("/api/v1/health")

    assert client.get("/docs").status_code == 404
    assert client.get("/redoc").status_code == 404
    assert client.get("/api/v1/openapi.json").status_code == 404
    assert health_response.headers["Strict-Transport-Security"] == main_module.HSTS_HEADER_VALUE
    assert health_response.headers["X-Content-Type-Options"] == "nosniff"


def test_production_docs_can_be_enabled_explicitly(monkeypatch: pytest.MonkeyPatch) -> None:
    app = _app_for(_production_settings(API_DOCS_ENABLED=True), monkeypatch)
    client = _client_for(app)

    assert client.get("/docs").status_code == 200
    assert client.get("/api/v1/openapi.json").status_code == 200


def test_production_accepts_configured_allowed_host(monkeypatch: pytest.MonkeyPatch) -> None:
    app = _app_for(_production_settings(BACKEND_ALLOWED_HOSTS="api.example.test,admin.example.test"), monkeypatch)

    assert _client_for(app, host="admin.example.test").get("/api/v1/health").status_code == 200


def test_production_rejects_disallowed_host(monkeypatch: pytest.MonkeyPatch) -> None:
    app = _app_for(_production_settings(), monkeypatch)

    response = _client_for(app, host="evil.example.test").get("/api/v1/health")

    assert response.status_code == 400
    assert response.json() == {"detail": "Invalid Host header"}


def test_oversized_content_length_returns_413(monkeypatch: pytest.MonkeyPatch) -> None:
    app = _app_for(Settings(ENVIRONMENT="local", REQUEST_MAX_BODY_BYTES=16, FORM_MAX_BODY_BYTES=16), monkeypatch)

    response = TestClient(app).post(
        "/api/v1/auth/bootstrap-admin",
        content=b'{"payload":"too-large"}',
        headers={"Content-Type": "application/json"},
    )

    assert response.status_code == 413
    assert response.json() == {"detail": "Request body too large"}


def test_form_body_uses_stricter_limit(monkeypatch: pytest.MonkeyPatch) -> None:
    app = _app_for(Settings(ENVIRONMENT="local", REQUEST_MAX_BODY_BYTES=128, FORM_MAX_BODY_BYTES=16), monkeypatch)

    response = TestClient(app).post(
        "/api/v1/auth/login",
        data={"username": "receptionist@example.com", "password": "Password123!"},
    )

    assert response.status_code == 413
    assert response.json() == {"detail": "Request body too large"}


def test_invalid_content_length_returns_400(monkeypatch: pytest.MonkeyPatch) -> None:
    app = _app_for(Settings(ENVIRONMENT="local"), monkeypatch)

    messages = asyncio.run(
        _raw_asgi_request(
            app,
            headers=[(b"host", b"testserver"), (b"content-length", b"not-a-number")],
        )
    )

    assert _raw_status(messages) == 400


def test_malformed_request_target_returns_400(monkeypatch: pytest.MonkeyPatch) -> None:
    app = _app_for(Settings(ENVIRONMENT="local"), monkeypatch)

    messages = asyncio.run(_raw_asgi_request(app, headers=[(b"host", b"testserver")], path="api/v1/health"))

    assert _raw_status(messages) == 400


@pytest.mark.parametrize(
    ("overrides", "message"),
    [
        ({"BACKEND_CORS_ORIGINS": "*"}, "wildcard origins"),
        ({"BACKEND_CORS_ORIGINS": "https://*.example.test"}, "wildcard origins"),
        ({"BACKEND_CORS_ORIGINS": "http://app.example.test"}, "must use https in production"),
        ({"BACKEND_CORS_ORIGINS": "https://app.example.test/docs"}, "must not include paths"),
        ({"BACKEND_ALLOWED_HOSTS": ""}, "BACKEND_ALLOWED_HOSTS must be set explicitly"),
        ({"BACKEND_ALLOWED_HOSTS": "*"}, "wildcard hosts"),
        ({"BACKEND_ALLOWED_HOSTS": "https://api.example.test"}, "hostnames or IP literals"),
        ({"BACKEND_ALLOWED_HOSTS": "api.example.test:443"}, "must not include ports"),
        ({"SESSION_COOKIE_SECURE": False}, "SESSION_COOKIE_SECURE must be true in production"),
        ({"AUTH_LOGIN_RATE_LIMIT_BACKEND": "memory"}, "AUTH_LOGIN_RATE_LIMIT_BACKEND=memory"),
        ({"FIELD_ENCRYPTION_KEY": None}, "FIELD_ENCRYPTION_KEY must be set in production"),
        (
            {"FIELD_ENCRYPTION_KEY": "change-this-field-encryption-key-before-production"},
            "FIELD_ENCRYPTION_KEY must be changed in production",
        ),
        ({"FIELD_ENCRYPTION_KEY": "not-a-valid-key"}, "Fernet key"),
        (
            {"SESSION_COOKIE_SECURE": False, "SESSION_COOKIE_SAMESITE": "none"},
            "SESSION_COOKIE_SECURE must be true",
        ),
    ],
)
def test_production_rejects_unsafe_settings(overrides: dict[str, object], message: str) -> None:
    with pytest.raises(ValidationError, match=message):
        _production_settings(**overrides)
