from __future__ import annotations

import hashlib
import json
from pathlib import Path

from app.scripts import release_evidence


def write_json(path: Path, payload: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, sort_keys=True) + "\n", encoding="utf-8")


def read_json_output(output: str) -> dict[str, object]:
    parsed = json.loads(output)
    assert isinstance(parsed, dict)
    return parsed


def test_generate_and_verify_manifest_success(tmp_path: Path, capsys) -> None:
    sbom = tmp_path / "artifacts/security/backend-container-sbom.cdx.json"
    manifest = tmp_path / "artifacts/security/backend-container-sbom.sha256.json"
    write_json(sbom, {"bomFormat": "CycloneDX", "components": []})

    generate_code = release_evidence.main(
        [
            "generate",
            "--sbom-file",
            str(sbom),
            "--manifest-file",
            str(manifest),
            "--sha",
            "abc123",
            "--repository",
            "IbrahimAli333/hospital-system",
            "--workflow",
            "Release Evidence",
            "--run-id",
            "28232601552",
            "--event-name",
            "push",
            "--json",
        ]
    )

    assert generate_code == 0
    generate_payload = read_json_output(capsys.readouterr().out)
    digest = hashlib.sha256(sbom.read_bytes()).hexdigest()
    manifest_payload = json.loads(manifest.read_text(encoding="utf-8"))
    assert generate_payload["ok"] is True
    assert generate_payload["sbom_sha256"] == digest
    assert manifest_payload["sbom_sha256"] == digest
    assert manifest_payload["sha"] == "abc123"

    verify_code = release_evidence.main(
        [
            "verify",
            "--sbom-file",
            str(sbom),
            "--manifest-file",
            str(manifest),
            "--expected-sha",
            "abc123",
            "--expected-repository",
            "IbrahimAli333/hospital-system",
            "--expected-workflow",
            "Release Evidence",
            "--expected-run-id",
            "28232601552",
            "--expected-event-name",
            "push",
            "--expected-artifact-name",
            "backend-container-sbom",
            "--json",
        ]
    )

    assert verify_code == 0
    verify_payload = read_json_output(capsys.readouterr().out)
    assert verify_payload["ok"] is True
    assert verify_payload["sbom_sha256"] == digest


def test_verify_fails_on_digest_mismatch(tmp_path: Path, capsys) -> None:
    sbom = tmp_path / "backend-container-sbom.cdx.json"
    manifest = tmp_path / "backend-container-sbom.sha256.json"
    write_json(sbom, {"bomFormat": "CycloneDX"})
    write_json(
        manifest,
        {
            "artifact_name": "backend-container-sbom",
            "sbom_sha256": "0" * 64,
        },
    )

    code = release_evidence.main(
        [
            "verify",
            "--sbom-file",
            str(sbom),
            "--manifest-file",
            str(manifest),
            "--json",
        ]
    )

    assert code == 1
    payload = read_json_output(capsys.readouterr().out)
    assert payload["ok"] is False
    assert payload["error"]["code"] == "digest_mismatch"


def test_generate_fails_on_missing_sbom(tmp_path: Path, capsys) -> None:
    code = release_evidence.main(
        [
            "generate",
            "--sbom-file",
            str(tmp_path / "missing.cdx.json"),
            "--manifest-file",
            str(tmp_path / "manifest.sha256.json"),
            "--json",
        ]
    )

    assert code == 1
    payload = read_json_output(capsys.readouterr().out)
    assert payload["ok"] is False
    assert payload["error"]["code"] == "missing_file"


def test_generate_fails_on_empty_sbom(tmp_path: Path, capsys) -> None:
    sbom = tmp_path / "empty.cdx.json"
    sbom.write_text("", encoding="utf-8")

    code = release_evidence.main(
        [
            "generate",
            "--sbom-file",
            str(sbom),
            "--manifest-file",
            str(tmp_path / "manifest.sha256.json"),
            "--json",
        ]
    )

    assert code == 1
    payload = read_json_output(capsys.readouterr().out)
    assert payload["ok"] is False
    assert payload["error"]["code"] == "empty_file"


def test_verify_fails_on_invalid_manifest_json(tmp_path: Path, capsys) -> None:
    sbom = tmp_path / "backend-container-sbom.cdx.json"
    manifest = tmp_path / "backend-container-sbom.sha256.json"
    write_json(sbom, {"bomFormat": "CycloneDX"})
    manifest.write_text("{not json", encoding="utf-8")

    code = release_evidence.main(
        [
            "verify",
            "--sbom-file",
            str(sbom),
            "--manifest-file",
            str(manifest),
            "--json",
        ]
    )

    assert code == 1
    payload = read_json_output(capsys.readouterr().out)
    assert payload["ok"] is False
    assert payload["error"]["code"] == "invalid_json"


def test_verify_fails_on_expected_sha_mismatch(tmp_path: Path, capsys) -> None:
    sbom = tmp_path / "backend-container-sbom.cdx.json"
    manifest = tmp_path / "backend-container-sbom.sha256.json"
    write_json(sbom, {"bomFormat": "CycloneDX"})

    assert (
        release_evidence.main(
            [
                "generate",
                "--sbom-file",
                str(sbom),
                "--manifest-file",
                str(manifest),
                "--sha",
                "abc123",
            ]
        )
        == 0
    )
    capsys.readouterr()

    code = release_evidence.main(
        [
            "verify",
            "--sbom-file",
            str(sbom),
            "--manifest-file",
            str(manifest),
            "--expected-sha",
            "def456",
            "--json",
        ]
    )

    assert code == 1
    payload = read_json_output(capsys.readouterr().out)
    assert payload["ok"] is False
    assert payload["error"]["code"] == "metadata_mismatch"
    assert payload["error"]["details"]["field"] == "sha"
