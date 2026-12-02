from __future__ import annotations

import json
from pathlib import Path
from urllib.parse import urlsplit

import pytest

from app.scripts import deployment_target_smoke


REPO_ROOT = Path(__file__).resolve().parents[3]


class FakeSmokeClient:
    def __init__(self, responses: dict[tuple[str, str, str], deployment_target_smoke.HttpObservation]) -> None:
        self.responses = responses
        self.calls: list[tuple[str, str, str]] = []

    def request(
        self,
        config: deployment_target_smoke.SmokeConfig,
        *,
        method: str,
        path: str,
        headers: dict[str, str] | None = None,
        body: bytes | None = None,
        read_limit: int = 0,
    ) -> deployment_target_smoke.HttpObservation:
        del config, body, read_limit
        variant = "disallowed-host" if headers and headers.get("Host") == "invalid-host.invalid" else "default"
        if method == "OPTIONS":
            variant = "cors"
        self.calls.append((method, path, variant))
        return self.responses[(method, path, variant)]

    def invalid_content_length(
        self,
        config: deployment_target_smoke.SmokeConfig,
    ) -> deployment_target_smoke.HttpObservation:
        del config
        self.calls.append(("POST", "/api/v1/auth/login", "invalid-content-length"))
        return self.responses[("POST", "/api/v1/auth/login", "invalid-content-length")]


def observation(
    status_code: int,
    headers: dict[str, tuple[str, ...]] | None = None,
    body: bytes = b"",
) -> deployment_target_smoke.HttpObservation:
    return deployment_target_smoke.HttpObservation(
        status_code=status_code,
        headers=headers or {},
        body=body,
    )


def passing_responses(
    *,
    docs_status: int = 404,
    cors_origin: str = "https://app.private-target.invalid",
) -> dict[tuple[str, str, str], deployment_target_smoke.HttpObservation]:
    security_headers = {
        "x-content-type-options": ("nosniff",),
        "referrer-policy": ("strict-origin-when-cross-origin",),
        "x-frame-options": ("DENY",),
        "strict-transport-security": ("max-age=31536000; includeSubDomains",),
    }
    responses = {
        ("GET", "/api/v1/health", "default"): observation(
            200,
            security_headers,
            b'{"status":"ok"}',
        ),
        ("GET", "/api/v1/health/db", "default"): observation(200, {}, b'{"status":"ok"}'),
        ("GET", "/api/v1/auth/csrf-token", "default"): observation(
            200,
            {"set-cookie": ("hms_csrf=secret-token; Secure; HttpOnly",)},
            b'{"csrf_token":"secret-token"}',
        ),
        ("GET", "/api/v1/health", "disallowed-host"): observation(400),
        ("OPTIONS", "/api/v1/auth/login", "cors"): observation(
            200,
            {
                "access-control-allow-origin": (cors_origin,),
                "access-control-allow-credentials": ("true",),
                "access-control-allow-methods": ("GET, POST, PUT, PATCH, DELETE, OPTIONS",),
                "access-control-allow-headers": ("Accept, Content-Type, X-CSRF-Token, X-Hospital-Id",),
            },
        ),
        ("POST", "/api/v1/auth/login", "invalid-content-length"): observation(400),
        ("POST", "/api/v1/auth/login", "default"): observation(413),
    }
    for path in deployment_target_smoke.DOCS_PATHS:
        responses[("GET", path, "default")] = observation(docs_status)
    return responses


def args(**overrides: str) -> object:
    parser = deployment_target_smoke.build_parser()
    values = {
        "backend_base_url": "https://api.private-target.invalid",
        "frontend_origin": "https://app.private-target.invalid",
        "timeout": "5",
        "request_max_body_bytes": "16",
    }
    values.update(overrides)
    return parser.parse_args(
        [
            "--backend-base-url",
            values["backend_base_url"],
            "--frontend-origin",
            values["frontend_origin"],
            "--timeout",
            values["timeout"],
            "--request-max-body-bytes",
            values["request_max_body_bytes"],
            "--json",
        ]
    )


def issue_codes(payload: dict[str, object]) -> set[str]:
    issues = payload["issues"]
    assert isinstance(issues, list)
    return {issue["code"] for issue in issues if isinstance(issue, dict)}


def test_passing_smoke_evidence_is_redacted(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("DEPLOYMENT_TARGET_SMOKE_ALLOW_API_DOCS", raising=False)
    client = FakeSmokeClient(passing_responses())

    payload, exit_code = deployment_target_smoke.evaluate(args(), client=client)
    output = deployment_target_smoke.stable_json(payload)

    assert exit_code == 0
    assert payload["ok"] is True
    assert payload["issues"] == []
    assert payload["summary"]["redacted"] is True
    assert "private-target.invalid" not in output
    assert "secret-token" not in output
    assert "csrf_token" not in output
    assert "hms_csrf" not in output
    assert "status\":\"ok" not in output


def test_missing_target_inputs_fail_with_redacted_json(capsys: pytest.CaptureFixture[str]) -> None:
    code = deployment_target_smoke.main(
        [
            "--backend-base-url",
            "",
            "--frontend-origin",
            "",
            "--json",
        ],
        client=FakeSmokeClient(passing_responses()),
    )
    captured = capsys.readouterr()
    payload = json.loads(captured.out)

    assert code == 2
    assert payload["ok"] is False
    assert "missing_required_setting" in issue_codes(payload)
    assert captured.err == ""


def test_docs_exposure_fails_without_explicit_allowance(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("DEPLOYMENT_TARGET_SMOKE_ALLOW_API_DOCS", raising=False)
    client = FakeSmokeClient(passing_responses(docs_status=200))

    payload, exit_code = deployment_target_smoke.evaluate(args(), client=client)

    assert exit_code == 1
    assert payload["ok"] is False
    assert "runtime_docs_exposure_not_approved" in issue_codes(payload)


def test_docs_exposure_can_be_allowed_explicitly(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DEPLOYMENT_TARGET_SMOKE_ALLOW_API_DOCS", "1")
    client = FakeSmokeClient(passing_responses(docs_status=200))

    payload, exit_code = deployment_target_smoke.evaluate(args(), client=client)

    assert exit_code == 0
    assert payload["ok"] is True
    docs_checks = [
        check
        for check in payload["checks"]
        if isinstance(check, dict) and check.get("check") == "runtime_docs_openapi"
    ]
    assert docs_checks
    assert all(check["allowed_by_release"] is True for check in docs_checks)


def test_cors_preflight_must_match_frontend_origin(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("DEPLOYMENT_TARGET_SMOKE_ALLOW_API_DOCS", raising=False)
    client = FakeSmokeClient(passing_responses(cors_origin="https://other.private-target.invalid"))

    payload, exit_code = deployment_target_smoke.evaluate(args(), client=client)
    output = deployment_target_smoke.stable_json(payload)

    assert exit_code == 1
    assert "approved_cors_preflight_failed" in issue_codes(payload)
    assert "private-target.invalid" not in output


def test_parser_rejects_localhost_and_api_path(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("DEPLOYMENT_TARGET_SMOKE_ALLOW_API_DOCS", raising=False)

    payload, exit_code = deployment_target_smoke.evaluate(
        args(
            backend_base_url="https://localhost/api/v1",
            frontend_origin="https://localhost",
        ),
        client=FakeSmokeClient(passing_responses()),
    )

    assert exit_code == 2
    codes = issue_codes(payload)
    assert "backend_base_url_not_origin" in codes
    assert "localhost_backend_base_url" in codes
    assert "localhost_frontend_origin" in codes


def test_oversized_body_probe_skips_when_limit_not_supplied(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("DEPLOYMENT_TARGET_SMOKE_ALLOW_API_DOCS", raising=False)
    parsed_args = args(request_max_body_bytes="")
    client = FakeSmokeClient(passing_responses())

    payload, exit_code = deployment_target_smoke.evaluate(parsed_args, client=client)

    assert exit_code == 0
    oversized_checks = [
        check for check in payload["checks"] if isinstance(check, dict) and check.get("check") == "oversized_body"
    ]
    assert oversized_checks == [
        {
            "check": "oversized_body",
            "method": "POST",
            "ok": True,
            "path": "/api/v1/auth/login",
            "skipped": True,
            "skip_reason": "REQUEST_MAX_BODY_BYTES not supplied",
        }
    ]


def test_makefile_exposes_deployment_target_smoke_target() -> None:
    makefile = (REPO_ROOT / "Makefile").read_text(encoding="utf-8")

    assert "deployment-target-smoke:" in makefile
    assert "-m app.scripts.deployment_target_smoke --json" in makefile
    assert "unsupported_backend_python" in makefile
    assert "BACKEND_BASE_URL" in makefile
    assert "FRONTEND_ORIGIN" in makefile


def test_raw_status_line_parser() -> None:
    assert deployment_target_smoke._parse_status_line(b"HTTP/1.1 400 Bad Request\r\n") == 400
    assert deployment_target_smoke._parse_status_line(b"not http\r\n") is None


def test_join_url_does_not_keep_query_or_fragment() -> None:
    parsed = urlsplit("https://api.private-target.invalid")

    assert deployment_target_smoke._join_url(parsed, "/api/v1/health") == "https://api.private-target.invalid/api/v1/health"
