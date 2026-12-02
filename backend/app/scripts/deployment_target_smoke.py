from __future__ import annotations

import argparse
import json
import os
import socket
import ssl
import urllib.error
import urllib.request
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from email.message import Message
from ipaddress import ip_address
from typing import Protocol
from urllib.parse import SplitResult, urlsplit, urlunsplit


SCHEMA_VERSION = "hospital-system-deployment-target-smoke-v1"
DEFAULT_TIMEOUT_SECONDS = "10"
MAX_OVERSIZED_PROBE_BYTES = 2_097_152
LOCAL_HOSTS = {"localhost", "127.0.0.1", "0.0.0.0", "::1"}
BOOL_VALUES = {
    "1": True,
    "true": True,
    "yes": True,
    "on": True,
    "0": False,
    "false": False,
    "no": False,
    "off": False,
}
SECURITY_HEADER_EXPECTATIONS = {
    "x-content-type-options": "nosniff",
    "referrer-policy": "strict-origin-when-cross-origin",
    "x-frame-options": "DENY",
}
DOCS_PATHS = ("/docs", "/redoc", "/api/v1/openapi.json")
HEALTH_PATHS = ("/api/v1/health", "/api/v1/health/db")


@dataclass(frozen=True)
class SmokeConfig:
    backend_base_url: SplitResult
    frontend_origin: str
    timeout_seconds: float
    allow_api_docs: bool
    request_max_body_bytes: int | None


@dataclass(frozen=True)
class HttpObservation:
    status_code: int | None
    headers: Mapping[str, tuple[str, ...]]
    body: bytes = b""
    error_code: str | None = None


class SmokeClient(Protocol):
    def request(
        self,
        config: SmokeConfig,
        *,
        method: str,
        path: str,
        headers: Mapping[str, str] | None = None,
        body: bytes | None = None,
        read_limit: int = 0,
    ) -> HttpObservation:
        ...

    def invalid_content_length(self, config: SmokeConfig) -> HttpObservation:
        ...


def stable_json(payload: Mapping[str, object]) -> str:
    return json.dumps(payload, indent=2, sort_keys=True) + "\n"


def issue(code: str, check: str, message: str, **extra: object) -> dict[str, object]:
    payload: dict[str, object] = {
        "check": check,
        "code": code,
        "message": message,
    }
    payload.update(extra)
    return payload


def _redact_state(value: str | None) -> str:
    return "set" if value and value.strip() else "missing"


def _normalize_url_host(host: str | None) -> str | None:
    if not host:
        return None
    candidate = host.strip().lower().rstrip(".")
    try:
        return ip_address(candidate).compressed
    except ValueError:
        return candidate


def _is_local_host(host: str | None) -> bool:
    candidate = _normalize_url_host(host)
    if not candidate:
        return False
    if candidate in LOCAL_HOSTS or candidate.endswith(".localhost"):
        return True
    try:
        parsed = ip_address(candidate)
    except ValueError:
        return False
    return parsed.is_loopback or parsed.is_unspecified


def _parse_bool(value: str | None, *, field: str, issues: list[dict[str, object]]) -> bool:
    if value is None or not value.strip():
        return False
    normalized = value.strip().lower()
    if normalized not in BOOL_VALUES:
        issues.append(
            issue(
                "invalid_boolean",
                "configuration",
                f"{field} must use true/false, yes/no, on/off, or 1/0.",
                field=field,
            )
        )
        return False
    return BOOL_VALUES[normalized]


def _parse_timeout(value: str | None, issues: list[dict[str, object]]) -> float:
    raw_value = value if value is not None and value.strip() else DEFAULT_TIMEOUT_SECONDS
    try:
        timeout = float(raw_value)
    except ValueError:
        issues.append(
            issue(
                "invalid_timeout",
                "configuration",
                "Timeout must be a positive number of seconds.",
                field="DEPLOYMENT_TARGET_SMOKE_TIMEOUT",
            )
        )
        return float(DEFAULT_TIMEOUT_SECONDS)
    if timeout <= 0 or timeout > 60:
        issues.append(
            issue(
                "invalid_timeout",
                "configuration",
                "Timeout must be greater than 0 and no more than 60 seconds.",
                field="DEPLOYMENT_TARGET_SMOKE_TIMEOUT",
            )
        )
    return timeout


def _parse_request_max_body_bytes(value: str | None, issues: list[dict[str, object]]) -> int | None:
    if value is None or not value.strip():
        return None
    try:
        parsed = int(value)
    except ValueError:
        issues.append(
            issue(
                "invalid_request_max_body_bytes",
                "configuration",
                "REQUEST_MAX_BODY_BYTES must be a positive integer when supplied.",
                field="REQUEST_MAX_BODY_BYTES",
            )
        )
        return None
    if parsed < 1:
        issues.append(
            issue(
                "invalid_request_max_body_bytes",
                "configuration",
                "REQUEST_MAX_BODY_BYTES must be a positive integer when supplied.",
                field="REQUEST_MAX_BODY_BYTES",
            )
        )
        return None
    return parsed


def _parse_backend_base_url(value: str | None, issues: list[dict[str, object]]) -> SplitResult | None:
    if value is None or not value.strip():
        issues.append(
            issue(
                "missing_required_setting",
                "configuration",
                "BACKEND_BASE_URL is required for deployment target smoke checks.",
                field="BACKEND_BASE_URL",
            )
        )
        return None

    parsed = urlsplit(value.strip())
    if parsed.scheme != "https" or not parsed.netloc:
        issues.append(
            issue(
                "backend_base_url_malformed",
                "configuration",
                "BACKEND_BASE_URL must be an absolute HTTPS backend origin.",
                field="BACKEND_BASE_URL",
            )
        )
        return None
    if parsed.username or parsed.password or parsed.query or parsed.fragment:
        issues.append(
            issue(
                "backend_base_url_malformed",
                "configuration",
                "BACKEND_BASE_URL must not include credentials, query, or fragment.",
                field="BACKEND_BASE_URL",
            )
        )
    if parsed.path not in {"", "/"}:
        issues.append(
            issue(
                "backend_base_url_not_origin",
                "configuration",
                "BACKEND_BASE_URL must be the backend origin, not an API path.",
                field="BACKEND_BASE_URL",
            )
        )
    if _is_local_host(parsed.hostname):
        issues.append(
            issue(
                "localhost_backend_base_url",
                "configuration",
                "BACKEND_BASE_URL must point to an approved deployment target, not localhost or loopback.",
                field="BACKEND_BASE_URL",
            )
        )
    return parsed


def _parse_frontend_origin(value: str | None, issues: list[dict[str, object]]) -> str | None:
    if value is None or not value.strip():
        issues.append(
            issue(
                "missing_required_setting",
                "configuration",
                "FRONTEND_ORIGIN is required for the approved CORS preflight check.",
                field="FRONTEND_ORIGIN",
            )
        )
        return None

    parsed = urlsplit(value.strip())
    if parsed.scheme != "https" or not parsed.netloc:
        issues.append(
            issue(
                "frontend_origin_malformed",
                "configuration",
                "FRONTEND_ORIGIN must be an absolute HTTPS origin.",
                field="FRONTEND_ORIGIN",
            )
        )
        return None
    if parsed.username or parsed.password or parsed.query or parsed.fragment:
        issues.append(
            issue(
                "frontend_origin_malformed",
                "configuration",
                "FRONTEND_ORIGIN must not include credentials, query, or fragment.",
                field="FRONTEND_ORIGIN",
            )
        )
    if parsed.path not in {"", "/"}:
        issues.append(
            issue(
                "frontend_origin_not_origin",
                "configuration",
                "FRONTEND_ORIGIN must be an origin without a path.",
                field="FRONTEND_ORIGIN",
            )
        )
    if _is_local_host(parsed.hostname):
        issues.append(
            issue(
                "localhost_frontend_origin",
                "configuration",
                "FRONTEND_ORIGIN must point to an approved deployment target, not localhost or loopback.",
                field="FRONTEND_ORIGIN",
            )
        )

    return urlunsplit((parsed.scheme, parsed.netloc, "", "", ""))


def redacted_summary(args: argparse.Namespace, config: SmokeConfig | None = None) -> dict[str, object]:
    return {
        "allow_api_docs": bool(config.allow_api_docs) if config else bool(args.allow_api_docs),
        "backend_base_url": _redact_state(args.backend_base_url),
        "frontend_origin": _redact_state(args.frontend_origin),
        "redacted": True,
        "request_max_body_bytes": _redact_state(args.request_max_body_bytes),
        "timeout_seconds": config.timeout_seconds if config else None,
    }


def parse_config(args: argparse.Namespace) -> tuple[SmokeConfig | None, list[dict[str, object]]]:
    issues: list[dict[str, object]] = []
    backend_base_url = _parse_backend_base_url(args.backend_base_url, issues)
    frontend_origin = _parse_frontend_origin(args.frontend_origin, issues)
    timeout_seconds = _parse_timeout(args.timeout, issues)
    env_allow_api_docs = _parse_bool(
        os.environ.get("DEPLOYMENT_TARGET_SMOKE_ALLOW_API_DOCS"),
        field="DEPLOYMENT_TARGET_SMOKE_ALLOW_API_DOCS",
        issues=issues,
    )
    allow_api_docs = bool(args.allow_api_docs or env_allow_api_docs)
    request_max_body_bytes = _parse_request_max_body_bytes(args.request_max_body_bytes, issues)

    if issues or backend_base_url is None or frontend_origin is None:
        return None, issues

    return (
        SmokeConfig(
            backend_base_url=backend_base_url,
            frontend_origin=frontend_origin,
            timeout_seconds=timeout_seconds,
            allow_api_docs=allow_api_docs,
            request_max_body_bytes=request_max_body_bytes,
        ),
        issues,
    )


def _headers_from_message(headers: Message) -> dict[str, tuple[str, ...]]:
    return {key.lower(): tuple(headers.get_all(key) or ()) for key in headers.keys()}


def _join_url(base_url: SplitResult, path: str) -> str:
    return urlunsplit((base_url.scheme, base_url.netloc, path, "", ""))


class NetworkSmokeClient:
    def request(
        self,
        config: SmokeConfig,
        *,
        method: str,
        path: str,
        headers: Mapping[str, str] | None = None,
        body: bytes | None = None,
        read_limit: int = 0,
    ) -> HttpObservation:
        request = urllib.request.Request(
            _join_url(config.backend_base_url, path),
            data=body,
            method=method,
        )
        for key, value in (headers or {}).items():
            request.add_header(key, value)

        try:
            with urllib.request.urlopen(request, timeout=config.timeout_seconds) as response:
                body_bytes = response.read(read_limit) if read_limit > 0 else b""
                return HttpObservation(
                    status_code=response.status,
                    headers=_headers_from_message(response.headers),
                    body=body_bytes,
                )
        except urllib.error.HTTPError as exc:
            body_bytes = exc.read(read_limit) if read_limit > 0 else b""
            return HttpObservation(
                status_code=exc.code,
                headers=_headers_from_message(exc.headers),
                body=body_bytes,
            )
        except (OSError, TimeoutError, urllib.error.URLError):
            return HttpObservation(status_code=None, headers={}, error_code="request_failed")

    def invalid_content_length(self, config: SmokeConfig) -> HttpObservation:
        host = config.backend_base_url.hostname
        if host is None:
            return HttpObservation(status_code=None, headers={}, error_code="request_failed")
        port = config.backend_base_url.port or 443
        host_header = config.backend_base_url.netloc
        raw_request = (
            "POST /api/v1/auth/login HTTP/1.1\r\n"
            f"Host: {host_header}\r\n"
            "Content-Length: not-a-number\r\n"
            "Content-Type: application/json\r\n"
            "Connection: close\r\n"
            "\r\n"
        )
        try:
            with socket.create_connection((host, port), timeout=config.timeout_seconds) as sock:
                with ssl.create_default_context().wrap_socket(sock, server_hostname=host) as tls:
                    tls.settimeout(config.timeout_seconds)
                    tls.sendall(raw_request.encode("ascii"))
                    response = tls.recv(512)
        except (OSError, TimeoutError, ssl.SSLError):
            return HttpObservation(status_code=None, headers={}, error_code="request_failed")

        status_code = _parse_status_line(response)
        if status_code is None:
            return HttpObservation(status_code=None, headers={}, error_code="unparseable_response")
        return HttpObservation(status_code=status_code, headers={})


def _parse_status_line(response: bytes) -> int | None:
    line = response.split(b"\r\n", 1)[0].decode("iso-8859-1", errors="replace")
    parts = line.split()
    if len(parts) < 2 or not parts[1].isdigit():
        return None
    return int(parts[1])


def _first_header(observation: HttpObservation, header_name: str) -> str | None:
    values = observation.headers.get(header_name.lower(), ())
    return values[0] if values else None


def _header_contains_token(observation: HttpObservation, header_name: str, token: str) -> bool:
    value = _first_header(observation, header_name)
    if value is None:
        return False
    normalized_tokens = [item.strip().lower() for item in value.split(",")]
    return token.lower() in normalized_tokens


def _check_status(
    *,
    check: str,
    path: str,
    method: str,
    observation: HttpObservation,
    expected_statuses: set[int],
    issues: list[dict[str, object]],
) -> dict[str, object]:
    ok = observation.status_code in expected_statuses and observation.error_code is None
    result: dict[str, object] = {
        "check": check,
        "method": method,
        "ok": ok,
        "path": path,
        "status_code": observation.status_code,
    }
    if observation.error_code:
        result["error"] = observation.error_code
    if not ok:
        issues.append(
            issue(
                "unexpected_status",
                check,
                "Deployment target response did not match the expected status.",
                path=path,
                status_code=observation.status_code,
            )
        )
    return result


def _health_body_ok(observation: HttpObservation) -> bool:
    if not observation.body:
        return False
    try:
        payload = json.loads(observation.body.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        return False
    return isinstance(payload, dict) and payload.get("status") == "ok"


def _run_health_checks(
    client: SmokeClient,
    config: SmokeConfig,
    issues: list[dict[str, object]],
) -> tuple[list[dict[str, object]], HttpObservation | None]:
    checks = []
    health_observation: HttpObservation | None = None
    for path in HEALTH_PATHS:
        observation = client.request(config, method="GET", path=path, read_limit=1024)
        if path == "/api/v1/health":
            health_observation = observation
        result = _check_status(
            check="backend_health" if path.endswith("/health") else "backend_database_health",
            path=path,
            method="GET",
            observation=observation,
            expected_statuses={200},
            issues=issues,
        )
        body_ok = _health_body_ok(observation)
        result["json_status_ok"] = body_ok
        if not body_ok:
            result["ok"] = False
            issues.append(
                issue(
                    "unexpected_health_body",
                    str(result["check"]),
                    "Health response body did not contain the expected status marker.",
                    path=path,
                    status_code=observation.status_code,
                )
            )
        checks.append(result)
    return checks, health_observation


def _run_csrf_check(
    client: SmokeClient,
    config: SmokeConfig,
    issues: list[dict[str, object]],
) -> dict[str, object]:
    path = "/api/v1/auth/csrf-token"
    observation = client.request(config, method="GET", path=path)
    result = _check_status(
        check="csrf_cookie",
        path=path,
        method="GET",
        observation=observation,
        expected_statuses={200},
        issues=issues,
    )
    cookie_present = bool(observation.headers.get("set-cookie"))
    result["set_cookie_header_present"] = cookie_present
    if not cookie_present:
        result["ok"] = False
        issues.append(
            issue(
                "missing_csrf_cookie",
                "csrf_cookie",
                "CSRF endpoint did not set a cookie header.",
                path=path,
                status_code=observation.status_code,
            )
        )
    return result


def _run_docs_checks(
    client: SmokeClient,
    config: SmokeConfig,
    issues: list[dict[str, object]],
) -> list[dict[str, object]]:
    checks = []
    for path in DOCS_PATHS:
        observation = client.request(config, method="GET", path=path)
        if config.allow_api_docs:
            ok = observation.status_code in {200, 401, 403, 404} and observation.error_code is None
        else:
            ok = observation.status_code == 404 and observation.error_code is None
        result: dict[str, object] = {
            "allowed_by_release": config.allow_api_docs,
            "check": "runtime_docs_openapi",
            "method": "GET",
            "ok": ok,
            "path": path,
            "status_code": observation.status_code,
        }
        if observation.error_code:
            result["error"] = observation.error_code
        if not ok:
            issues.append(
                issue(
                    "runtime_docs_exposure_not_approved",
                    "runtime_docs_openapi",
                    "Runtime docs/OpenAPI response did not match the approved exposure decision.",
                    path=path,
                    status_code=observation.status_code,
                )
            )
        checks.append(result)
    return checks


def _run_security_header_check(
    observation: HttpObservation | None,
    issues: list[dict[str, object]],
) -> dict[str, object]:
    result: dict[str, object] = {
        "check": "security_headers",
        "headers": {},
        "ok": False,
        "path": "/api/v1/health",
        "status_code": observation.status_code if observation else None,
    }
    if observation is None or observation.error_code:
        issues.append(
            issue(
                "security_headers_unavailable",
                "security_headers",
                "Security headers could not be evaluated from the health response.",
                path="/api/v1/health",
                status_code=observation.status_code if observation else None,
            )
        )
        return result

    header_results: dict[str, str] = {}
    ok = True
    for header_name, expected_value in SECURITY_HEADER_EXPECTATIONS.items():
        observed = _first_header(observation, header_name)
        matched = observed == expected_value
        header_results[header_name] = "matched" if matched else "missing_or_mismatched"
        ok = ok and matched

    hsts = _first_header(observation, "strict-transport-security")
    hsts_matched = bool(hsts and "max-age=31536000" in hsts.lower() and "includesubdomains" in hsts.lower())
    header_results["strict-transport-security"] = "matched" if hsts_matched else "missing_or_mismatched"
    ok = ok and hsts_matched

    result["headers"] = header_results
    result["ok"] = ok
    if not ok:
        issues.append(
            issue(
                "security_headers_missing_or_mismatched",
                "security_headers",
                "Expected deployment security headers were missing or mismatched.",
                path="/api/v1/health",
                status_code=observation.status_code,
            )
        )
    return result


def _run_disallowed_host_check(
    client: SmokeClient,
    config: SmokeConfig,
    issues: list[dict[str, object]],
) -> dict[str, object]:
    path = "/api/v1/health"
    observation = client.request(
        config,
        method="GET",
        path=path,
        headers={"Host": "invalid-host.invalid"},
    )
    ok = observation.status_code in {400, 403, 404, 421} and observation.error_code is None
    result: dict[str, object] = {
        "check": "disallowed_host",
        "method": "GET",
        "ok": ok,
        "path": path,
        "status_code": observation.status_code,
    }
    if observation.error_code:
        result["error"] = observation.error_code
    if not ok:
        issues.append(
            issue(
                "disallowed_host_not_rejected",
                "disallowed_host",
                "Disallowed Host header was not rejected by the target path.",
                path=path,
                status_code=observation.status_code,
            )
        )
    return result


def _run_cors_preflight_check(
    client: SmokeClient,
    config: SmokeConfig,
    issues: list[dict[str, object]],
) -> dict[str, object]:
    path = "/api/v1/auth/login"
    requested_headers = ("content-type", "x-csrf-token", "x-hospital-id")
    observation = client.request(
        config,
        method="OPTIONS",
        path=path,
        headers={
            "Origin": config.frontend_origin,
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "Content-Type,X-CSRF-Token,X-Hospital-Id",
        },
    )
    allow_origin_matches = _first_header(observation, "access-control-allow-origin") == config.frontend_origin
    allow_credentials = (_first_header(observation, "access-control-allow-credentials") or "").lower() == "true"
    allow_post = _header_contains_token(observation, "access-control-allow-methods", "POST")
    allow_requested_headers = all(
        _header_contains_token(observation, "access-control-allow-headers", header)
        for header in requested_headers
    )
    ok = (
        observation.status_code in {200, 204}
        and observation.error_code is None
        and allow_origin_matches
        and allow_credentials
        and allow_post
        and allow_requested_headers
    )
    result: dict[str, object] = {
        "allow_credentials": allow_credentials,
        "allow_origin_matches_frontend": allow_origin_matches,
        "allow_post_method": allow_post,
        "allow_requested_headers": allow_requested_headers,
        "check": "approved_cors_preflight",
        "method": "OPTIONS",
        "ok": ok,
        "path": path,
        "status_code": observation.status_code,
    }
    if observation.error_code:
        result["error"] = observation.error_code
    if not ok:
        issues.append(
            issue(
                "approved_cors_preflight_failed",
                "approved_cors_preflight",
                "Approved CORS preflight did not return the expected redacted header facts.",
                path=path,
                status_code=observation.status_code,
            )
        )
    return result


def _run_invalid_content_length_check(
    client: SmokeClient,
    config: SmokeConfig,
    issues: list[dict[str, object]],
) -> dict[str, object]:
    observation = client.invalid_content_length(config)
    ok = observation.status_code in {400, 413, 421} and observation.error_code is None
    result: dict[str, object] = {
        "check": "invalid_content_length",
        "method": "POST",
        "ok": ok,
        "path": "/api/v1/auth/login",
        "status_code": observation.status_code,
    }
    if observation.error_code:
        result["error"] = observation.error_code
    if not ok:
        issues.append(
            issue(
                "invalid_content_length_not_rejected",
                "invalid_content_length",
                "Invalid Content-Length probe was not rejected as expected.",
                path="/api/v1/auth/login",
                status_code=observation.status_code,
            )
        )
    return result


def _run_oversized_body_check(
    client: SmokeClient,
    config: SmokeConfig,
    issues: list[dict[str, object]],
) -> dict[str, object]:
    path = "/api/v1/auth/login"
    if config.request_max_body_bytes is None:
        return {
            "check": "oversized_body",
            "method": "POST",
            "ok": True,
            "path": path,
            "skipped": True,
            "skip_reason": "REQUEST_MAX_BODY_BYTES not supplied",
        }
    if config.request_max_body_bytes + 1 > MAX_OVERSIZED_PROBE_BYTES:
        return {
            "check": "oversized_body",
            "method": "POST",
            "ok": True,
            "path": path,
            "skipped": True,
            "skip_reason": "REQUEST_MAX_BODY_BYTES above safe probe cap",
        }

    observation = client.request(
        config,
        method="POST",
        path=path,
        headers={"Content-Type": "application/json"},
        body=b"x" * (config.request_max_body_bytes + 1),
    )
    ok = observation.status_code == 413 and observation.error_code is None
    result: dict[str, object] = {
        "check": "oversized_body",
        "method": "POST",
        "ok": ok,
        "path": path,
        "status_code": observation.status_code,
    }
    if observation.error_code:
        result["error"] = observation.error_code
    if not ok:
        issues.append(
            issue(
                "oversized_body_not_rejected",
                "oversized_body",
                "Bounded oversized request body was not rejected as expected.",
                path=path,
                status_code=observation.status_code,
            )
        )
    return result


def evaluate(args: argparse.Namespace, *, client: SmokeClient | None = None) -> tuple[dict[str, object], int]:
    config, config_issues = parse_config(args)
    if config is None:
        return (
            {
                "checks": [],
                "issues": config_issues,
                "ok": False,
                "schema_version": SCHEMA_VERSION,
                "summary": redacted_summary(args),
            },
            2,
        )

    smoke_client = client or NetworkSmokeClient()
    issues: list[dict[str, object]] = []
    checks: list[dict[str, object]] = []

    health_checks, health_observation = _run_health_checks(smoke_client, config, issues)
    checks.extend(health_checks)
    checks.append(_run_security_header_check(health_observation, issues))
    checks.append(_run_csrf_check(smoke_client, config, issues))
    checks.extend(_run_docs_checks(smoke_client, config, issues))
    checks.append(_run_disallowed_host_check(smoke_client, config, issues))
    checks.append(_run_cors_preflight_check(smoke_client, config, issues))
    checks.append(_run_invalid_content_length_check(smoke_client, config, issues))
    checks.append(_run_oversized_body_check(smoke_client, config, issues))

    ok = not issues and all(bool(check.get("ok")) for check in checks)
    return (
        {
            "checks": checks,
            "issues": issues,
            "ok": ok,
            "schema_version": SCHEMA_VERSION,
            "summary": redacted_summary(args, config),
        },
        0 if ok else 1,
    )


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(
            "Run read-only deployment target smoke and request-surface checks. "
            "Output is always redacted JSON."
        )
    )
    parser.add_argument(
        "--backend-base-url",
        default=os.environ.get("BACKEND_BASE_URL", ""),
        help="Approved backend HTTPS origin. Defaults to BACKEND_BASE_URL.",
    )
    parser.add_argument(
        "--frontend-origin",
        default=os.environ.get("FRONTEND_ORIGIN", ""),
        help="Approved frontend HTTPS origin. Defaults to FRONTEND_ORIGIN.",
    )
    parser.add_argument(
        "--timeout",
        default=os.environ.get("DEPLOYMENT_TARGET_SMOKE_TIMEOUT", DEFAULT_TIMEOUT_SECONDS),
        help="Per-request timeout in seconds. Defaults to DEPLOYMENT_TARGET_SMOKE_TIMEOUT or 10.",
    )
    parser.add_argument(
        "--request-max-body-bytes",
        default=os.environ.get("REQUEST_MAX_BODY_BYTES", ""),
        help="Optional approved REQUEST_MAX_BODY_BYTES value for a bounded oversized-body probe.",
    )
    parser.add_argument(
        "--allow-api-docs",
        action="store_true",
        help="Allow runtime docs/OpenAPI exposure only with explicit release approval.",
    )
    parser.add_argument("--json", action="store_true", help="Accepted for consistency; output is always JSON.")
    return parser


def main(argv: Sequence[str] | None = None, *, client: SmokeClient | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    payload, exit_code = evaluate(args, client=client)
    print(stable_json(payload), end="")
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
