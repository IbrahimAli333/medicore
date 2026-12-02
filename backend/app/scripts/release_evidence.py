from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Mapping, Sequence


DEFAULT_ARTIFACT_NAME = "backend-container-sbom"
DEFAULT_SBOM_PATH = Path("artifacts/security/backend-container-sbom.cdx.json")
DEFAULT_MANIFEST_PATH = Path("artifacts/security/backend-container-sbom.sha256.json")
EVIDENCE_TYPE = "backend-container-sbom-sha256-fallback"
SCHEMA_VERSION = "hospital-system-release-evidence-v1"
ATTESTATION_STORAGE = "unavailable-private-user-owned-repository"
SHA256_RE = re.compile(r"^[a-f0-9]{64}$")


class ReleaseEvidenceError(Exception):
    def __init__(
        self,
        code: str,
        message: str,
        *,
        details: Mapping[str, Any] | None = None,
    ) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.details = dict(details or {})


def stable_json(payload: Mapping[str, Any]) -> str:
    return json.dumps(payload, indent=2, sort_keys=True) + "\n"


def utc_now() -> str:
    return (
        datetime.now(timezone.utc)
        .replace(microsecond=0)
        .isoformat()
        .replace("+00:00", "Z")
    )


def read_json_file(path: Path, *, label: str, reject_empty: bool) -> tuple[bytes, Any]:
    if not path.is_file():
        raise ReleaseEvidenceError(
            "missing_file",
            f"Missing {label}: {path}",
            details={"path": path.as_posix()},
        )

    raw = path.read_bytes()
    if reject_empty and not raw:
        raise ReleaseEvidenceError(
            "empty_file",
            f"Empty {label}: {path}",
            details={"path": path.as_posix()},
        )

    try:
        return raw, json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ReleaseEvidenceError(
            "invalid_json",
            f"Invalid JSON in {label}: {path}",
            details={"path": path.as_posix()},
        ) from exc


def read_manifest(path: Path) -> dict[str, Any]:
    _, data = read_json_file(path, label="checksum manifest", reject_empty=True)
    if not isinstance(data, dict):
        raise ReleaseEvidenceError(
            "invalid_manifest",
            f"Checksum manifest JSON must be an object: {path}",
            details={"path": path.as_posix()},
        )
    return data


def sha256_bytes(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def env_or_value(value: str | None, env_name: str) -> str | None:
    if value is not None:
        return value
    return os.environ.get(env_name)


def optional_metadata(args: argparse.Namespace) -> dict[str, str]:
    metadata: dict[str, str] = {}
    candidates = {
        "event_name": env_or_value(args.event_name, "GITHUB_EVENT_NAME"),
        "ref": env_or_value(args.ref, "GITHUB_REF"),
        "repository": env_or_value(args.repository, "GITHUB_REPOSITORY"),
        "run_attempt": env_or_value(args.run_attempt, "GITHUB_RUN_ATTEMPT"),
        "run_id": env_or_value(args.run_id, "GITHUB_RUN_ID"),
        "sha": env_or_value(args.sha, "GITHUB_SHA"),
        "workflow": env_or_value(args.workflow, "GITHUB_WORKFLOW"),
    }
    for key, value in candidates.items():
        if value:
            metadata[key] = value

    run_url = args.run_url
    if not run_url:
        server_url = env_or_value(args.server_url, "GITHUB_SERVER_URL")
        repository = metadata.get("repository")
        run_id = metadata.get("run_id")
        if server_url and repository and run_id:
            run_url = f"{server_url.rstrip('/')}/{repository}/actions/runs/{run_id}"
    if run_url:
        metadata["run_url"] = run_url

    return metadata


def build_manifest(args: argparse.Namespace, digest: str) -> dict[str, Any]:
    manifest: dict[str, Any] = {
        "artifact_name": args.artifact_name,
        "attestation_storage": ATTESTATION_STORAGE,
        "evidence_type": EVIDENCE_TYPE,
        "generated_at": utc_now(),
        "schema_version": SCHEMA_VERSION,
        "sbom_path": args.sbom_file.as_posix(),
        "sbom_sha256": digest,
    }
    manifest.update(optional_metadata(args))
    return manifest


def generate_manifest(args: argparse.Namespace) -> dict[str, Any]:
    sbom_raw, _ = read_json_file(args.sbom_file, label="SBOM artifact", reject_empty=True)
    digest = sha256_bytes(sbom_raw)
    manifest = build_manifest(args, digest)

    args.manifest_file.parent.mkdir(parents=True, exist_ok=True)
    args.manifest_file.write_text(stable_json(manifest), encoding="utf-8")

    return {
        "action": "generate",
        "artifact_name": manifest["artifact_name"],
        "manifest_path": args.manifest_file.as_posix(),
        "ok": True,
        "sbom_path": args.sbom_file.as_posix(),
        "sbom_sha256": digest,
    }


def validate_manifest_digest(manifest: Mapping[str, Any]) -> str:
    digest = manifest.get("sbom_sha256")
    if not isinstance(digest, str) or not SHA256_RE.fullmatch(digest):
        raise ReleaseEvidenceError(
            "invalid_manifest",
            "Checksum manifest sbom_sha256 must be a lowercase 64-character SHA256 digest.",
            details={"field": "sbom_sha256"},
        )
    return digest


def validate_metadata(manifest: Mapping[str, Any], expected: Mapping[str, str]) -> dict[str, str]:
    checked: dict[str, str] = {}
    for field, expected_value in expected.items():
        actual_value = manifest.get(field)
        if actual_value != expected_value:
            found = "<missing>" if field not in manifest else str(actual_value)
            raise ReleaseEvidenceError(
                "metadata_mismatch",
                f"Checksum manifest {field} mismatch: expected {expected_value}, found {found}",
                details={
                    "expected": expected_value,
                    "field": field,
                    "found": found,
                },
            )
        checked[field] = expected_value
    return checked


def expected_metadata(args: argparse.Namespace) -> dict[str, str]:
    expected = {
        "artifact_name": args.expected_artifact_name,
        "event_name": args.expected_event_name,
        "repository": args.expected_repository,
        "run_id": args.expected_run_id,
        "sha": args.expected_sha,
        "workflow": args.expected_workflow,
    }
    return {key: value for key, value in expected.items() if value is not None}


def verify_manifest(args: argparse.Namespace) -> dict[str, Any]:
    sbom_raw, _ = read_json_file(args.sbom_file, label="SBOM artifact", reject_empty=True)
    manifest = read_manifest(args.manifest_file)
    expected_digest = validate_manifest_digest(manifest)
    actual_digest = sha256_bytes(sbom_raw)

    if actual_digest != expected_digest:
        raise ReleaseEvidenceError(
            "digest_mismatch",
            f"SBOM SHA256 mismatch: expected {expected_digest}, found {actual_digest}",
            details={
                "actual_sha256": actual_digest,
                "expected_sha256": expected_digest,
            },
        )

    checked_metadata = validate_metadata(manifest, expected_metadata(args))

    return {
        "action": "verify",
        "checked_metadata": checked_metadata,
        "manifest_path": args.manifest_file.as_posix(),
        "ok": True,
        "sbom_path": args.sbom_file.as_posix(),
        "sbom_sha256": actual_digest,
    }


def add_path_args(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--sbom-file",
        type=Path,
        default=DEFAULT_SBOM_PATH,
        help="CycloneDX SBOM JSON file to hash or verify.",
    )
    parser.add_argument(
        "--manifest-file",
        type=Path,
        default=DEFAULT_MANIFEST_PATH,
        help="Checksum manifest JSON file to write or verify.",
    )
    parser.add_argument("--json", action="store_true", help="Emit stable JSON output.")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Generate or verify backend container SBOM checksum evidence."
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    generate = subparsers.add_parser(
        "generate",
        help="Generate a backend container SBOM checksum manifest.",
    )
    add_path_args(generate)
    generate.add_argument(
        "--artifact-name",
        default=DEFAULT_ARTIFACT_NAME,
        help="Artifact name recorded in the checksum manifest.",
    )
    generate.add_argument("--sha", help="Commit SHA to record; defaults to GITHUB_SHA.")
    generate.add_argument(
        "--repository",
        help="Repository to record; defaults to GITHUB_REPOSITORY.",
    )
    generate.add_argument(
        "--workflow",
        help="Workflow name to record; defaults to GITHUB_WORKFLOW.",
    )
    generate.add_argument("--run-id", help="Workflow run ID to record; defaults to GITHUB_RUN_ID.")
    generate.add_argument(
        "--event-name",
        help="Workflow event name to record; defaults to GITHUB_EVENT_NAME.",
    )
    generate.add_argument("--ref", help="Git ref to record; defaults to GITHUB_REF.")
    generate.add_argument(
        "--run-attempt",
        help="Workflow run attempt to record; defaults to GITHUB_RUN_ATTEMPT.",
    )
    generate.add_argument("--run-url", help="Workflow run URL to record.")
    generate.add_argument(
        "--server-url",
        help="GitHub server URL used to derive run_url; defaults to GITHUB_SERVER_URL.",
    )
    generate.set_defaults(func=generate_manifest)

    verify = subparsers.add_parser(
        "verify",
        help="Verify a backend container SBOM checksum manifest.",
    )
    add_path_args(verify)
    verify.add_argument("--expected-sha", help="Expected commit SHA in the manifest.")
    verify.add_argument(
        "--expected-repository",
        help="Expected repository in the manifest.",
    )
    verify.add_argument(
        "--expected-workflow",
        help="Expected workflow name in the manifest.",
    )
    verify.add_argument("--expected-run-id", help="Expected workflow run ID in the manifest.")
    verify.add_argument(
        "--expected-event-name",
        help="Expected workflow event name in the manifest.",
    )
    verify.add_argument(
        "--expected-artifact-name",
        help="Expected artifact name in the manifest.",
    )
    verify.set_defaults(func=verify_manifest)

    return parser


def emit_success(payload: Mapping[str, Any], *, as_json: bool) -> None:
    if as_json:
        print(stable_json(payload), end="")
        return

    if payload["action"] == "generate":
        print(f"SBOM SHA256: {payload['sbom_sha256']}")
        print(f"Checksum manifest: {payload['manifest_path']}")
    else:
        print(f"SBOM checksum manifest verified: {payload['manifest_path']}")
        print(f"SBOM SHA256: {payload['sbom_sha256']}")


def emit_failure(
    error: ReleaseEvidenceError,
    *,
    action: str | None,
    as_json: bool,
) -> None:
    payload = {
        "action": action,
        "error": {
            "code": error.code,
            "details": error.details,
            "message": error.message,
        },
        "ok": False,
    }
    if as_json:
        print(stable_json(payload), end="")
        return
    print(error.message, file=sys.stderr)


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    action = getattr(args, "command", None)
    try:
        payload = args.func(args)
    except ReleaseEvidenceError as exc:
        emit_failure(exc, action=action, as_json=args.json)
        return 1

    emit_success(payload, as_json=args.json)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
