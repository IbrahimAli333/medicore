from __future__ import annotations

import argparse
import json
import os
import re
import shlex
import sys
from ipaddress import ip_address
from pathlib import Path
from typing import Any, Mapping, Sequence
from urllib.parse import SplitResult, urlsplit


SCHEMA_VERSION = "hospital-system-deployment-config-readiness-v1"
DEPLOYMENT_BACKEND_ENVIRONMENTS = {"production", "prod", "staging", "stage"}
DEPLOYMENT_FRONTEND_ENVIRONMENTS = {"production", "staging"}
DEFAULT_SECRET_VALUES = {
    "",
    "change-me",
    "change-this-secret-before-production",
    "change-this-field-encryption-key-before-production",
    "replace-me-with-a-long-random-string",
}
LOCAL_HOSTS = {"localhost", "127.0.0.1", "0.0.0.0", "::1"}
HOST_LABEL_PATTERN = re.compile(r"^[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?$")
ENV_LINE_RE = re.compile(r"^(?:export\s+)?(?P<key>[A-Za-z_][A-Za-z0-9_]*)=(?P<value>.*)$")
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


class DeploymentConfigReadinessError(Exception):
    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code
        self.message = message


def stable_json(payload: Mapping[str, Any]) -> str:
    return json.dumps(payload, indent=2, sort_keys=True) + "\n"


def issue(code: str, field: str, message: str, **extra: object) -> dict[str, object]:
    payload: dict[str, object] = {
        "code": code,
        "field": field,
        "message": message,
    }
    payload.update(extra)
    return payload


def split_csv(value: str | None) -> list[str]:
    if value is None:
        return []
    return [item.strip() for item in value.split(",") if item.strip()]


def redact_state(value: str | None) -> str:
    return "set" if value and value.strip() else "missing"


def strip_unquoted_comment(value: str) -> str:
    in_single = False
    in_double = False
    escaped = False
    for index, char in enumerate(value):
        if escaped:
            escaped = False
            continue
        if char == "\\" and in_double:
            escaped = True
            continue
        if char == "'" and not in_double:
            in_single = not in_single
            continue
        if char == '"' and not in_single:
            in_double = not in_double
            continue
        if char == "#" and not in_single and not in_double:
            if index == 0 or value[index - 1].isspace():
                return value[:index].rstrip()
    return value.rstrip()


def parse_env_value(raw_value: str) -> str:
    value = strip_unquoted_comment(raw_value).strip()
    if not value:
        return ""
    if value[0] in {"'", '"'}:
        try:
            parsed = shlex.split(value, comments=False, posix=True)
        except ValueError:
            return value
        if len(parsed) == 1:
            return parsed[0]
    return value


def load_env_file(path: Path) -> tuple[dict[str, str], list[dict[str, object]]]:
    if not path.is_file():
        raise DeploymentConfigReadinessError(
            "missing_env_file",
            "Deployment config env file could not be read.",
        )

    env: dict[str, str] = {}
    issues: list[dict[str, object]] = []
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except OSError as exc:
        raise DeploymentConfigReadinessError(
            "unreadable_env_file",
            "Deployment config env file could not be read.",
        ) from exc

    for line_number, line in enumerate(lines, start=1):
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        match = ENV_LINE_RE.match(stripped)
        if match is None:
            issues.append(
                issue(
                    "invalid_env_line",
                    "env_file",
                    "Env bundle contains a line that is not KEY=VALUE.",
                    line=line_number,
                )
            )
            continue
        env[match.group("key")] = parse_env_value(match.group("value"))
    return env, issues


def load_environment(args: argparse.Namespace) -> tuple[dict[str, str], list[dict[str, object]], str]:
    if args.from_current_env:
        return dict(os.environ), [], "current-environment"
    env, issues = load_env_file(args.env_file)
    return env, issues, "env-file"


def normalize_allowed_host(host: str) -> str:
    candidate = host.strip().lower()
    if not candidate:
        raise ValueError("empty")
    if "*" in candidate:
        raise ValueError("wildcard")
    if "://" in candidate or any(character in candidate for character in "/?#@"):
        raise ValueError("scheme_or_path")

    if candidate.startswith("[") or candidate.endswith("]"):
        if not (candidate.startswith("[") and candidate.endswith("]")):
            raise ValueError("ipv6_brackets")
        candidate = candidate[1:-1]

    candidate = candidate.rstrip(".")
    try:
        return ip_address(candidate).compressed
    except ValueError:
        pass

    if ":" in candidate:
        raise ValueError("port")
    if len(candidate) > 253:
        raise ValueError("too_long")
    labels = candidate.split(".")
    if any(not HOST_LABEL_PATTERN.fullmatch(label) for label in labels):
        raise ValueError("hostname")
    return candidate


def normalize_url_host(host: str | None) -> str | None:
    if not host:
        return None
    candidate = host.strip().lower().rstrip(".")
    try:
        return ip_address(candidate).compressed
    except ValueError:
        return candidate


def is_local_host(host: str | None) -> bool:
    candidate = normalize_url_host(host)
    if not candidate:
        return False
    if candidate in LOCAL_HOSTS or candidate.endswith(".localhost"):
        return True
    try:
        parsed = ip_address(candidate)
    except ValueError:
        return False
    return parsed.is_loopback or parsed.is_unspecified


def parse_bool(value: str | None, field: str, issues: list[dict[str, object]]) -> bool | None:
    if value is None or not value.strip():
        return None
    normalized = value.strip().lower()
    if normalized not in BOOL_VALUES:
        issues.append(
            issue(
                "invalid_boolean",
                field,
                "Boolean setting must use true/false, yes/no, on/off, or 1/0.",
            )
        )
        return None
    return BOOL_VALUES[normalized]


def parse_absolute_url(
    value: str | None,
    *,
    field: str,
    issues: list[dict[str, object]],
    code_prefix: str,
) -> SplitResult | None:
    if value is None or not value.strip():
        issues.append(
            issue(
                "missing_required_setting",
                field,
                "Required deployment setting is missing.",
            )
        )
        return None

    parsed = urlsplit(value.strip())
    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        issues.append(
            issue(
                f"{code_prefix}_malformed",
                field,
                "URL must be an absolute http(s) URL.",
            )
        )
        return None
    if parsed.username or parsed.password or parsed.query or parsed.fragment:
        issues.append(
            issue(
                f"{code_prefix}_malformed",
                field,
                "URL must not include credentials, query, or fragment.",
            )
        )
    return parsed


def validate_deployment_profiles(env: Mapping[str, str], issues: list[dict[str, object]]) -> None:
    backend_environment = env.get("ENVIRONMENT", "").strip().lower()
    if backend_environment not in DEPLOYMENT_BACKEND_ENVIRONMENTS:
        issues.append(
            issue(
                "not_deployment_environment",
                "ENVIRONMENT",
                "Backend ENVIRONMENT must be production or staging for deployment readiness.",
            )
        )

    frontend_environment = env.get("NEXT_PUBLIC_APP_ENV", "").strip().lower()
    if frontend_environment not in DEPLOYMENT_FRONTEND_ENVIRONMENTS:
        issues.append(
            issue(
                "not_deployment_environment",
                "NEXT_PUBLIC_APP_ENV",
                "Frontend NEXT_PUBLIC_APP_ENV must be production or staging for deployment readiness.",
            )
        )


def validate_secrets(env: Mapping[str, str], issues: list[dict[str, object]]) -> None:
    secret_key = env.get("SECRET_KEY", "")
    if not secret_key.strip():
        issues.append(
            issue(
                "missing_required_setting",
                "SECRET_KEY",
                "Backend SECRET_KEY must be supplied through deployment secret management.",
            )
        )
    elif secret_key.strip().lower() in DEFAULT_SECRET_VALUES:
        issues.append(
            issue(
                "default_secret",
                "SECRET_KEY",
                "Backend SECRET_KEY uses a documented default placeholder.",
            )
        )

    field_encryption_key = env.get("FIELD_ENCRYPTION_KEY", "")
    if not field_encryption_key.strip():
        issues.append(
            issue(
                "missing_required_setting",
                "FIELD_ENCRYPTION_KEY",
                "Backend FIELD_ENCRYPTION_KEY must be supplied through deployment secret management.",
            )
        )
    elif field_encryption_key.strip().lower() in DEFAULT_SECRET_VALUES:
        issues.append(
            issue(
                "default_secret",
                "FIELD_ENCRYPTION_KEY",
                "Backend FIELD_ENCRYPTION_KEY uses a documented default placeholder.",
            )
        )

    session_secret = env.get("SESSION_SECRET")
    if session_secret is not None and session_secret.strip().lower() in DEFAULT_SECRET_VALUES:
        issues.append(
            issue(
                "default_secret",
                "SESSION_SECRET",
                "Frontend SESSION_SECRET uses a documented default placeholder.",
            )
        )


def validate_cookie_settings(env: Mapping[str, str], issues: list[dict[str, object]]) -> None:
    secure = parse_bool(env.get("SESSION_COOKIE_SECURE"), "SESSION_COOKIE_SECURE", issues)
    if secure is not True:
        issues.append(
            issue(
                "insecure_session_cookie",
                "SESSION_COOKIE_SECURE",
                "Deployment bundles must explicitly set secure session cookies.",
            )
        )

    same_site = env.get("SESSION_COOKIE_SAMESITE", "lax").strip().lower()
    if same_site not in {"lax", "strict", "none"}:
        issues.append(
            issue(
                "invalid_session_cookie_samesite",
                "SESSION_COOKIE_SAMESITE",
                "Session cookie SameSite must be lax, strict, or none.",
            )
        )
    elif same_site == "none" and secure is not True:
        issues.append(
            issue(
                "samesite_none_requires_secure_cookie",
                "SESSION_COOKIE_SAMESITE",
                "SameSite none requires secure session cookies.",
            )
        )


def validate_cors(env: Mapping[str, str], issues: list[dict[str, object]]) -> list[SplitResult]:
    origins = split_csv(env.get("BACKEND_CORS_ORIGINS"))
    parsed_origins: list[SplitResult] = []
    if not origins:
        issues.append(
            issue(
                "missing_required_setting",
                "BACKEND_CORS_ORIGINS",
                "Deployment bundles must include approved frontend CORS origins.",
            )
        )
        return parsed_origins

    for origin in origins:
        if "*" in origin:
            issues.append(
                issue(
                    "wildcard_cors_origin",
                    "BACKEND_CORS_ORIGINS",
                    "Credentialed deployment CORS origins must not contain wildcards.",
                )
            )
            continue
        parsed = parse_absolute_url(
            origin,
            field="BACKEND_CORS_ORIGINS",
            issues=issues,
            code_prefix="cors_origin",
        )
        if parsed is None:
            continue
        if parsed.path or parsed.query or parsed.fragment or parsed.username or parsed.password:
            issues.append(
                issue(
                    "cors_origin_malformed",
                    "BACKEND_CORS_ORIGINS",
                    "CORS entries must be origins only, without path, credentials, query, or fragment.",
                )
            )
        if parsed.scheme != "https":
            issues.append(
                issue(
                    "non_https_cors_origin",
                    "BACKEND_CORS_ORIGINS",
                    "Deployment CORS origins must use HTTPS.",
                )
            )
        if is_local_host(parsed.hostname):
            issues.append(
                issue(
                    "localhost_cors_origin",
                    "BACKEND_CORS_ORIGINS",
                    "Deployment CORS origins must not point to localhost or loopback.",
                )
            )
        parsed_origins.append(parsed)
    return parsed_origins


def validate_allowed_hosts(env: Mapping[str, str], issues: list[dict[str, object]]) -> set[str]:
    hosts = split_csv(env.get("BACKEND_ALLOWED_HOSTS"))
    normalized_hosts: set[str] = set()
    if not hosts:
        issues.append(
            issue(
                "missing_allowed_hosts",
                "BACKEND_ALLOWED_HOSTS",
                "Deployment bundles must set explicit backend allowed hosts.",
            )
        )
        return normalized_hosts

    for host in hosts:
        if "*" in host:
            issues.append(
                issue(
                    "wildcard_allowed_host",
                    "BACKEND_ALLOWED_HOSTS",
                    "Backend allowed hosts must not contain wildcards.",
                )
            )
            continue
        try:
            normalized = normalize_allowed_host(host)
        except ValueError:
            issues.append(
                issue(
                    "malformed_allowed_host",
                    "BACKEND_ALLOWED_HOSTS",
                    "Backend allowed hosts must be hostnames or IP literals without scheme, path, or port.",
                )
            )
            continue
        if is_local_host(normalized):
            issues.append(
                issue(
                    "localhost_allowed_host",
                    "BACKEND_ALLOWED_HOSTS",
                    "Deployment allowed hosts must not point to localhost or loopback.",
                )
            )
        normalized_hosts.add(normalized)
    return normalized_hosts


def validate_frontend_api_url(
    env: Mapping[str, str],
    issues: list[dict[str, object]],
    allowed_hosts: set[str],
) -> None:
    parsed = parse_absolute_url(
        env.get("NEXT_PUBLIC_API_URL"),
        field="NEXT_PUBLIC_API_URL",
        issues=issues,
        code_prefix="frontend_api_url",
    )
    if parsed is None:
        return
    if parsed.scheme != "https":
        issues.append(
            issue(
                "frontend_api_url_non_https",
                "NEXT_PUBLIC_API_URL",
                "Frontend API URL must use HTTPS for deployment bundles.",
            )
        )
    if is_local_host(parsed.hostname):
        issues.append(
            issue(
                "frontend_api_url_localhost",
                "NEXT_PUBLIC_API_URL",
                "Frontend API URL must not point to localhost or loopback.",
            )
        )

    normalized_path = parsed.path.rstrip("/")
    if normalized_path not in {"", "/api/v1"}:
        issues.append(
            issue(
                "frontend_api_url_path",
                "NEXT_PUBLIC_API_URL",
                "Frontend API URL must be a backend origin or that origin plus /api/v1.",
            )
        )

    api_host = normalize_url_host(parsed.hostname)
    if api_host and allowed_hosts and api_host not in allowed_hosts:
        issues.append(
            issue(
                "frontend_api_host_not_allowed",
                "NEXT_PUBLIC_API_URL",
                "Frontend API URL host must be present in BACKEND_ALLOWED_HOSTS.",
            )
        )


def validate_docs_setting(
    env: Mapping[str, str],
    issues: list[dict[str, object]],
    *,
    allow_api_docs: bool,
) -> None:
    docs_enabled = parse_bool(env.get("API_DOCS_ENABLED"), "API_DOCS_ENABLED", issues)
    if docs_enabled is True and not allow_api_docs:
        issues.append(
            issue(
                "docs_enabled_without_override",
                "API_DOCS_ENABLED",
                "Runtime docs and OpenAPI must stay disabled unless explicitly approved for this validation run.",
            )
        )


def validate_rate_limit_backend(env: Mapping[str, str], issues: list[dict[str, object]]) -> None:
    backend = env.get("AUTH_LOGIN_RATE_LIMIT_BACKEND", "auto").strip().lower()
    if backend not in {"auto", "memory", "database"}:
        issues.append(
            issue(
                "invalid_rate_limit_backend",
                "AUTH_LOGIN_RATE_LIMIT_BACKEND",
                "Login rate-limit backend must be auto, database, or memory.",
            )
        )
        return
    if backend == "memory":
        issues.append(
            issue(
                "memory_rate_limit_backend",
                "AUTH_LOGIN_RATE_LIMIT_BACKEND",
                "Memory login rate limiting is not safe for deployment bundles.",
            )
        )


def redacted_summary(
    env: Mapping[str, str],
    *,
    source: str,
    allow_api_docs: bool,
) -> dict[str, object]:
    return {
        "api_docs_override": allow_api_docs,
        "backend_allowed_host_count": len(split_csv(env.get("BACKEND_ALLOWED_HOSTS"))),
        "backend_cors_origin_count": len(split_csv(env.get("BACKEND_CORS_ORIGINS"))),
        "environment": env.get("ENVIRONMENT", "<missing>").strip().lower() or "<missing>",
        "frontend_environment": env.get("NEXT_PUBLIC_APP_ENV", "<missing>").strip().lower()
        or "<missing>",
        "has_frontend_api_url": bool(env.get("NEXT_PUBLIC_API_URL", "").strip()),
        "redacted": True,
        "secret_key": redact_state(env.get("SECRET_KEY")),
        "session_secret": redact_state(env.get("SESSION_SECRET")),
        "source": source,
    }


def evaluate(args: argparse.Namespace) -> dict[str, object]:
    env, issues, source = load_environment(args)
    allow_api_docs = bool(args.allow_api_docs)

    validate_deployment_profiles(env, issues)
    validate_secrets(env, issues)
    validate_cookie_settings(env, issues)
    validate_rate_limit_backend(env, issues)
    validate_docs_setting(env, issues, allow_api_docs=allow_api_docs)
    validate_cors(env, issues)
    allowed_hosts = validate_allowed_hosts(env, issues)
    validate_frontend_api_url(env, issues, allowed_hosts)

    return {
        "issues": issues,
        "ok": not issues,
        "schema_version": SCHEMA_VERSION,
        "summary": redacted_summary(env, source=source, allow_api_docs=allow_api_docs),
    }


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(
            "Validate redacted staging/production backend and frontend deployment "
            "configuration before deployment approval."
        )
    )
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument(
        "--env-file",
        type=Path,
        help="dotenv-style backend/frontend deployment bundle to validate.",
    )
    source.add_argument(
        "--from-current-env",
        action="store_true",
        help="validate the current process environment instead of an env file.",
    )
    parser.add_argument(
        "--allow-api-docs",
        action="store_true",
        help="allow API_DOCS_ENABLED=true only when release approval explicitly permits runtime docs/OpenAPI.",
    )
    parser.add_argument("--json", action="store_true", help="Emit stable redacted JSON output.")
    return parser


def emit_result(payload: Mapping[str, object], *, as_json: bool) -> None:
    if as_json:
        print(stable_json(payload), end="")
        return

    if payload["ok"]:
        print("Deployment config readiness passed. Output is redacted.")
        return

    print("Deployment config readiness failed. Output is redacted.", file=sys.stderr)
    for raw_issue in payload["issues"]:
        if not isinstance(raw_issue, Mapping):
            continue
        print(
            f"- {raw_issue.get('field')}: {raw_issue.get('code')}: {raw_issue.get('message')}",
            file=sys.stderr,
        )


def emit_error(error: DeploymentConfigReadinessError, *, as_json: bool) -> None:
    payload = {
        "error": {
            "code": error.code,
            "message": error.message,
        },
        "ok": False,
        "schema_version": SCHEMA_VERSION,
    }
    if as_json:
        print(stable_json(payload), end="")
        return
    print(error.message, file=sys.stderr)


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        payload = evaluate(args)
    except DeploymentConfigReadinessError as exc:
        emit_error(exc, as_json=args.json)
        return 1

    emit_result(payload, as_json=args.json)
    return 0 if payload["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
