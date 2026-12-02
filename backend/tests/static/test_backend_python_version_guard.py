from __future__ import annotations

import re
import sys
from pathlib import Path

from app.scripts import check_python_version


REPO_ROOT = Path(__file__).resolve().parents[3]
MAKEFILE = REPO_ROOT / "Makefile"
REQUIREMENTS = REPO_ROOT / "backend" / "requirements.txt"


def _pinned_version(requirements: str, package: str) -> tuple[int, ...]:
    match = re.search(rf"^{re.escape(package)}==([0-9][0-9.]*)$", requirements, re.MULTILINE)
    assert match, f"{package} must be pinned with =="
    return tuple(int(part) for part in match.group(1).split("."))


def test_backend_requirements_have_no_python39_runtime_marker_path() -> None:
    requirements = REQUIREMENTS.read_text(encoding="utf-8")

    assert 'python_version < "3.10"' not in requirements
    # Floors, not exact pins, so routine patch updates keep passing.
    assert _pinned_version(requirements, "python-dotenv") >= (1, 2, 2)
    assert _pinned_version(requirements, "python-multipart") >= (0, 0, 31)


def test_python_version_guard_accepts_current_interpreter(capsys) -> None:
    required = f"{sys.version_info.major}.{sys.version_info.minor}"

    assert check_python_version.main(["--required", required]) == 0

    output = capsys.readouterr()
    assert "Backend Python" in output.out
    assert output.err == ""


def test_python_version_guard_rejects_unsupported_interpreter(capsys) -> None:
    assert check_python_version.main(["--required", "99.99"]) == 2

    output = capsys.readouterr()
    assert output.out == ""
    assert "Backend local/tooling commands require Python 99.99" in output.err
    assert "BACKEND_PYTHON=/path/to/python3.12" in output.err
    assert "make backend-python312-tooling" in output.err


def test_makefile_wires_backend_python_version_guard() -> None:
    makefile = MAKEFILE.read_text(encoding="utf-8")

    assert "BACKEND_SUPPORTED_PYTHON ?= 3.12" in makefile
    assert "backend-python-version-check" in makefile.split(".PHONY:", 1)[1]
    assert (
        "$(BACKEND_PYTHON) -m app.scripts.check_python_version "
        "--required $(BACKEND_SUPPORTED_PYTHON)"
    ) in makefile
    assert (
        "$(BACKEND_REPO_PYTHON) -m app.scripts.check_python_version "
        "--required $(BACKEND_SUPPORTED_PYTHON)"
    ) in makefile
    assert "backend-install: backend-python-version-check" in makefile
    assert "backend-test: backend-python-version-check" in makefile
    assert (
        "security-audit: backend-python-version-check security-exception-readiness"
        in makefile
    )
