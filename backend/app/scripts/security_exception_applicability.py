from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any, Mapping, Sequence

from app.scripts import security_exception_readiness


DEFAULT_REPO_ROOT = Path(__file__).resolve().parents[3]
DEFAULT_PIP_AUDIT_JSON_PATH = Path(
    "artifacts/security/production-runtime-pip-audit.unsuppressed.json"
)
DEFAULT_TRIVY_JSON_PATH = Path(
    "artifacts/security/backend-container-trivy-unsuppressed.json"
)
DEFAULT_PRODUCTION_PIP_AUDIT_VARIABLE = "PRODUCTION_RUNTIME_PIP_AUDIT_IGNORES"
HIGH_OR_CRITICAL = {"HIGH", "CRITICAL"}
MAKE_VARIABLE_RE_TEMPLATE = r"^{name}\s*(?:\?=|:=|=)\s*(?P<body>.*)$"


def stable_json(payload: Mapping[str, Any]) -> str:
    return json.dumps(payload, indent=2, sort_keys=True) + "\n"


def make_issue(code: str, message: str, **fields: object) -> dict[str, Any]:
    issue: dict[str, Any] = {"code": code, "message": message}
    for key, value in fields.items():
        if value is None:
            continue
        if isinstance(value, set):
            issue[key] = sorted(value)
        else:
            issue[key] = value
    return issue


def issue_sort_key(issue: Mapping[str, Any]) -> tuple[str, str, str, str, str]:
    def stringify(value: object) -> str:
        if isinstance(value, list):
            return ",".join(str(item) for item in value)
        return "" if value is None else str(value)

    return (
        stringify(issue.get("code")),
        stringify(issue.get("source_tool")),
        stringify(issue.get("advisory_id")),
        stringify(issue.get("package")),
        stringify(issue.get("found_advisory_ids")),
    )


def resolve_path(repo_root: Path, path: Path) -> Path:
    return path if path.is_absolute() else repo_root / path


def display_path(repo_root: Path, path: Path) -> str:
    try:
        return path.relative_to(repo_root).as_posix()
    except ValueError:
        return path.as_posix()


def read_json_file(path: Path, *, label: str) -> tuple[Any | None, list[dict[str, Any]]]:
    if not path.is_file():
        return None, [
            make_issue(
                "missing_file",
                f"Missing {label}: {path.as_posix()}",
                path=path.as_posix(),
            )
        ]
    try:
        return json.loads(path.read_text(encoding="utf-8")), []
    except json.JSONDecodeError as exc:
        return None, [
            make_issue(
                "invalid_json",
                f"Invalid JSON in {label}: {exc.msg}",
                path=path.as_posix(),
            )
        ]


def parse_make_variable_ignores(
    path: Path,
    *,
    variable_name: str,
) -> tuple[set[str], list[dict[str, Any]]]:
    text, issues = security_exception_readiness.read_text_file(path, label="Makefile")
    if text is None:
        return set(), issues

    pattern = re.compile(
        MAKE_VARIABLE_RE_TEMPLATE.format(name=re.escape(variable_name))
    )
    lines = text.splitlines()
    for index, line in enumerate(lines):
        match = pattern.match(line)
        if match is None:
            continue

        body_parts = [match.group("body")]
        cursor = index
        while body_parts[-1].rstrip().endswith("\\") and cursor + 1 < len(lines):
            cursor += 1
            body_parts.append(lines[cursor])

        body = "\n".join(body_parts)
        return set(security_exception_readiness.PIP_AUDIT_IGNORE_RE.findall(body)), []

    return set(), [
        make_issue(
            "missing_make_variable",
            f"Makefile does not define {variable_name}.",
            field=variable_name,
            path=path.as_posix(),
            source_tool="pip-audit",
        )
    ]


def load_active_register(
    register_path: Path,
) -> tuple[dict[str, set[str]], list[dict[str, Any]]]:
    data, issues = security_exception_readiness.parse_json_register(register_path)
    entries: list[dict[str, Any]] = []
    if data is not None:
        entries, register_issues = security_exception_readiness.validate_register(data)
        issues.extend(register_issues)
    return security_exception_readiness.register_advisories_by_source(entries), issues


def collect_pip_audit_findings(
    path: Path,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    data, issues = read_json_file(path, label="production runtime pip-audit JSON")
    if data is None:
        return [], issues
    if not isinstance(data, dict):
        return [], [
            make_issue(
                "invalid_pip_audit_json",
                "pip-audit JSON must be an object.",
                path=path.as_posix(),
                source_tool="pip-audit",
            )
        ]

    dependencies = data.get("dependencies")
    if not isinstance(dependencies, list):
        return [], [
            make_issue(
                "invalid_pip_audit_json",
                "pip-audit JSON must include a dependencies list.",
                path=path.as_posix(),
                source_tool="pip-audit",
            )
        ]

    findings: list[dict[str, Any]] = []
    for dependency in dependencies:
        if not isinstance(dependency, dict):
            issues.append(
                make_issue(
                    "invalid_pip_audit_json",
                    "pip-audit dependency entries must be objects.",
                    path=path.as_posix(),
                    source_tool="pip-audit",
                )
            )
            continue

        package = dependency.get("name")
        version = dependency.get("version")
        vulns = dependency.get("vulns", [])
        if not isinstance(vulns, list):
            issues.append(
                make_issue(
                    "invalid_pip_audit_json",
                    "pip-audit dependency vulns must be a list.",
                    package=str(package) if package is not None else None,
                    path=path.as_posix(),
                    source_tool="pip-audit",
                )
            )
            continue

        for vuln in vulns:
            if not isinstance(vuln, dict):
                issues.append(
                    make_issue(
                        "invalid_pip_audit_json",
                        "pip-audit vulnerability entries must be objects.",
                        package=str(package) if package is not None else None,
                        path=path.as_posix(),
                        source_tool="pip-audit",
                    )
                )
                continue

            advisory_id = vuln.get("id")
            if not isinstance(advisory_id, str) or not advisory_id.strip():
                issues.append(
                    make_issue(
                        "invalid_pip_audit_json",
                        "pip-audit vulnerability entries must include an id.",
                        package=str(package) if package is not None else None,
                        path=path.as_posix(),
                        source_tool="pip-audit",
                    )
                )
                continue

            aliases_raw = vuln.get("aliases", [])
            aliases = (
                sorted(alias for alias in aliases_raw if isinstance(alias, str) and alias)
                if isinstance(aliases_raw, list)
                else []
            )
            advisory_ids = sorted({advisory_id, *aliases})
            findings.append(
                {
                    "advisory_id": advisory_id,
                    "found_advisory_ids": advisory_ids,
                    "package": str(package) if package is not None else "",
                    "version": str(version) if version is not None else "",
                }
            )

    return findings, issues


def collect_trivy_findings(path: Path) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    data, issues = read_json_file(path, label="Trivy JSON")
    if data is None:
        return [], issues
    if not isinstance(data, dict):
        return [], [
            make_issue(
                "invalid_trivy_json",
                "Trivy JSON must be an object.",
                path=path.as_posix(),
                source_tool="trivy",
            )
        ]

    results = data.get("Results")
    if not isinstance(results, list):
        return [], [
            make_issue(
                "invalid_trivy_json",
                "Trivy JSON must include a Results list.",
                path=path.as_posix(),
                source_tool="trivy",
            )
        ]

    findings: list[dict[str, Any]] = []
    for result in results:
        if not isinstance(result, dict):
            issues.append(
                make_issue(
                    "invalid_trivy_json",
                    "Trivy Results entries must be objects.",
                    path=path.as_posix(),
                    source_tool="trivy",
                )
            )
            continue

        target = str(result.get("Target", ""))
        vulnerabilities = result.get("Vulnerabilities", [])
        if vulnerabilities is None:
            continue
        if not isinstance(vulnerabilities, list):
            issues.append(
                make_issue(
                    "invalid_trivy_json",
                    "Trivy Vulnerabilities must be a list.",
                    path=path.as_posix(),
                    source_tool="trivy",
                )
            )
            continue

        for vulnerability in vulnerabilities:
            if not isinstance(vulnerability, dict):
                issues.append(
                    make_issue(
                        "invalid_trivy_json",
                        "Trivy vulnerability entries must be objects.",
                        path=path.as_posix(),
                        source_tool="trivy",
                    )
                )
                continue

            severity = str(vulnerability.get("Severity", "")).upper()
            if severity not in HIGH_OR_CRITICAL:
                continue
            advisory_id = vulnerability.get("VulnerabilityID")
            if not isinstance(advisory_id, str) or not advisory_id.strip():
                issues.append(
                    make_issue(
                        "invalid_trivy_json",
                        "Trivy vulnerability entries must include VulnerabilityID.",
                        path=path.as_posix(),
                        source_tool="trivy",
                    )
                )
                continue

            findings.append(
                {
                    "advisory_id": advisory_id,
                    "installed_version": str(vulnerability.get("InstalledVersion", "")),
                    "package": str(vulnerability.get("PkgName", "")),
                    "severity": severity,
                    "target": target,
                }
            )

    return findings, issues


def pip_finding_ids(findings: Sequence[Mapping[str, Any]]) -> set[str]:
    ids: set[str] = set()
    for finding in findings:
        found_advisory_ids = finding.get("found_advisory_ids", [])
        if isinstance(found_advisory_ids, list):
            ids.update(item for item in found_advisory_ids if isinstance(item, str))
    return ids


def trivy_finding_ids(findings: Sequence[Mapping[str, Any]]) -> set[str]:
    return {
        advisory_id
        for finding in findings
        if isinstance((advisory_id := finding.get("advisory_id")), str)
    }


def unique_pip_finding_summaries(
    findings: Sequence[Mapping[str, Any]]
) -> list[dict[str, Any]]:
    seen: set[tuple[str, str, str]] = set()
    summaries: list[dict[str, Any]] = []
    for finding in findings:
        advisory_id = str(finding.get("advisory_id", ""))
        package = str(finding.get("package", ""))
        version = str(finding.get("version", ""))
        key = (advisory_id, package, version)
        if key in seen:
            continue
        seen.add(key)
        summaries.append(
            {
                "advisory_id": advisory_id,
                "found_advisory_ids": finding.get("found_advisory_ids", []),
                "package": package,
                "version": version,
            }
        )
    return sorted(summaries, key=lambda item: (item["package"], item["advisory_id"]))


def unique_trivy_finding_summaries(
    findings: Sequence[Mapping[str, Any]]
) -> list[dict[str, Any]]:
    seen: set[tuple[str, str, str, str]] = set()
    summaries: list[dict[str, Any]] = []
    for finding in findings:
        advisory_id = str(finding.get("advisory_id", ""))
        package = str(finding.get("package", ""))
        installed_version = str(finding.get("installed_version", ""))
        severity = str(finding.get("severity", ""))
        key = (advisory_id, package, installed_version, severity)
        if key in seen:
            continue
        seen.add(key)
        summaries.append(
            {
                "advisory_id": advisory_id,
                "installed_version": installed_version,
                "package": package,
                "severity": severity,
            }
        )
    return sorted(summaries, key=lambda item: (item["advisory_id"], item["package"]))


def evaluate(args: argparse.Namespace) -> dict[str, Any]:
    repo_root = args.repo_root.resolve()
    register_path = resolve_path(repo_root, args.register)
    makefile_path = resolve_path(repo_root, args.makefile)
    trivyignore_path = resolve_path(repo_root, args.trivyignore)
    pip_audit_json_path = resolve_path(repo_root, args.pip_audit_json)
    trivy_json_path = resolve_path(repo_root, args.trivy_json)

    register_by_source, issues = load_active_register(register_path)
    production_pip_suppressions, pip_suppression_issues = parse_make_variable_ignores(
        makefile_path,
        variable_name=args.production_pip_audit_variable,
    )
    issues.extend(pip_suppression_issues)
    trivy_suppressions, trivyignore_issues = security_exception_readiness.parse_trivyignore(
        trivyignore_path
    )
    issues.extend(trivyignore_issues)

    pip_findings, pip_finding_issues = collect_pip_audit_findings(pip_audit_json_path)
    issues.extend(pip_finding_issues)
    trivy_findings, trivy_finding_issues = collect_trivy_findings(trivy_json_path)
    issues.extend(trivy_finding_issues)

    pip_found_ids = pip_finding_ids(pip_findings)
    trivy_found_ids = trivy_finding_ids(trivy_findings)
    registered_pip_ids = register_by_source.get("pip-audit", set())
    registered_trivy_ids = register_by_source.get("trivy", set())

    for advisory_id in sorted(production_pip_suppressions - pip_found_ids):
        issues.append(
            make_issue(
                "stale_pip_audit_suppression",
                "Production-runtime pip-audit suppression is no longer present in unsuppressed scanner findings.",
                advisory_id=advisory_id,
                path=display_path(repo_root, makefile_path),
                source_tool="pip-audit",
            )
        )

    for advisory_id in sorted(trivy_suppressions - trivy_found_ids):
        issues.append(
            make_issue(
                "stale_trivyignore_entry",
                ".trivyignore CVE is no longer present in unsuppressed Trivy HIGH/CRITICAL findings.",
                advisory_id=advisory_id,
                path=display_path(repo_root, trivyignore_path),
                source_tool="trivy",
            )
        )

    for finding in pip_findings:
        found_ids = set(finding.get("found_advisory_ids", []))
        if found_ids.isdisjoint(production_pip_suppressions):
            issues.append(
                make_issue(
                    "unsuppressed_pip_audit_finding",
                    "Production-runtime pip-audit finding is not listed in the production-runtime suppression source.",
                    advisory_id=finding.get("advisory_id"),
                    found_advisory_ids=sorted(found_ids),
                    package=finding.get("package"),
                    source_tool="pip-audit",
                    version=finding.get("version"),
                )
            )
        if found_ids.isdisjoint(registered_pip_ids):
            issues.append(
                make_issue(
                    "undocumented_pip_audit_finding",
                    "Production-runtime pip-audit finding is not documented in the active exception register.",
                    advisory_id=finding.get("advisory_id"),
                    found_advisory_ids=sorted(found_ids),
                    package=finding.get("package"),
                    source_tool="pip-audit",
                    version=finding.get("version"),
                )
            )

    for finding in trivy_findings:
        advisory_id = finding.get("advisory_id")
        if not isinstance(advisory_id, str):
            continue
        if advisory_id not in trivy_suppressions:
            issues.append(
                make_issue(
                    "unsuppressed_trivy_finding",
                    "Trivy HIGH/CRITICAL finding is not listed in .trivyignore.",
                    advisory_id=advisory_id,
                    package=finding.get("package"),
                    severity=finding.get("severity"),
                    source_tool="trivy",
                )
            )
        if advisory_id not in registered_trivy_ids:
            issues.append(
                make_issue(
                    "undocumented_trivy_finding",
                    "Trivy HIGH/CRITICAL finding is not documented in the active exception register.",
                    advisory_id=advisory_id,
                    package=finding.get("package"),
                    severity=finding.get("severity"),
                    source_tool="trivy",
                )
            )

    sorted_issues = sorted(issues, key=issue_sort_key)
    return {
        "applicable_suppressions": {
            "pip-audit": sorted(production_pip_suppressions & pip_found_ids),
            "trivy": sorted(trivy_suppressions & trivy_found_ids),
        },
        "found_advisory_ids": {
            "pip-audit": sorted(pip_found_ids),
            "trivy": sorted(trivy_found_ids),
        },
        "found_findings": {
            "pip-audit": unique_pip_finding_summaries(pip_findings),
            "trivy": unique_trivy_finding_summaries(trivy_findings),
        },
        "issues": sorted_issues,
        "ok": not sorted_issues,
        "register": display_path(repo_root, register_path),
        "scanner_files": {
            "pip-audit": display_path(repo_root, pip_audit_json_path),
            "trivy": display_path(repo_root, trivy_json_path),
        },
        "suppression_sources": {
            "pip-audit": {
                "advisory_ids": sorted(production_pip_suppressions),
                "path": display_path(repo_root, makefile_path),
                "variable": args.production_pip_audit_variable,
            },
            "trivy": {
                "advisory_ids": sorted(trivy_suppressions),
                "path": display_path(repo_root, trivyignore_path),
            },
        },
    }


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(
            "Validate that production-impacting pip-audit and Trivy suppressions "
            "still apply to unsuppressed structured scanner findings."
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
        default=security_exception_readiness.DEFAULT_REGISTER_PATH,
        help="exception register path relative to the repository root",
    )
    parser.add_argument(
        "--makefile",
        type=Path,
        default=security_exception_readiness.DEFAULT_MAKEFILE_PATH,
        help="Makefile path relative to the repository root",
    )
    parser.add_argument(
        "--trivyignore",
        type=Path,
        default=security_exception_readiness.DEFAULT_TRIVYIGNORE_PATH,
        help=".trivyignore path relative to the repository root",
    )
    parser.add_argument(
        "--pip-audit-json",
        type=Path,
        default=DEFAULT_PIP_AUDIT_JSON_PATH,
        help="unsuppressed production-runtime pip-audit JSON path",
    )
    parser.add_argument(
        "--trivy-json",
        type=Path,
        default=DEFAULT_TRIVY_JSON_PATH,
        help="unsuppressed Trivy HIGH/CRITICAL JSON path",
    )
    parser.add_argument(
        "--production-pip-audit-variable",
        default=DEFAULT_PRODUCTION_PIP_AUDIT_VARIABLE,
        help="Makefile variable containing production-runtime pip-audit suppressions",
    )
    parser.add_argument("--json", action="store_true", help="Emit stable JSON output.")
    return parser


def emit_result(payload: Mapping[str, Any], *, as_json: bool) -> None:
    if as_json:
        print(stable_json(payload), end="")
        return

    if payload["ok"]:
        print("Security exception applicability gate passed.")
        return

    print("Security exception applicability issues found:", file=sys.stderr)
    for issue in payload["issues"]:
        parts = [str(issue["code"])]
        for key in ("source_tool", "advisory_id", "package", "severity"):
            if key in issue:
                parts.append(str(issue[key]))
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
