from __future__ import annotations

from collections.abc import Sequence
from ipaddress import ip_address

from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Message, Receive, Scope, Send

FORM_CONTENT_TYPES = {"application/x-www-form-urlencoded", "multipart/form-data"}
HOST_HEADER = b"host"
AUTHORITY_HEADER = b":authority"
CONTENT_LENGTH_HEADER = b"content-length"
CONTENT_TYPE_HEADER = b"content-type"
CONTROL_BYTES = set(range(0x00, 0x20)) | {0x7F}
CONTROL_CHARACTERS = {chr(byte) for byte in CONTROL_BYTES}


class RequestBodyTooLarge(Exception):
    """Raised when a streaming request body crosses the configured limit."""


class RequestGuardrailsMiddleware:
    def __init__(
        self,
        app: ASGIApp,
        *,
        allowed_hosts: Sequence[str],
        request_max_body_bytes: int,
        form_max_body_bytes: int,
    ) -> None:
        self.app = app
        self.allowed_hosts = frozenset(_normalize_host_entry(host) for host in allowed_hosts)
        self.request_max_body_bytes = request_max_body_bytes
        self.form_max_body_bytes = min(form_max_body_bytes, request_max_body_bytes)

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        target_error = _request_target_error(scope)
        if target_error:
            await _send_error(scope, receive, send, 400, target_error)
            return

        host_error = self._host_error(scope)
        if host_error:
            await _send_error(scope, receive, send, 400, host_error)
            return

        max_body_bytes = self._max_body_bytes(scope)
        content_length_error = _content_length_error(scope, max_body_bytes)
        if content_length_error:
            status_code, detail = content_length_error
            await _send_error(scope, receive, send, status_code, detail)
            return

        response_started = False

        async def guarded_send(message: Message) -> None:
            nonlocal response_started
            if message["type"] == "http.response.start":
                response_started = True
            await send(message)

        try:
            await self.app(scope, _limited_receive(receive, max_body_bytes), guarded_send)
        except RequestBodyTooLarge:
            if response_started:
                raise
            await _send_error(scope, receive, send, 413, "Request body too large")

    def _host_error(self, scope: Scope) -> str | None:
        if not self.allowed_hosts:
            return None

        host_values = _header_values(scope, HOST_HEADER) + _header_values(scope, AUTHORITY_HEADER)
        if len(host_values) != 1:
            return "Invalid Host header"
        host = _normalize_host_header(host_values[0])
        if host is None or host not in self.allowed_hosts:
            return "Invalid Host header"
        return None

    def _max_body_bytes(self, scope: Scope) -> int:
        content_type = _first_header(scope, CONTENT_TYPE_HEADER)
        if content_type:
            media_type = content_type.decode("latin-1", errors="ignore").split(";", 1)[0].strip().lower()
            if media_type in FORM_CONTENT_TYPES:
                return self.form_max_body_bytes
        return self.request_max_body_bytes


def _limited_receive(receive: Receive, max_body_bytes: int) -> Receive:
    received_body_bytes = 0

    async def receive_with_limit() -> Message:
        nonlocal received_body_bytes
        message = await receive()
        if message["type"] == "http.request":
            body = message.get("body", b"")
            received_body_bytes += len(body)
            if received_body_bytes > max_body_bytes:
                raise RequestBodyTooLarge
        return message

    return receive_with_limit


def _content_length_error(scope: Scope, max_body_bytes: int) -> tuple[int, str] | None:
    values = _header_values(scope, CONTENT_LENGTH_HEADER)
    if not values:
        return None
    if len(values) != 1:
        return 400, "Invalid Content-Length header"

    value = values[0].decode("latin-1", errors="ignore").strip()
    if not value.isdecimal():
        return 400, "Invalid Content-Length header"
    if int(value) > max_body_bytes:
        return 413, "Request body too large"
    return None


def _request_target_error(scope: Scope) -> str | None:
    path = scope.get("path")
    if not isinstance(path, str) or not path.startswith("/"):
        return "Malformed request target"
    if any(character in CONTROL_CHARACTERS for character in path):
        return "Malformed request target"

    raw_path = scope.get("raw_path")
    if raw_path is not None:
        if not isinstance(raw_path, bytes) or not raw_path.startswith(b"/"):
            return "Malformed request target"
        if any(byte in CONTROL_BYTES for byte in raw_path):
            return "Malformed request target"

    query_string = scope.get("query_string", b"")
    if not isinstance(query_string, bytes) or any(byte in CONTROL_BYTES for byte in query_string):
        return "Malformed request target"
    return None


def _normalize_host_header(value: bytes) -> str | None:
    try:
        host_header = value.decode("ascii").strip().lower()
    except UnicodeDecodeError:
        return None
    if not host_header or any(character in CONTROL_CHARACTERS for character in host_header):
        return None

    host = host_header
    port = ""
    if host.startswith("["):
        bracket_index = host.find("]")
        if bracket_index == -1:
            return None
        host = host[1:bracket_index]
        remainder = host_header[bracket_index + 1 :]
        if remainder:
            if not remainder.startswith(":"):
                return None
            port = remainder[1:]
    elif ":" in host:
        parts = host.rsplit(":", 1)
        if len(parts) != 2 or ":" in parts[0]:
            return None
        host, port = parts

    if port and (not port.isdecimal() or not 0 < int(port) <= 65535):
        return None
    if not host:
        return None
    return _normalize_host_entry(host)


def _normalize_host_entry(host: str) -> str:
    candidate = host.strip().lower()
    if candidate.startswith("[") and candidate.endswith("]"):
        candidate = candidate[1:-1]
    candidate = candidate.rstrip(".")
    try:
        return ip_address(candidate).compressed
    except ValueError:
        return candidate


def _header_values(scope: Scope, header_name: bytes) -> list[bytes]:
    return [value for name, value in scope.get("headers", []) if name.lower() == header_name]


def _first_header(scope: Scope, header_name: bytes) -> bytes | None:
    values = _header_values(scope, header_name)
    if values:
        return values[0]
    return None


async def _send_error(scope: Scope, receive: Receive, send: Send, status_code: int, detail: str) -> None:
    response = JSONResponse(status_code=status_code, content={"detail": detail})
    await response(scope, receive, send)
