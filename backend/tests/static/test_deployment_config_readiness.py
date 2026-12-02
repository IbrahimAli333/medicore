from __future__ import annotations

import json
from pathlib import Path

from app.scripts import deployment_config_readiness


REPO_ROOT = Path(__file__).resolve().parents[3]


def valid_env(**overrides: str) -> dict[str, str]:
    env = {
        "ENVIRONMENT": "production",
        "SECRET_KEY": "secret-manager://backend/secret-key",
        "FIELD_ENCRYPTION_KEY": "secret-manager://backend/field-encryption-key",
        "SESSION_COOKIE_SECURE": "true",
        "SESSION_COOKIE_SAMESITE": "lax",
        "AUTH_LOGIN_RATE_LIMIT_BACKEND": "database",
        "BACKEND_CORS_ORIGINS": "https://app.example.invalid",
        "BACKEND_ALLOWED_HOSTS": "api.example.invalid",
        "API_DOCS_ENABLED": "false",
        "NEXT_PUBLIC_API_URL": "https://api.example.invalid",
        "NEXT_PUBLIC_APP_ENV": "production",
        "SESSION_COOKIE_NAME": "hms_session",
        "SESSION_SECRET": "secret-manager://frontend/session-secret",
    }
    env.update(overrides)
    return env


def write_env(path: Path, env: dict[str, str]) -> None:
    path.write_text(
        "".join(f"{key}={value}\n" for key, value in sorted(env.items())),
        encoding="utf-8",
    )


def run_validator(tmp_path: Path, capsys, env: dict[str, str]) -> tuple[int, dict[str, object], str]:
    env_file = tmp_path / "deployment.env"
    write_env(env_file, env)

    code = deployment_config_readiness.main(["--env-file", str(env_file), "--json"])
    captured = capsys.readouterr()
    payload = json.loads(captured.out)
    assert isinstance(payload, dict)
    return code, payload, captured.out + captured.err


def issue_codes(payload: dict[str, object]) -> set[str]:
    issues = payload["issues"]
    assert isinstance(issues, list)
    return {issue["code"] for issue in issues if isinstance(issue, dict)}


def test_valid_production_bundle_passes(tmp_path: Path, capsys) -> None:
    code, payload, _ = run_validator(tmp_path, capsys, valid_env())

    assert code == 0
    assert payload["ok"] is True
    assert payload["issues"] == []
    assert payload["summary"]["redacted"] is True


def test_non_deployment_backend_environment_fails(tmp_path: Path, capsys) -> None:
    code, payload, _ = run_validator(tmp_path, capsys, valid_env(ENVIRONMENT="local"))

    assert code == 1
    assert "not_deployment_environment" in issue_codes(payload)


def test_non_deployment_frontend_environment_fails(tmp_path: Path, capsys) -> None:
    code, payload, _ = run_validator(
        tmp_path,
        capsys,
        valid_env(NEXT_PUBLIC_APP_ENV="development"),
    )

    assert code == 1
    assert "not_deployment_environment" in issue_codes(payload)


def test_localhost_frontend_and_backend_api_url_fails(tmp_path: Path, capsys) -> None:
    code, payload, _ = run_validator(
        tmp_path,
        capsys,
        valid_env(
            BACKEND_ALLOWED_HOSTS="localhost",
            NEXT_PUBLIC_API_URL="http://localhost:8000",
        ),
    )

    assert code == 1
    codes = issue_codes(payload)
    assert "localhost_allowed_host" in codes
    assert "frontend_api_url_localhost" in codes


def test_default_secret_fails(tmp_path: Path, capsys) -> None:
    code, payload, _ = run_validator(
        tmp_path,
        capsys,
        valid_env(SECRET_KEY="change-this-secret-before-production"),
    )

    assert code == 1
    assert "default_secret" in issue_codes(payload)


def test_default_field_encryption_key_fails(tmp_path: Path, capsys) -> None:
    code, payload, _ = run_validator(
        tmp_path,
        capsys,
        valid_env(FIELD_ENCRYPTION_KEY="change-this-field-encryption-key-before-production"),
    )

    assert code == 1
    assert "default_secret" in issue_codes(payload)


def test_missing_field_encryption_key_fails(tmp_path: Path, capsys) -> None:
    env = valid_env()
    env.pop("FIELD_ENCRYPTION_KEY")
    code, payload, _ = run_validator(tmp_path, capsys, env)

    assert code == 1
    assert "missing_required_setting" in issue_codes(payload)


def test_insecure_cookie_fails(tmp_path: Path, capsys) -> None:
    code, payload, _ = run_validator(
        tmp_path,
        capsys,
        valid_env(SESSION_COOKIE_SECURE="false"),
    )

    assert code == 1
    assert "insecure_session_cookie" in issue_codes(payload)


def test_non_https_cors_fails(tmp_path: Path, capsys) -> None:
    code, payload, _ = run_validator(
        tmp_path,
        capsys,
        valid_env(BACKEND_CORS_ORIGINS="http://app.example.invalid"),
    )

    assert code == 1
    assert "non_https_cors_origin" in issue_codes(payload)


def test_wildcard_allowed_host_fails(tmp_path: Path, capsys) -> None:
    code, payload, _ = run_validator(
        tmp_path,
        capsys,
        valid_env(BACKEND_ALLOWED_HOSTS="*"),
    )

    assert code == 1
    assert "wildcard_allowed_host" in issue_codes(payload)


def test_malformed_allowed_host_fails(tmp_path: Path, capsys) -> None:
    code, payload, _ = run_validator(
        tmp_path,
        capsys,
        valid_env(BACKEND_ALLOWED_HOSTS="https://api.example.invalid"),
    )

    assert code == 1
    assert "malformed_allowed_host" in issue_codes(payload)


def test_docs_openapi_enabled_without_approval_fails(tmp_path: Path, capsys) -> None:
    code, payload, _ = run_validator(
        tmp_path,
        capsys,
        valid_env(API_DOCS_ENABLED="true"),
    )

    assert code == 1
    assert "docs_enabled_without_override" in issue_codes(payload)


def test_redacted_output_excludes_secret_values(tmp_path: Path, capsys) -> None:
    backend_value = "<redacted-backend-secret>"
    frontend_value = "<redacted-frontend-secret>"
    code, payload, output = run_validator(
        tmp_path,
        capsys,
        valid_env(
            SECRET_KEY=backend_value,
            SESSION_SECRET=frontend_value,
            BACKEND_CORS_ORIGINS="https://app.private-target.invalid",
            BACKEND_ALLOWED_HOSTS="api.private-target.invalid",
            NEXT_PUBLIC_API_URL="https://api.private-target.invalid/api/v1",
        ),
    )

    assert code == 0
    assert payload["ok"] is True
    assert backend_value not in output
    assert frontend_value not in output
    assert "private-target.invalid" not in output


def test_makefile_exposes_deployment_config_readiness_target() -> None:
    makefile = (REPO_ROOT / "Makefile").read_text(encoding="utf-8")

    assert "deployment-config-readiness:" in makefile
    assert "-m app.scripts.deployment_config_readiness" in makefile
    assert "DEPLOYMENT_CONFIG_ENV_FILE" in makefile
