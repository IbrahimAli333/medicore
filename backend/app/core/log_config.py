"""Process-wide logging setup: one JSON line per record on stdout.

Only an allowlist of structured fields is written. Record ``extra`` values
outside ``STRUCTURED_FIELDS`` are dropped, so a caller cannot leak a request
body or patient field into the log by passing it as an extra. Exception
messages are also dropped (only the exception type and stack frames are kept)
because database and validation errors embed the offending values, which may
be passwords or patient data.
"""

from __future__ import annotations

import json
import logging
import sys
import traceback
from datetime import datetime, timezone
from typing import Any, Optional, TextIO

STRUCTURED_FIELDS: tuple[str, ...] = (
    "request_id",
    "http_method",
    "http_path",
    "http_status",
    "duration_ms",
    "hospital_id",
    "user_id",
)
HANDLER_NAME = "medicore-json"
# Uvicorn's access logger prints the raw request line, query string included.
# The request logging middleware replaces it with a redacted record.
SILENCED_LOGGERS = ("uvicorn.access",)
# Route these through the root handler so they share the JSON format and redaction.
PROPAGATED_LOGGERS = ("uvicorn", "uvicorn.error")
# HTTP clients log full outgoing URLs (query strings included) at INFO.
WARNING_ONLY_LOGGERS = ("httpx", "httpcore")


class _StdoutHandler(logging.StreamHandler):
    """Writes to whatever ``sys.stdout`` is at emit time, so redirection keeps working."""

    @property
    def stream(self) -> TextIO:
        return sys.stdout

    @stream.setter
    def stream(self, _value: TextIO) -> None:
        pass


class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, Any] = {
            "timestamp": datetime.fromtimestamp(record.created, tz=timezone.utc).isoformat(timespec="milliseconds"),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
        }
        for field in STRUCTURED_FIELDS:
            value = getattr(record, field, None)
            if value is not None:
                payload[field] = value
        if record.exc_info and record.exc_info[0] is not None:
            exc_type, _exc_value, exc_traceback = record.exc_info
            payload["error_type"] = f"{exc_type.__module__}.{exc_type.__qualname__}"
            payload["stack"] = [
                f"{frame.filename}:{frame.lineno} in {frame.name}"
                for frame in traceback.extract_tb(exc_traceback)
            ]
        return json.dumps(payload, default=str, ensure_ascii=False)


def configure_logging(level: str = "INFO", *, stream: Optional[TextIO] = None) -> logging.Handler:
    """Install the JSON handler on the root logger. Safe to call more than once."""
    root = logging.getLogger()
    for existing in list(root.handlers):
        if existing.get_name() == HANDLER_NAME:
            root.removeHandler(existing)

    handler = logging.StreamHandler(stream) if stream is not None else _StdoutHandler()
    handler.set_name(HANDLER_NAME)
    handler.setFormatter(JsonFormatter())
    root.addHandler(handler)
    root.setLevel(level.upper())

    for name in PROPAGATED_LOGGERS:
        logger = logging.getLogger(name)
        logger.handlers.clear()
        logger.propagate = True
    for name in WARNING_ONLY_LOGGERS:
        logging.getLogger(name).setLevel(logging.WARNING)
    for name in SILENCED_LOGGERS:
        logger = logging.getLogger(name)
        logger.handlers.clear()
        logger.propagate = False
        logger.disabled = True
    return handler
