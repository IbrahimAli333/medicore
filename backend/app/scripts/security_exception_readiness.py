from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any, Mapping, Sequence


DEFAULT_REPO_ROOT = Path(__file__).resolve().parents[3]
DEFAULT_REGISTER_PATH = Path("docs/runbooks/security-advisory-exception-register.json")
DEFAULT_MAKEFILE_PATH = Path("Makefile")
DEFAULT_TRIVYIGNORE_PATH = Path(".trivyignore")
SCHEMA_VERSION = "hospital-system-security-advisory-exception-register-v1"
ACTIVE_SOURCE_TO_PATH = {
    "pip-audit": "Makefile",
    "trivy": ".trivyignore",
}
REQUIRED_FIELDS = (
    "id",
    "advisory_ids",
    "source_tool",
    "package",
    "component",
    "reason",
    "scope",
    "mitigation",
    "owner",
    "revisit_condition",
)
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
ADVISORY_ID_RE = re.compile(
    r"^(?:CVE-\d{4}-\d+|GHSA-[a-z0-9]{4}-[a-z0-9]{4}-[a-z0-9]{4}|PYSEC-\d{4}-\d+)$",
    re.IGNORECASE,
)
PIP_AUDIT_IGNORE_RE = re.compile(r"--ignore-vuln\s+([A-Za-z0-9][A-Za-z0-9_.:-]*)")


def stable_json(payload: Mapping[str, Any]) -> str:
    return json.dumps(payload, indent=2, sort_keys=True) + "\n"


def make_issue(
    code: str,
    message: str,
    *,
    advisory_id: str | None = None,
    entry_id: str | None = None,
    field: str | None = None,
    path: str | None = None,
    source_tool: str | None = None,
) -> dict[str, str]:
    issue = {"code": code, "message": message}
    optional_fields = {
        "advisory_id": advisory_id,
        "entry_id": entry_id,
        "field": field,
        "path": path,
        "source_tool": source_tool,
    }
    issue.update({key: value for key, value in optional_fields.items() if value is not None})
    return issue


def issue_sort_key(issue: Mapping[str, str]) -> tuple[str, str, str, str, str]:
    return (
        issue.get("code", ""),
        issue.get("source_tool", ""),
        issue.get("entry_id", ""),
        issue.get("advisory_id", ""),
        issue.get("field", ""),
    )


def resolve_path(repo_root: Path, path: Path) -> Path:
    return path if path.is_absolute() else repo_root / path


def read_text_file(path: Path, *, label: str) -> tuple[str | None, list[dict[str, str]]]:
    if not path.is_file():
        return None, [
            make_issue(
                "missing_file",
                f"Missing {label}: {path.as_posix()}",
                path=path.as_posix(),
            )
        ]
    return path.read_text(encoding="utf-8"), []


def parse_json_register(path: Path) -> tuple[dict[str, Any] | None, list[dict[str, str]]]:
    raw, issues = read_text_file(path, label="security advisory exception register")
    if raw is None:
        return None, issues
    try:
        data = json.loads(raw)
    except json.JSONDecodeError as exc:
        return None, [
            make_issue(
                "invalid_json",
                f"Invalid JSON in security advisory exception register: {exc.msg}",
                path=path.as_posix(),
            )
        ]
    if not isinstance(data, dict):
        return None, [
            make_issue(
                "invalid_register",
                "Security advisory exception register JSON must be an object.",
                path=path.as_posix(),
            )
        ]
    return data, []


def parse_pip_audit_ignores(path: Path) -> tuple[set[str], list[dict[str, str]]]:
    text, issues = read_text_file(path, label="Makefile")
    if text is None:
        return set(), issues
    return set(PIP_AUDIT_IGNORE_RE.findall(text)), []


def parse_trivyignore(path: Path) -> tuple[set[str], list[dict[str, str]]]:
    text, issues = read_text_file(path, label=".trivyignore")
    if text is None:
        return set(), issues

    advisories: set[str] = set()
    for line_number, line in enumerate(text.splitlines(), start=1):
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        advisory_id = stripped.split()[0]
        if not ADVISORY_ID_RE.fullmatch(advisory_id):
            issues.append(
                make_issue(
                    "invalid_trivyignore_entry",
                    f".trivyignore line {line_number} is not a recognized advisory id.",
                    advisory_id=advisory_id,
                    path=path.as_posix(),
                    source_tool="trivy",
                )
            )
            continue
        advisories.add(advisory_id)
    return advisories, issues


def is_non_empty_string(value: object) -> bool:
    return isinstance(value, str) and bool(value.strip())


def validate_entry_metadata(entry: object, index: int) -> tuple[dict[str, Any] | None, list[dict[str, str]]]:
    issues: list[dict[str, str]] = []
    entry_id = f"<entry {index}>"
    if not isinstance(entry, dict):
        return None, [
            make_issue(
                "invalid_register_entry",
                "Security advisory exception register entries must be objects.",
                entry_id=entry_id,
            )
        ]

    if is_non_empty_string(entry.get("id")):
        entry_id = str(entry["id"])

    for field in REQUIRED_FIELDS:
        value = entry.get(field)
        if field == "advisory_ids":
            if not isinstance(value, list) or not value:
                issues.append(
                    make_issue(
                        "missing_metadata",
                        "Register entry must include a non-empty advisory_ids list.",
                        entry_id=entry_id,
                        field=field,
                    )
                )
            continue
        if not is_non_empty_string(value):
            issues.append(
                make_issue(
                    "missing_metadata",
                    f"Register entry must include non-empty {field}.",
                    entry_id=entry_id,
                    field=field,
                )
            )

    advisory_ids = entry.get("advisory_ids")
    if isinstance(advisory_ids, list):
        for advisory_id in advisory_ids:
            if not is_non_empty_string(advisory_id):
                issues.append(
                    make_issue(
                        "invalid_advisory_id",
                        "Register advisory_ids entries must be non-empty strings.",
                        entry_id=entry_id,
                        field="advisory_ids",
                    )
                )
                continue
            if not ADVISORY_ID_RE.fullmatch(advisory_id):
                issues.append(
                    make_issue(
                        "invalid_advisory_id",
                        "Register advisory_id is not a recognized advisory id.",
                        advisory_id=advisory_id,
                        entry_id=entry_id,
                        field="advisory_ids",
                    )
                )

    documentation_only = entry.get("documentation_only", False)
    if not isinstance(documentation_only, bool):
        issues.append(
            make_issue(
                "invalid_metadata",
                "documentation_only must be a boolean when present.",
                entry_id=entry_id,
                field="documentation_only",
            )
        )

    if not any(is_non_empty_string(entry.get(field)) for field in ("created", "updated", "project_phase")):
        issues.append(
            make_issue(
                "missing_metadata",
                "Register entry must include created, updated, or project_phase metadata.",
                entry_id=entry_id,
                field="created|updated|project_phase",
            )
        )

    for field in ("created", "updated"):
        value = entry.get(field)
        if value is not None and (not isinstance(value, str) or not DATE_RE.fullmatch(value)):
            issues.append(
                make_issue(
                    "invalid_metadata",
                    f"Register entry {field} must be YYYY-MM-DD when present.",
                    entry_id=entry_id,
                    field=field,
                )
            )

    source_tool = entry.get("source_tool")
    if is_non_empty_string(source_tool):
        source_tool_value = str(source_tool)
        if source_tool_value not in ACTIVE_SOURCE_TO_PATH and documentation_only is not True:
            issues.append(
                make_issue(
                    "unsupported_source_tool",
                    "Non-documentation-only register entry source_tool is not actively validated.",
                    entry_id=entry_id,
                    field="source_tool",
                    source_tool=source_tool_value,
                )
            )

    return entry, issues


def validate_register(data: Mapping[str, Any]) -> tuple[list[dict[str, Any]], list[dict[str, str]]]:
    issues: list[dict[str, str]] = []
    schema_version = data.get("schema_version")
    if schema_version != SCHEMA_VERSION:
        issues.append(
            make_issue(
                "invalid_register",
                f"Register schema_version must be {SCHEMA_VERSION}.",
                field="schema_version",
            )
        )

    entries_raw = data.get("entries")
    if not isinstance(entries_raw, list):
        return [], issues + [
            make_issue(
                "invalid_register",
                "Security advisory exception register must include an entries list.",
                field="entries",
            )
        ]

    entries: list[dict[str, Any]] = []
    seen_entry_ids: set[str] = set()
    seen_advisories: set[tuple[str, str]] = set()
    for index, entry_raw in enumerate(entries_raw, start=1):
        entry, entry_issues = validate_entry_metadata(entry_raw, index)
        issues.extend(entry_issues)
        if entry is None:
            continue

        entry_id = str(entry.get("id", f"<entry {index}>"))
        if entry_id in seen_entry_ids:
            issues.append(
                make_issue(
                    "duplicate_register_entry",
                    "Register entry id must be unique.",
                    entry_id=entry_id,
                    field="id",
                )
            )
        seen_entry_ids.add(entry_id)

        source_tool = entry.get("source_tool")
        advisory_ids = entry.get("advisory_ids")
        if isinstance(source_tool, str) and isinstance(advisory_ids, list):
            for advisory_id in advisory_ids:
                if not isinstance(advisory_id, str):
                    continue
                key = (source_tool, advisory_id)
                if key in seen_advisories:
                    issues.append(
                        make_issue(
                            "duplicate_register_advisory",
                            "Register advisory id must be unique for a source_tool.",
                            advisory_id=advisory_id,
                            entry_id=entry_id,
                            source_tool=source_tool,
                        )
                    )
                seen_advisories.add(key)

        entries.append(entry)

    return entries, issues


def register_advisories_by_source(entries: Sequence[Mapping[str, Any]]) -> dict[str, set[str]]:
    result = {source_tool: set() for source_tool in ACTIVE_SOURCE_TO_PATH}
    for entry in entries:
        if entry.get("documentation_only") is True:
            continue
        source_tool = entry.get("source_tool")
        advisory_ids = entry.get("advisory_ids")
        if source_tool not in result or not isinstance(advisory_ids, list):
            continue
        for advisory_id in advisory_ids:
            if isinstance(advisory_id, str):
                result[source_tool].add(advisory_id)
    return result


def active_suppressions(args: argparse.Namespace) -> tuple[dict[str, set[str]], list[dict[str, str]]]:
    makefile_path = resolve_path(args.repo_root, args.makefile)
    trivyignore_path = resolve_path(args.repo_root, args.trivyignore)

    pip_audit_ignores, pip_issues = parse_pip_audit_ignores(makefile_path)
    trivy_ignores, trivy_issues = parse_trivyignore(trivyignore_path)

    return {
        "pip-audit": pip_audit_ignores,
        "trivy": trivy_ignores,
    }, pip_issues + trivy_issues


def validate_drift(
    *,
    active_by_source: Mapping[str, set[str]],
    register_by_source: Mapping[str, set[str]],
) -> list[dict[str, str]]:
    issues: list[dict[str, str]] = []
    for source_tool, source_path in ACTIVE_SOURCE_TO_PATH.items():
        active = active_by_source.get(source_tool, set())
        documented = register_by_source.get(source_tool, set())

        for advisory_id in sorted(active - documented):
            issues.append(
                make_issue(
                    "undocumented_suppression",
                    f"{source_tool} suppression is not documented in the exception register.",
                    advisory_id=advisory_id,
                    path=source_path,
                    source_tool=source_tool,
                )
            )

        for advisory_id in sorted(documented - active):
            issues.append(
                make_issue(
                    "stale_register_advisory",
                    f"Register documents a {source_tool} suppression that is no longer active.",
                    advisory_id=advisory_id,
                    path=source_path,
                    source_tool=source_tool,
                )
            )

    return issues


def evaluate(args: argparse.Namespace) -> dict[str, Any]:
    register_path = resolve_path(args.repo_root, args.register)
    data, issues = parse_json_register(register_path)
    entries: list[dict[str, Any]] = []
    if data is not None:
        entries, register_issues = validate_register(data)
        issues.extend(register_issues)

    active_by_source, active_issues = active_suppressions(args)
    issues.extend(active_issues)
    register_by_source = register_advisories_by_source(entries)
    issues.extend(
        validate_drift(
            active_by_source=active_by_source,
            register_by_source=register_by_source,
        )
    )

    sorted_issues = sorted(issues, key=issue_sort_key)
    return {
        "active_suppressions": {
            source_tool: sorted(advisory_ids)
            for source_tool, advisory_ids in sorted(active_by_source.items())
        },
        "issues": sorted_issues,
        "ok": not sorted_issues,
        "register": register_path.relative_to(args.repo_root).as_posix()
        if register_path.is_relative_to(args.repo_root)
        else register_path.as_posix(),
    }


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(
            "Validate that temporary pip-audit and Trivy advisory suppressions "
            "are documented in the security advisory exception register."
        )
    )
    parser.add_argument(
        "--repo-root",
        type=Path,
        default=DEFAULT_REPO_ROOT,
        help="repository root; defaults to this script's repository",
    )
    parser.add_argument(
        "--register",
        type=Path,
        default=DEFAULT_REGISTER_PATH,
        help="exception register path relative to the repository root",
    )
    parser.add_argument(
        "--makefile",
        type=Path,
        default=DEFAULT_MAKEFILE_PATH,
        help="Makefile path relative to the repository root",
    )
    parser.add_argument(
        "--trivyignore",
        type=Path,
        default=DEFAULT_TRIVYIGNORE_PATH,
        help=".trivyignore path relative to the repository root",
    )
    parser.add_argument("--json", action="store_true", help="Emit stable JSON output.")
    return parser


def emit_result(payload: Mapping[str, Any], *, as_json: bool) -> None:
    if as_json:
        print(stable_json(payload), end="")
        return

    if payload["ok"]:
        print("Security advisory exception register is in sync.")
        return

    print("Security advisory exception register drift found:", file=sys.stderr)
    for issue in payload["issues"]:
        parts = [issue["code"]]
        if "source_tool" in issue:
            parts.append(issue["source_tool"])
        if "advisory_id" in issue:
            parts.append(issue["advisory_id"])
        if "entry_id" in issue:
            parts.append(issue["entry_id"])
        if "field" in issue:
            parts.append(issue["field"])
        print(": ".join(parts), file=sys.stderr)


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    args.repo_root = args.repo_root.resolve()

    payload = evaluate(args)
    emit_result(payload, as_json=args.json)
    return 0 if payload["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
