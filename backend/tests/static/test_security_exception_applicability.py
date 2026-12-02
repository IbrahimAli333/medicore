from __future__ import annotations

import json
from pathlib import Path

from app.scripts import security_exception_applicability, security_exception_readiness


REPO_ROOT = Path(__file__).resolve().parents[3]


def write_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def write_json(path: Path, payload: object) -> None:
    write_text(path, json.dumps(payload, indent=2, sort_keys=True) + "\n")


def write_register(path: Path, entries: list[dict[str, object]]) -> None:
    write_json(
        path,
        {
            "entries": entries,
            "schema_version": security_exception_readiness.SCHEMA_VERSION,
            "updated": "2026-06-27",
        },
    )


def register_entry(
    *,
    advisory_ids: list[str],
    entry_id: str,
    source_tool: str,
) -> dict[str, object]:
    return {
        "advisory_ids": advisory_ids,
        "component": "test component",
        "created": "2026-06-27",
        "id": entry_id,
        "mitigation": "test mitigation",
        "owner": "Application/security owner",
        "package": "test-package",
        "project_phase": "test phase",
        "reason": "test reason",
        "revisit_condition": "test revisit condition",
        "scope": "test scope",
        "source_tool": source_tool,
        "updated": "2026-06-27",
    }


def write_minimal_repo(
    repo_root: Path,
    *,
    makefile: str,
    trivyignore: str,
    register_entries: list[dict[str, object]],
    pip_audit_json: object,
    trivy_json: object,
) -> None:
    write_text(repo_root / "Makefile", makefile)
    write_text(repo_root / ".trivyignore", trivyignore)
    write_register(
        repo_root / "docs/runbooks/security-advisory-exception-register.json",
        register_entries,
    )
    write_json(
        repo_root / "artifacts/security/production-runtime-pip-audit.unsuppressed.json",
        pip_audit_json,
    )
    write_json(
        repo_root / "artifacts/security/backend-container-trivy-unsuppressed.json",
        trivy_json,
    )


def evaluate_repo(repo_root: Path) -> dict[str, object]:
    return security_exception_applicability.evaluate(
        security_exception_applicability.build_parser().parse_args(
            ["--repo-root", str(repo_root)]
        )
    )


def issue_codes(payload: dict[str, object]) -> set[str]:
    issues = payload["issues"]
    assert isinstance(issues, list)
    return {issue["code"] for issue in issues if isinstance(issue, dict)}


def test_collect_pip_audit_findings_reads_ids_and_aliases(tmp_path: Path) -> None:
    path = tmp_path / "pip-audit.json"
    write_json(
        path,
        {
            "dependencies": [
                {
                    "name": "starlette",
                    "version": "0.49.3",
                    "vulns": [
                        {
                            "aliases": ["GHSA-wqp7-x3pw-xc5r", "CVE-2026-48818"],
                            "id": "PYSEC-2026-161",
                        }
                    ],
                }
            ]
        },
    )

    findings, issues = security_exception_applicability.collect_pip_audit_findings(
        path
    )

    assert issues == []
    assert len(findings) == 1
    assert findings[0]["advisory_id"] == "PYSEC-2026-161"
    assert set(findings[0]["found_advisory_ids"]) == {
        "CVE-2026-48818",
        "GHSA-wqp7-x3pw-xc5r",
        "PYSEC-2026-161",
    }
    assert findings[0]["package"] == "starlette"


def test_collect_trivy_findings_filters_to_high_and_critical(tmp_path: Path) -> None:
    path = tmp_path / "trivy.json"
    write_json(
        path,
        {
            "Results": [
                {
                    "Target": "python:3.12-slim-trixie",
                    "Vulnerabilities": [
                        {
                            "InstalledVersion": "1.0",
                            "PkgName": "base-package",
                            "Severity": "HIGH",
                            "VulnerabilityID": "CVE-2026-11822",
                        },
                        {
                            "InstalledVersion": "2.0",
                            "PkgName": "medium-package",
                            "Severity": "MEDIUM",
                            "VulnerabilityID": "CVE-2026-00001",
                        },
                    ],
                }
            ]
        },
    )

    findings, issues = security_exception_applicability.collect_trivy_findings(path)

    assert issues == []
    assert findings == [
        {
            "advisory_id": "CVE-2026-11822",
            "installed_version": "1.0",
            "package": "base-package",
            "severity": "HIGH",
            "target": "python:3.12-slim-trixie",
        }
    ]


def test_evaluate_passes_when_suppressions_match_unsuppressed_findings(
    tmp_path: Path,
) -> None:
    write_minimal_repo(
        tmp_path,
        makefile=(
            "PRODUCTION_RUNTIME_PIP_AUDIT_IGNORES ?= \\\n"
            "\t--ignore-vuln GHSA-wqp7-x3pw-xc5r\n"
        ),
        trivyignore="CVE-2026-48818\n",
        register_entries=[
            register_entry(
                advisory_ids=["GHSA-wqp7-x3pw-xc5r"],
                entry_id="SEC-TEST-PIP",
                source_tool="pip-audit",
            ),
            register_entry(
                advisory_ids=["CVE-2026-48818"],
                entry_id="SEC-TEST-TRIVY",
                source_tool="trivy",
            ),
        ],
        pip_audit_json={
            "dependencies": [
                {
                    "name": "starlette",
                    "version": "0.49.3",
                    "vulns": [
                        {
                            "aliases": ["GHSA-wqp7-x3pw-xc5r"],
                            "id": "PYSEC-2026-999",
                        }
                    ],
                }
            ]
        },
        trivy_json={
            "Results": [
                {
                    "Vulnerabilities": [
                        {
                            "PkgName": "starlette",
                            "Severity": "CRITICAL",
                            "VulnerabilityID": "CVE-2026-48818",
                        }
                    ]
                }
            ]
        },
    )

    payload = evaluate_repo(tmp_path)

    assert payload["ok"] is True, payload["issues"]
    assert payload["applicable_suppressions"] == {
        "pip-audit": ["GHSA-wqp7-x3pw-xc5r"],
        "trivy": ["CVE-2026-48818"],
    }


def test_stale_production_pip_audit_suppression_fails(tmp_path: Path) -> None:
    write_minimal_repo(
        tmp_path,
        makefile=(
            "PRODUCTION_RUNTIME_PIP_AUDIT_IGNORES ?= "
            "--ignore-vuln GHSA-wqp7-x3pw-xc5r\n"
        ),
        trivyignore="",
        register_entries=[
            register_entry(
                advisory_ids=["GHSA-wqp7-x3pw-xc5r"],
                entry_id="SEC-TEST-PIP",
                source_tool="pip-audit",
            )
        ],
        pip_audit_json={"dependencies": []},
        trivy_json={"Results": []},
    )

    payload = evaluate_repo(tmp_path)

    assert payload["ok"] is False
    assert "stale_pip_audit_suppression" in issue_codes(payload)


def test_stale_trivyignore_entry_fails(tmp_path: Path) -> None:
    write_minimal_repo(
        tmp_path,
        makefile="PRODUCTION_RUNTIME_PIP_AUDIT_IGNORES ?=\n",
        trivyignore="CVE-2026-48818\n",
        register_entries=[
            register_entry(
                advisory_ids=["CVE-2026-48818"],
                entry_id="SEC-TEST-TRIVY",
                source_tool="trivy",
            )
        ],
        pip_audit_json={"dependencies": []},
        trivy_json={"Results": []},
    )

    payload = evaluate_repo(tmp_path)

    assert payload["ok"] is False
    assert "stale_trivyignore_entry" in issue_codes(payload)


def test_undocumented_and_unsuppressed_findings_fail(tmp_path: Path) -> None:
    write_minimal_repo(
        tmp_path,
        makefile="PRODUCTION_RUNTIME_PIP_AUDIT_IGNORES ?=\n",
        trivyignore="",
        register_entries=[],
        pip_audit_json={
            "dependencies": [
                {
                    "name": "starlette",
                    "version": "0.49.3",
                    "vulns": [{"aliases": [], "id": "GHSA-jp82-jpqv-5vv3"}],
                }
            ]
        },
        trivy_json={
            "Results": [
                {
                    "Vulnerabilities": [
                        {
                            "PkgName": "perl-base",
                            "Severity": "HIGH",
                            "VulnerabilityID": "CVE-2026-9538",
                        }
                    ]
                }
            ]
        },
    )

    payload = evaluate_repo(tmp_path)

    assert payload["ok"] is False
    assert {
        "undocumented_pip_audit_finding",
        "undocumented_trivy_finding",
        "unsuppressed_pip_audit_finding",
        "unsuppressed_trivy_finding",
    }.issubset(issue_codes(payload))


def test_makefile_defines_security_exception_applicability_target() -> None:
    makefile = (REPO_ROOT / "Makefile").read_text(encoding="utf-8")

    assert (
        "SECURITY_EXCEPTION_PIP_AUDIT_JSON ?= "
        "$(CONTAINER_SBOM_DIR)/production-runtime-pip-audit.unsuppressed.json"
    ) in makefile
    assert (
        "SECURITY_EXCEPTION_TRIVY_JSON ?= "
        "$(CONTAINER_SBOM_DIR)/backend-container-trivy-unsuppressed.json"
    ) in makefile
    assert (
        "SECURITY_EXCEPTION_APPLICABILITY_JSON ?= "
        "$(CONTAINER_SBOM_DIR)/security-exception-applicability.json"
    ) in makefile
    assert (
        "security-exception-applicability: "
        "backend-python-version-check security-exception-readiness "
        "container-security-image"
    ) in makefile
    assert "python -m pip_audit --requirement requirements.txt --format json" in makefile
    assert "--output /workspace/$(SECURITY_EXCEPTION_PIP_AUDIT_JSON)" in makefile
    assert (
        "$(TRIVY_IMAGE) image --scanners vuln --severity HIGH,CRITICAL --format json"
    ) in makefile
    assert "--ignorefile /dev/null" in makefile
    assert "-m app.scripts.security_exception_applicability" in makefile


def test_ci_runs_security_exception_applicability_in_container_security_job() -> None:
    workflow = (REPO_ROOT / ".github/workflows/ci.yml").read_text(encoding="utf-8")
    container_security_job = workflow.split("container-security:", 1)[1]

    assert "container-security:" in workflow
    assert "uses: actions/setup-python@v7" in container_security_job
    assert 'python-version: "3.12"' in container_security_job
    assert "make security-exception-applicability" in workflow
    assert workflow.index("make security-exception-applicability") < workflow.index(
        "make container-release-evidence"
    )


def test_help_mentions_scanner_json_inputs() -> None:
    help_text = security_exception_applicability.build_parser().format_help()

    assert "--pip-audit-json" in help_text
    assert "--trivy-json" in help_text
    assert "--json" in help_text
