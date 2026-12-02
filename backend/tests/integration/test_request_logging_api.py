from __future__ import annotations

import json
import logging
from uuid import UUID

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.core.log_config import HANDLER_NAME, JsonFormatter
from app.db.session import get_db
from app.main import app, create_app
from app.middleware.request_logging import REQUEST_ID_HEADER, UNMATCHED_PATH, request_logging_middleware

FAKE_PATIENT_ID = "0f0e0d0c-1111-4222-8333-444455556666"
FAKE_PATIENT_NAME = "Zzfake Testpatient"
FAKE_PASSWORD = "Fake-Password-For-Tests-1"
FAKE_TOKEN = "fake.bearer.token-value"


@pytest.fixture()
def request_logs(caplog: pytest.LogCaptureFixture):
    """Formatted JSON lines emitted by the request logger during the test."""
    caplog.set_level(logging.INFO, logger="app.request")
    formatter = JsonFormatter()

    def lines() -> list[dict]:
        return [json.loads(formatter.format(record)) for record in caplog.records if record.name == "app.request"]

    def raw() -> str:
        return "\n".join(formatter.format(record) for record in caplog.records)

    lines.raw = raw  # type: ignore[attr-defined]
    return lines


@pytest.fixture()
def fake_db():
    app.dependency_overrides[get_db] = lambda: object()
    yield
    app.dependency_overrides.clear()


def test_app_configures_a_handler_so_request_logs_are_not_dropped() -> None:
    root = logging.getLogger()
    saved_handlers, saved_level = list(root.handlers), root.level
    try:
        create_app()

        assert any(handler.get_name() == HANDLER_NAME for handler in root.handlers)
        assert logging.getLogger("app.request").isEnabledFor(logging.INFO)
    finally:
        root.handlers[:] = saved_handlers
        root.setLevel(saved_level)


def test_request_log_has_timestamp_id_method_route_status_and_duration(request_logs) -> None:
    response = TestClient(app).get("/api/v1/health", headers={REQUEST_ID_HEADER: "pilot-req-001"})

    [entry] = request_logs()
    assert entry["timestamp"]
    assert entry["request_id"] == "pilot-req-001" == response.headers[REQUEST_ID_HEADER]
    assert entry["http_method"] == "GET"
    assert entry["http_path"] == "/api/v1/health"
    assert entry["http_status"] == 200
    assert isinstance(entry["duration_ms"], float)


def test_request_log_uses_route_template_not_path_values_or_query(request_logs, fake_db) -> None:
    TestClient(app).get(
        f"/api/v1/patients/{FAKE_PATIENT_ID.upper()}",
        params={"search": FAKE_PATIENT_NAME},
        headers={"Authorization": f"Bearer {FAKE_TOKEN}"},
    )

    [entry] = request_logs()
    assert entry["http_path"] == "/api/v1/patients/{patient_id}"
    raw = request_logs.raw()
    assert FAKE_PATIENT_ID not in raw.lower()
    assert "Zzfake" not in raw
    assert FAKE_TOKEN not in raw


def test_unmatched_paths_are_not_logged_verbatim(request_logs) -> None:
    TestClient(app).get(f"/api/v1/lookup/{FAKE_PATIENT_NAME}")

    [entry] = request_logs()
    assert entry["http_path"] == UNMATCHED_PATH
    assert entry["http_status"] == 404
    assert "Zzfake" not in request_logs.raw()


def test_login_password_and_session_cookie_are_not_logged(request_logs, fake_db, monkeypatch) -> None:
    from app.api.v1.endpoints import auth as auth_endpoint

    monkeypatch.setattr(auth_endpoint, "check_login_rate_limit", lambda *args: None)
    monkeypatch.setattr(auth_endpoint, "authenticate_user", lambda *args, **kwargs: None)
    monkeypatch.setattr(auth_endpoint, "record_failed_login", lambda *args: None)
    monkeypatch.setattr(auth_endpoint, "record_audit_log", lambda *args, **kwargs: None)
    monkeypatch.setattr(auth_endpoint, "record_login_failure", lambda *args, **kwargs: None)
    client = TestClient(app)
    client.cookies.set("hms_session", FAKE_TOKEN)

    response = client.post(
        "/api/v1/auth/login",
        data={"username": "fake.user@example.com", "password": FAKE_PASSWORD},
    )

    assert response.status_code == 401
    [entry] = request_logs()
    assert entry["http_path"] == "/api/v1/auth/login"
    raw = request_logs.raw()
    assert FAKE_PASSWORD not in raw
    assert FAKE_TOKEN not in raw
    assert "fake.user@example.com" not in raw


def test_json_request_body_is_not_logged(request_logs, fake_db) -> None:
    TestClient(app).post(
        "/api/v1/patients",
        json={"first_name": "Zzfake", "last_name": "Testpatient", "national_id": "FAKE-000-111"},
    )

    [entry] = request_logs()
    assert entry["http_path"] == "/api/v1/patients"
    raw = request_logs.raw()
    assert "Zzfake" not in raw
    assert "FAKE-000-111" not in raw


@pytest.mark.parametrize("request_id", [FAKE_PATIENT_NAME, "line\r\nbreak", "x" * 129])
def test_unsafe_client_request_ids_are_replaced(request_logs, request_id: str) -> None:
    response = TestClient(app).get("/api/v1/health", headers={REQUEST_ID_HEADER: request_id})

    [entry] = request_logs()
    UUID(entry["request_id"])
    assert response.headers[REQUEST_ID_HEADER] == entry["request_id"]


def test_failed_request_logs_error_type_without_exception_message(request_logs) -> None:
    failing_app = FastAPI()
    failing_app.middleware("http")(request_logging_middleware)

    @failing_app.get("/boom/{patient_id}")
    def boom(patient_id: str) -> None:
        raise RuntimeError(f"insert failed for patient {FAKE_PATIENT_NAME}")

    response = TestClient(failing_app, raise_server_exceptions=False).get(f"/boom/{FAKE_PATIENT_ID}")

    assert response.status_code == 500
    [entry] = request_logs()
    assert entry["message"] == "request_failed"
    assert entry["http_status"] == 500
    assert entry["http_path"] == "/boom/{patient_id}"
    assert entry["error_type"] == "builtins.RuntimeError"
    raw = request_logs.raw()
    assert "Zzfake" not in raw
    assert FAKE_PATIENT_ID not in raw
