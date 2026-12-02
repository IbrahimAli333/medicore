from __future__ import annotations

import re
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[3]
MAKEFILE = REPO_ROOT / "Makefile"
REQUIREMENTS_DEV = REPO_ROOT / "backend" / "requirements-dev.txt"


def _target_body(makefile: str, target: str) -> str:
    match = re.search(
        rf"^{re.escape(target)}:.*\n(?P<body>(?:\t.*\n)+)",
        makefile,
        flags=re.MULTILINE,
    )
    assert match is not None, f"{target} target is not defined"
    return match.group("body")


def test_makefile_exposes_backend_python312_tooling_target() -> None:
    makefile = MAKEFILE.read_text(encoding="utf-8")
    target_body = _target_body(makefile, "backend-python312-tooling")

    assert "BACKEND_PYTHON312_IMAGE ?= $(PRODUCTION_RUNTIME_PYTHON_IMAGE)" in makefile
    assert "BACKEND_PYTHON312_TESTS ?= tests/static" in makefile
    assert "backend-python312-tooling" in makefile.split(".PHONY:", 1)[1]
    assert (
        "'  backend-python312-tooling Run backend static tests in a Dockerized Python 3.12 toolchain'"
        in makefile
    )

    assert "command -v docker" in target_body
    assert "Docker is required for make backend-python312-tooling" in target_body
    assert "docker info" in target_body
    assert "Docker daemon is not available" in target_body
    assert "docker run --rm" in target_body
    assert "-v $(CURDIR):/workspace:ro" in target_body
    assert "-w /workspace/backend" in target_body
    assert "$(BACKEND_PYTHON312_IMAGE)" in target_body
    assert "python -m venv /tmp/hospital-backend-py312" in target_body
    assert (
        "python -m pip install --no-cache-dir --disable-pip-version-check -r requirements-dev.txt"
        in target_body
    )
    assert "python -m pytest $(BACKEND_PYTHON312_TESTS) -q -p no:cacheprovider" in target_body


def test_backend_python312_tooling_installs_runtime_and_dev_requirements() -> None:
    requirements_dev = REQUIREMENTS_DEV.read_text(encoding="utf-8")
    makefile = MAKEFILE.read_text(encoding="utf-8")
    target_body = _target_body(makefile, "backend-python312-tooling")

    assert "-r requirements.txt" in requirements_dev
    assert "-r requirements-dev.txt" in target_body


def test_backend_python312_tooling_avoids_production_inputs_and_suppressions() -> None:
    makefile = MAKEFILE.read_text(encoding="utf-8")
    target_body = _target_body(makefile, "backend-python312-tooling")

    forbidden_fragments = {
        "DATABASE_URL",
        "TEST_DATABASE_URL",
        "ALEMBIC_DATABASE_URL",
        "SECRET_KEY",
        "DEPLOYMENT_CONFIG_ENV_FILE",
        "DEPLOYMENT_CONFIG_FROM_ENV",
        "PIP_AUDIT_IGNORES",
        "PRODUCTION_RUNTIME_PIP_AUDIT_IGNORES",
        "TRIVY_IGNORE_FILE",
    }

    for fragment in forbidden_fragments:
        assert fragment not in target_body
