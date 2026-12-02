from __future__ import annotations

import json
import re
from pathlib import Path

from app.scripts import security_exception_readiness


REPO_ROOT = Path(__file__).resolve().parents[3]


def write_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def write_register(path: Path, entries: list[dict[str, object]]) -> None:
    write_text(
        path,
        json.dumps(
            {
                "entries": entries,
                "schema_version": security_exception_readiness.SCHEMA_VERSION,
                "updated": "2026-06-26",
            },
            indent=2,
            sort_keys=True,
        )
        + "\n",
    )


def base_entry(**overrides: object) -> dict[str, object]:
    entry: dict[str, object] = {
        "advisory_ids": ["GHSA-aaaa-bbbb-cccc"],
        "component": "test component",
        "created": "2026-06-26",
        "id": "SEC-TEST-001",
        "mitigation": "test mitigation",
        "owner": "Application/security owner",
        "package": "test-package",
        "project_phase": "test phase",
        "reason": "test reason",
        "revisit_condition": "test revisit condition",
        "scope": "test scope",
        "source_tool": "pip-audit",
        "updated": "2026-06-26",
    }
    entry.update(overrides)
    return entry


def issue_codes(payload: dict[str, object]) -> set[str]:
    issues = payload["issues"]
    assert isinstance(issues, list)
    return {issue["code"] for issue in issues if isinstance(issue, dict)}


def make_variable_body(makefile: str, name: str) -> str:
    pattern = rf"^{re.escape(name)} \?=[ \t]*(?P<body>.*?)(?=^[A-Z0-9_]+ (?:\?=|:=)|^ifneq|^\.PHONY:)"
    match = re.search(pattern, makefile, flags=re.MULTILINE | re.DOTALL)
    assert match is not None, f"{name} is not defined"
    return match.group("body")


def test_repository_security_exception_register_is_in_sync() -> None:
    payload = security_exception_readiness.evaluate(
        security_exception_readiness.build_parser().parse_args(
            ["--repo-root", str(REPO_ROOT)]
        )
    )

    assert payload["ok"] is True, payload["issues"]
    active_suppressions = payload["active_suppressions"]
    assert isinstance(active_suppressions, dict)
    assert "GHSA-wp53-j4wj-2cfg" not in active_suppressions["pip-audit"]
    assert "GHSA-mf9w-mj56-hr94" not in active_suppressions["pip-audit"]
    assert "GHSA-6w46-j5rx-g56g" not in active_suppressions["pip-audit"]
    assert active_suppressions["pip-audit"] == []
    assert active_suppressions["trivy"] == [
        "CVE-2025-69720",
        "CVE-2026-16742",
        "CVE-2026-54369",
        "CVE-2026-76642",
        "CVE-2026-78408",
        "CVE-2026-78409",
        "CVE-2026-78410",
        "CVE-2026-9538",
    ]
    assert "CVE-2026-14456" not in active_suppressions["trivy"]
    assert "CVE-2026-53615" not in active_suppressions["trivy"]


def test_makefile_wires_security_exception_readiness_into_security_audit() -> None:
    makefile = (REPO_ROOT / "Makefile").read_text(encoding="utf-8")

    assert "security-exception-readiness:" in makefile
    assert "-m app.scripts.security_exception_readiness --repo-root .. --json" in makefile
    assert (
        "security-audit: backend-python-version-check security-exception-readiness"
        in makefile
    )


def test_makefile_defines_production_runtime_dependency_audit_target() -> None:
    makefile = (REPO_ROOT / "Makefile").read_text(encoding="utf-8")

    assert "production-runtime-dependency-audit:" in makefile
    assert "PRODUCTION_RUNTIME_PYTHON_IMAGE ?= python:3.12-slim-trixie" in makefile
    assert "docker run --rm" in makefile
    assert "-v $(CURDIR)/backend:/workspace/backend:ro" in makefile
    assert "pip-audit==$(PRODUCTION_RUNTIME_PIP_AUDIT_VERSION)" in makefile
    assert "--requirement requirements.txt" in makefile
    assert "$(PRODUCTION_RUNTIME_PIP_AUDIT_IGNORES)" in makefile


def test_ci_runs_production_runtime_dependency_audit() -> None:
    workflow = (REPO_ROOT / ".github/workflows/ci.yml").read_text(encoding="utf-8")

    assert "make security-audit" in workflow
    assert "make production-runtime-dependency-audit" in workflow


def test_pip_audit_has_no_active_suppressions() -> None:
    makefile = (REPO_ROOT / "Makefile").read_text(encoding="utf-8")
    local_ignores = set(
        security_exception_readiness.PIP_AUDIT_IGNORE_RE.findall(
            make_variable_body(makefile, "PIP_AUDIT_IGNORES")
        )
    )
    production_ignores = set(
        security_exception_readiness.PIP_AUDIT_IGNORE_RE.findall(
            make_variable_body(
                makefile,
                "PRODUCTION_RUNTIME_PIP_AUDIT_IGNORES",
            )
        )
    )
    local_only_advisories = {
        "GHSA-wp53-j4wj-2cfg",
        "GHSA-mj87-hwqh-73pj",
        "GHSA-pp6c-gr5w-3c5g",
        "GHSA-v9pg-7xvm-68hf",
        "GHSA-5rvq-cxj2-64vf",
        "GHSA-6jv3-5f52-599m",
        "GHSA-mf9w-mj56-hr94",
    }
    remediated_framework_advisories = {
        "PYSEC-2026-161",
        "GHSA-wqp7-x3pw-xc5r",
        "GHSA-x746-7m8f-x49c",
        "GHSA-82w8-qh3p-5jfq",
        "GHSA-jp82-jpqv-5vv3",
    }

    assert local_ignores == set()
    assert production_ignores == set()
    assert local_only_advisories.isdisjoint(local_ignores)
    assert local_only_advisories.isdisjoint(production_ignores)
    assert remediated_framework_advisories.isdisjoint(local_ignores)
    assert remediated_framework_advisories.isdisjoint(production_ignores)


def test_undocumented_pip_audit_suppression_fails(tmp_path: Path) -> None:
    write_text(
        tmp_path / "Makefile",
        "PIP_AUDIT_IGNORES ?= --ignore-vuln GHSA-aaaa-bbbb-cccc\n",
    )
    write_text(tmp_path / ".trivyignore", "")
    write_register(tmp_path / "docs/runbooks/security-advisory-exception-register.json", [])

    payload = security_exception_readiness.evaluate(
        security_exception_readiness.build_parser().parse_args(
            ["--repo-root", str(tmp_path)]
        )
    )

    assert payload["ok"] is False
    assert "undocumented_suppression" in issue_codes(payload)
    assert payload["issues"][0]["advisory_id"] == "GHSA-aaaa-bbbb-cccc"


def test_json_output_reports_stable_issues(tmp_path: Path, capsys) -> None:
    write_text(
        tmp_path / "Makefile",
        "PIP_AUDIT_IGNORES ?= --ignore-vuln GHSA-aaaa-bbbb-cccc\n",
    )
    write_text(tmp_path / ".trivyignore", "")
    write_register(tmp_path / "docs/runbooks/security-advisory-exception-register.json", [])

    code = security_exception_readiness.main(
        ["--repo-root", str(tmp_path), "--json"]
    )

    assert code == 1
    payload = json.loads(capsys.readouterr().out)
    assert payload["ok"] is False
    assert payload["issues"] == [
        {
            "advisory_id": "GHSA-aaaa-bbbb-cccc",
            "code": "undocumented_suppression",
            "message": "pip-audit suppression is not documented in the exception register.",
            "path": "Makefile",
            "source_tool": "pip-audit",
        }
    ]


def test_stale_register_entry_fails_unless_documentation_only(tmp_path: Path) -> None:
    write_text(tmp_path / "Makefile", "")
    write_text(tmp_path / ".trivyignore", "")
    register_path = tmp_path / "docs/runbooks/security-advisory-exception-register.json"
    write_register(register_path, [base_entry()])

    stale_payload = security_exception_readiness.evaluate(
        security_exception_readiness.build_parser().parse_args(
            ["--repo-root", str(tmp_path)]
        )
    )

    assert stale_payload["ok"] is False
    assert "stale_register_advisory" in issue_codes(stale_payload)

    write_register(register_path, [base_entry(documentation_only=True)])
    documentation_only_payload = security_exception_readiness.evaluate(
        security_exception_readiness.build_parser().parse_args(
            ["--repo-root", str(tmp_path)]
        )
    )

    assert documentation_only_payload["ok"] is True
    assert documentation_only_payload["issues"] == []


def test_missing_required_register_metadata_fails(tmp_path: Path) -> None:
    write_text(tmp_path / "Makefile", "")
    write_text(tmp_path / ".trivyignore", "")
    entry = base_entry(documentation_only=True)
    del entry["mitigation"]
    write_register(tmp_path / "docs/runbooks/security-advisory-exception-register.json", [entry])

    payload = security_exception_readiness.evaluate(
        security_exception_readiness.build_parser().parse_args(
            ["--repo-root", str(tmp_path)]
        )
    )

    assert payload["ok"] is False
    assert "missing_metadata" in issue_codes(payload)
    assert any(
        issue["field"] == "mitigation"
        for issue in payload["issues"]
        if isinstance(issue, dict)
    )


def test_trivyignore_comments_are_ignored_and_active_cves_are_checked(tmp_path: Path) -> None:
    write_text(tmp_path / "Makefile", "")
    write_text(
        tmp_path / ".trivyignore",
        "# documented comment\n\nCVE-2026-48818\n",
    )
    write_register(
        tmp_path / "docs/runbooks/security-advisory-exception-register.json",
        [
            base_entry(
                advisory_ids=["CVE-2026-48818"],
                id="SEC-TEST-TRIVY",
                source_tool="trivy",
            )
        ],
    )

    payload = security_exception_readiness.evaluate(
        security_exception_readiness.build_parser().parse_args(
            ["--repo-root", str(tmp_path)]
        )
    )

    assert payload["ok"] is True
    assert payload["issues"] == []


def test_help_mentions_json_output() -> None:
    help_text = security_exception_readiness.build_parser().format_help()

    assert "--json" in help_text
    assert "exception register" in help_text
