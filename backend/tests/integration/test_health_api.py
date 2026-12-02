from fastapi.testclient import TestClient

from app.main import app
from app.middleware.request_logging import REQUEST_ID_HEADER


def test_health_check() -> None:
    response = TestClient(app).get("/api/v1/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_request_id_header_is_generated() -> None:
    response = TestClient(app).get("/api/v1/health")

    assert response.status_code == 200
    assert response.headers[REQUEST_ID_HEADER]


def test_request_id_header_is_echoed() -> None:
    request_id = "integration-request-123"
    response = TestClient(app).get("/api/v1/health", headers={REQUEST_ID_HEADER: request_id})

    assert response.status_code == 200
    assert response.headers[REQUEST_ID_HEADER] == request_id
