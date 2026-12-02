from __future__ import annotations

import io
import json
import logging
import secrets
import sys
from datetime import datetime

import pytest

from app.core.log_config import HANDLER_NAME, JsonFormatter, configure_logging


def _record(message: str = "request_completed", **extra: object) -> logging.LogRecord:
    record = logging.LogRecord("app.request", logging.INFO, __file__, 1, message, None, None)
    for key, value in extra.items():
        setattr(record, key, value)
    return record


@pytest.fixture()
def restore_logging():
    root = logging.getLogger()
    saved_handlers = list(root.handlers)
    saved_level = root.level
    watched = ("uvicorn", "uvicorn.error", "uvicorn.access", "httpx", "httpcore")
    saved = {}
    for name in watched:
        logger = logging.getLogger(name)
        saved[name] = (logger.handlers[:], logger.propagate, logger.disabled, logger.level)
    yield
    root.handlers[:] = saved_handlers
    root.setLevel(saved_level)
    for name, (handlers, propagate, disabled, level) in saved.items():
        logger = logging.getLogger(name)
        logger.handlers[:] = handlers
        logger.propagate = propagate
        logger.disabled = disabled
        logger.setLevel(level)


def test_formatter_writes_timestamp_level_and_request_fields() -> None:
    line = JsonFormatter().format(
        _record(
            request_id="req-1",
            http_method="GET",
            http_path="/api/v1/patients/{patient_id}",
            http_status=200,
            duration_ms=1.5,
        )
    )

    payload = json.loads(line)
    assert datetime.fromisoformat(payload["timestamp"]).tzinfo is not None
    assert payload["level"] == "INFO"
    assert payload["message"] == "request_completed"
    assert payload["request_id"] == "req-1"
    assert payload["http_method"] == "GET"
    assert payload["http_path"] == "/api/v1/patients/{patient_id}"
    assert payload["http_status"] == 200
    assert payload["duration_ms"] == 1.5


def test_formatter_drops_extras_outside_the_allowlist() -> None:
    # Generated at runtime so no password-like literal is committed.
    fake_password = secrets.token_urlsafe(16)

    line = JsonFormatter().format(_record(request_id="req-1", body="Jane Doe", password=fake_password))

    assert "Jane Doe" not in line
    assert fake_password not in line
    assert set(json.loads(line)) == {"timestamp", "level", "logger", "message", "request_id"}


def test_formatter_keeps_exception_type_but_not_its_message() -> None:
    try:
        raise ValueError("duplicate key (national_id)=(AZE1234567) for patient Jane Doe")
    except ValueError:
        record = logging.LogRecord("app.request", logging.ERROR, __file__, 1, "request_failed", None, None)
        record.exc_info = sys.exc_info()

    line = JsonFormatter().format(record)

    payload = json.loads(line)
    assert payload["error_type"] == "builtins.ValueError"
    assert payload["stack"] and all(" in " in frame for frame in payload["stack"])
    assert "AZE1234567" not in line
    assert "Jane Doe" not in line


def test_configure_logging_enables_request_logs_and_is_idempotent(restore_logging) -> None:
    stream = io.StringIO()
    configure_logging("INFO", stream=stream)
    configure_logging("INFO", stream=stream)

    named = [handler for handler in logging.getLogger().handlers if handler.get_name() == HANDLER_NAME]
    assert len(named) == 1
    logging.getLogger("app.request").info("request_completed", extra={"request_id": "req-2"})
    lines = stream.getvalue().splitlines()
    assert len(lines) == 1
    assert json.loads(lines[0])["request_id"] == "req-2"


def test_configure_logging_silences_raw_url_loggers(restore_logging) -> None:
    stream = io.StringIO()
    configure_logging("INFO", stream=stream)

    logging.getLogger("uvicorn.access").info('127.0.0.1 - "GET /api/v1/patients?search=Jane HTTP/1.1" 200')
    logging.getLogger("httpx").info("HTTP Request: GET https://promis.example.test/api?patient=Jane")
    logging.getLogger("uvicorn.error").warning("uvicorn warning")

    output = stream.getvalue()
    assert "Jane" not in output
    assert json.loads(output.splitlines()[-1])["logger"] == "uvicorn.error"
