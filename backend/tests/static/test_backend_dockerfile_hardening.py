from pathlib import Path


BACKEND_ROOT = Path(__file__).resolve().parents[2]
REPO_ROOT = BACKEND_ROOT.parent
DOCKERFILE = BACKEND_ROOT / "Dockerfile"
DOCKERIGNORE = BACKEND_ROOT / ".dockerignore"
MAKEFILE = REPO_ROOT / "Makefile"
CI_WORKFLOW = REPO_ROOT / ".github" / "workflows" / "ci.yml"
RELEASE_EVIDENCE_WORKFLOW = REPO_ROOT / ".github" / "workflows" / "release-evidence.yml"
GITIGNORE = REPO_ROOT / ".gitignore"


def _normalized_instruction_lines(path: Path) -> list[str]:
    return [
        line.strip()
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip() and not line.lstrip().startswith("#")
    ]


def test_backend_dockerfile_uses_non_root_runtime_user() -> None:
    instructions = _normalized_instruction_lines(DOCKERFILE)

    user_instructions = [line for line in instructions if line.startswith("USER ")]

    assert user_instructions, "backend Dockerfile must set a runtime USER"
    assert user_instructions[-1] == "USER app"


def test_backend_dockerfile_installs_fixed_trixie_openssl_packages() -> None:
    dockerfile = DOCKERFILE.read_text(encoding="utf-8")

    assert "libssl3t64=3.5.7-1~deb13u2" in dockerfile
    assert "openssl=3.5.7-1~deb13u2" in dockerfile
    assert "openssl-provider-legacy=3.5.7-1~deb13u2" in dockerfile
    assert "rm -rf /var/lib/apt/lists/*" in dockerfile


def test_backend_dockerfile_copies_only_required_runtime_paths() -> None:
    instructions = _normalized_instruction_lines(DOCKERFILE)
    copy_instructions = [line for line in instructions if line.startswith("COPY ")]

    forbidden_whole_context_copies = {
        "COPY . .",
        "COPY . /app",
        "COPY . ./",
    }
    assert not forbidden_whole_context_copies.intersection(copy_instructions)

    expected_runtime_copies = {
        "COPY --chown=app:app alembic.ini ./alembic.ini",
        "COPY --chown=app:app alembic ./alembic",
        "COPY --chown=app:app app ./app",
    }
    assert expected_runtime_copies.issubset(set(copy_instructions))


def test_backend_dockerignore_excludes_local_secrets_tests_and_artifacts() -> None:
    ignored_paths = set(_normalized_instruction_lines(DOCKERIGNORE))

    required_ignores = {
        ".env",
        ".env.*",
        ".venv",
        "__pycache__",
        ".pytest_cache",
        "tests",
        "seed",
        "*.db",
    }
    assert required_ignores.issubset(ignored_paths)


def test_makefile_exposes_container_sbom_release_evidence_targets() -> None:
    makefile = MAKEFILE.read_text(encoding="utf-8")

    assert "CONTAINER_SBOM_DIR ?= artifacts/security" in makefile
    assert (
        "CONTAINER_SBOM_FILE ?= $(CONTAINER_SBOM_DIR)/backend-container-sbom.cdx.json"
        in makefile
    )
    assert (
        "CONTAINER_SBOM_MANIFEST_FILE ?= $(CONTAINER_SBOM_DIR)/backend-container-sbom.sha256.json"
        in makefile
    )
    assert "CONTAINER_SBOM_ARTIFACT_NAME ?= backend-container-sbom" in makefile
    assert "TRIVY_IMAGE ?= aquasec/trivy:0.71.2" in makefile
    assert "container-sbom: container-security-image" in makefile
    assert "container-sbom-manifest:" in makefile
    assert "-m app.scripts.release_evidence generate" in makefile
    assert "container-release-evidence-verify:" in makefile
    assert "-m app.scripts.release_evidence verify" in makefile
    assert "container-release-evidence: container-security-audit container-sbom" in makefile
    assert "$(MAKE) container-sbom-manifest" in makefile
    assert "$(MAKE) container-release-evidence-verify" in makefile
    assert "$(TRIVY_IMAGE) image --format cyclonedx" in makefile


def test_ci_uploads_backend_container_sbom_artifact_and_manifest() -> None:
    workflow = CI_WORKFLOW.read_text(encoding="utf-8")

    assert "make container-release-evidence" in workflow
    assert "actions/upload-artifact@v7" in workflow
    assert "name: backend-container-sbom" in workflow
    assert "artifacts/security/backend-container-sbom.cdx.json" in workflow
    assert "artifacts/security/backend-container-sbom.sha256.json" in workflow
    assert "if-no-files-found: error" in workflow


def test_release_evidence_workflow_uploads_backend_container_sbom_evidence() -> None:
    workflow = RELEASE_EVIDENCE_WORKFLOW.read_text(encoding="utf-8")

    assert "on:\n  push:" in workflow
    assert "    branches:\n      - main" in workflow
    assert "  workflow_dispatch:" in workflow
    assert "pull_request:" not in workflow

    assert "permissions:\n      contents: read" in workflow
    assert "make container-release-evidence" in workflow
    assert "make container-release-evidence-verify" in workflow
    assert "RELEASE_EVIDENCE_EXPECTED_SHA=\"$GITHUB_SHA\"" in workflow
    assert "RELEASE_EVIDENCE_EXPECTED_REPOSITORY=\"$GITHUB_REPOSITORY\"" in workflow
    assert "RELEASE_EVIDENCE_EXPECTED_WORKFLOW=\"$GITHUB_WORKFLOW\"" in workflow
    assert "RELEASE_EVIDENCE_EXPECTED_RUN_ID=\"$GITHUB_RUN_ID\"" in workflow
    assert "RELEASE_EVIDENCE_EXPECTED_EVENT_NAME=\"$GITHUB_EVENT_NAME\"" in workflow
    assert "python3 - <<'PY'" not in workflow
    assert "hashlib.sha256" not in workflow
    assert "backend-container-sbom.sha256.json" in workflow
    assert "Document GitHub attestation unavailable and checksum evidence" in workflow
    assert "GitHub artifact attestation storage is unavailable" in workflow
    assert "successful CI `security` and `container-security` job references" in workflow
    assert "uses: actions/upload-artifact@v7" in workflow
    assert "name: backend-container-sbom" in workflow
    assert "artifacts/security/backend-container-sbom.cdx.json" in workflow
    assert "actions/attest@v4" not in workflow
    assert "attestations: write" not in workflow
    assert "id-token: write" not in workflow


def test_release_evidence_workflow_does_not_add_registry_credentials() -> None:
    workflow = RELEASE_EVIDENCE_WORKFLOW.read_text(encoding="utf-8")

    forbidden_fragments = {
        "secrets.",
        "docker/login-action",
        "docker push",
        "packages: write",
        "registry:",
        "username:",
        "password:",
        "SECRET_KEY",
        "DATABASE_URL",
        "PRODUCTION",
        "PHI",
        "cosign",
        "COSIGN",
    }
    assert forbidden_fragments.isdisjoint(workflow.split())
    for fragment in forbidden_fragments:
        assert fragment not in workflow


def test_generated_container_evidence_artifact_directory_is_gitignored() -> None:
    ignored_paths = set(_normalized_instruction_lines(GITIGNORE))

    assert "artifacts/security/" in ignored_paths
