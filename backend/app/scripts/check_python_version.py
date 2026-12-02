from __future__ import annotations

import argparse
import sys
from typing import Sequence


DEFAULT_REQUIRED_VERSION = "3.12"


def parse_required_version(value: str) -> tuple[int, int]:
    parts = value.split(".")
    if len(parts) != 2:
        raise argparse.ArgumentTypeError("expected MAJOR.MINOR, for example 3.12")
    try:
        return int(parts[0]), int(parts[1])
    except ValueError as exc:
        raise argparse.ArgumentTypeError(
            "expected numeric MAJOR.MINOR, for example 3.12"
        ) from exc


def format_version(info: sys.version_info = sys.version_info) -> str:
    return f"{info.major}.{info.minor}.{info.micro}"


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Check the supported local backend Python toolchain."
    )
    parser.add_argument(
        "--required",
        default=DEFAULT_REQUIRED_VERSION,
        type=parse_required_version,
        help="Required backend Python MAJOR.MINOR version.",
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    required_major, required_minor = args.required
    current = sys.version_info[:2]
    required_text = f"{required_major}.{required_minor}"
    current_text = format_version()

    if current != (required_major, required_minor):
        print(
            "Backend local/tooling commands require Python "
            f"{required_text}; {sys.executable} is Python {current_text}. "
            "Rebuild backend/.venv with Python 3.12 or pass "
            "BACKEND_PYTHON=/path/to/python3.12. For Dockerized static "
            "tooling without local Python 3.12, run "
            "make backend-python312-tooling.",
            file=sys.stderr,
        )
        return 2

    print(f"Backend Python {current_text} OK ({sys.executable})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
