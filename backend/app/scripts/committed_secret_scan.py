from __future__ import annotations

import argparse
import re
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable, Sequence


PRIVATE_KEY_RE = re.compile(r"-----BEGIN [A-Z0-9 ]*PRIVATE KEY-----")
AWS_ACCESS_KEY_RE = re.compile(r"\b(?:AKIA|ASIA)[A-Z0-9]{16}\b")
GITHUB_TOKEN_RE = re.compile(r"\b(?:gh[pousr]_[A-Za-z0-9_]{36,}|github_pat_[A-Za-z0-9_]{80,})\b")
SLACK_TOKEN_RE = re.compile(r"\bxox[abprs]-[A-Za-z0-9-]{20,}\b")
STRIPE_LIVE_SECRET_RE = re.compile(r"\b(?:sk|rk)_live_[A-Za-z0-9]{16,}\b")
JWT_RE = re.compile(r"\beyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\b")
BEARER_TOKEN_RE = re.compile(
    r"(?i)\bauthorization\b\s*[:=]\s*bearer\s+[A-Za-z0-9._~+/=-]{20,}"
)
CONNECTION_URL_RE = re.compile(
    r"(?i)\b(?:postgres(?:ql)?|mysql|mariadb|mongodb(?:\+srv)?|redis)"
    r"(?:\+\w+)?://(?P<user>[^:/@\s]+):(?P<password>[^@\s]+)@(?P<host>[^:/\s]+)"
)
ASSIGNMENT_RE = re.compile(
    r"(?ix)\b(?P<name>"
    r"api[_-]?key|secret(?:[_-]?key)?|client[_-]?secret|"
    r"access[_-]?token|refresh[_-]?token|auth[_-]?token|"
    r"session[_-]?(?:id|token)?|cookie|password|passwd|"
    r"database[_-]?url|db[_-]?url"
    r")\b\s*[:=]\s*[\"']?(?P<value>[^\"'\s#,;)\]}]+)"
)

ALLOWLIST_SNIPPETS = (
    "postgres:postgres",
    "change-this-secret-before-production",
    "http://localhost",
    "https://localhost",
    "http://127.0.0.1",
    "https://127.0.0.1",
    "localhost:5432",
    "localhost:8000",
    "localhost:3000",
    "admin@example.com",
    "test@example.com",
    "staff@example.com",
    "changeme123!",
    "staff123!",
    "password123!",
)
SAFE_LITERAL_VALUES = {
    "",
    "auto",
    "false",
    "true",
    "none",
    "null",
    "lax",
    "strict",
    "hs256",
    "hms_session",
    "hms_csrf",
    "x-csrf-token",
}
LOCAL_HOSTS = {"localhost", "127.0.0.1", "0.0.0.0", "db"}


@dataclass(frozen=True)
class Finding:
    path: str
    line_number: int
    rule: str


def tracked_files(repo_root: Path) -> list[Path]:
    completed = subprocess.run(
        ["git", "-C", str(repo_root), "ls-files", "-z"],
        check=True,
        stdout=subprocess.PIPE,
    )
    return [
        repo_root / name.decode("utf-8")
        for name in completed.stdout.split(b"\0")
        if name
    ]


def is_text_file(path: Path) -> bool:
    try:
        sample = path.read_bytes()[:4096]
    except OSError:
        return False
    return b"\0" not in sample


def is_local_host(host: str) -> bool:
    host = host.strip().lower().strip("[]")
    return host in LOCAL_HOSTS or host.endswith(".localhost")


def looks_like_placeholder(value: str, line: str) -> bool:
    raw = value.strip().strip("\"'`")
    lowered = raw.lower()
    lowered_line = line.lower()
    if lowered in SAFE_LITERAL_VALUES:
        return True
    if raw.startswith("$") or raw.startswith("${"):
        return True
    if raw.startswith("<") and raw.endswith(">"):
        return True
    if "<" in raw and ">" in raw:
        return True
    if lowered.endswith(".example") or ".example." in lowered:
        return True
    if lowered.endswith("@example.com") or lowered.endswith("@test.local"):
        return True
    return any(snippet in lowered_line for snippet in ALLOWLIST_SNIPPETS)


def value_entropy_score(value: str) -> int:
    classes = 0
    classes += int(any(ch.islower() for ch in value))
    classes += int(any(ch.isupper() for ch in value))
    classes += int(any(ch.isdigit() for ch in value))
    classes += int(any(not ch.isalnum() for ch in value))
    return classes


def assignment_is_secret(name: str, value: str, line: str) -> bool:
    cleaned = value.strip().strip("\"'`")
    lowered_name = name.lower()
    lowered_value = cleaned.lower()
    if looks_like_placeholder(cleaned, line):
        return False
    if "://" not in cleaned and any(marker in cleaned for marker in ("(", "[", ".")):
        return False
    if lowered_name.endswith("_name") or lowered_name.endswith("-name"):
        return False
    if lowered_name in {"cookie", "session"} and len(cleaned) < 16:
        return False
    if "url" in lowered_name:
        return any(
            not is_local_host(match.group("host"))
            for match in CONNECTION_URL_RE.finditer(cleaned)
        )
    if "password" in lowered_name or "passwd" in lowered_name:
        return len(cleaned) >= 8 and value_entropy_score(cleaned) >= 3
    if "token" in lowered_name or "secret" in lowered_name or "key" in lowered_name:
        return len(cleaned) >= 20 and value_entropy_score(cleaned) >= 2
    if "session" in lowered_name or "cookie" in lowered_name:
        return len(cleaned) >= 20 and value_entropy_score(cleaned) >= 2
    return len(lowered_value) >= 24 and value_entropy_score(cleaned) >= 3


def scan_text(path: str, text: str) -> list[Finding]:
    findings: list[Finding] = []
    for line_number, line in enumerate(text.splitlines(), start=1):
        matched_rules: set[str] = set()
        if PRIVATE_KEY_RE.search(line):
            matched_rules.add("private_key")
        if AWS_ACCESS_KEY_RE.search(line):
            matched_rules.add("aws_access_key")
        if GITHUB_TOKEN_RE.search(line):
            matched_rules.add("github_token")
        if SLACK_TOKEN_RE.search(line):
            matched_rules.add("slack_token")
        if STRIPE_LIVE_SECRET_RE.search(line):
            matched_rules.add("stripe_live_secret")
        if JWT_RE.search(line):
            matched_rules.add("jwt")
        if BEARER_TOKEN_RE.search(line) and not looks_like_placeholder("", line):
            matched_rules.add("bearer_token")

        for match in CONNECTION_URL_RE.finditer(line):
            if not is_local_host(match.group("host")) and not looks_like_placeholder(
                match.group("password"), line
            ):
                matched_rules.add("credentialed_connection_url")

        for match in ASSIGNMENT_RE.finditer(line):
            if assignment_is_secret(match.group("name"), match.group("value"), line):
                matched_rules.add("credential_assignment")

        findings.extend(
            Finding(path=path, line_number=line_number, rule=rule)
            for rule in sorted(matched_rules)
        )
    return findings


def scan_file(repo_root: Path, path: Path) -> list[Finding]:
    if not path.is_file() or not is_text_file(path):
        return []
    relative_path = path.relative_to(repo_root).as_posix()
    text = path.read_text(encoding="utf-8", errors="ignore")
    return scan_text(relative_path, text)


def scan_repo(repo_root: Path) -> list[Finding]:
    findings: list[Finding] = []
    for path in tracked_files(repo_root):
        findings.extend(scan_file(repo_root, path))
    return findings


def run_self_test() -> None:
    allowed_samples = [
        "DATABASE_URL=postgresql+psycopg://postgres:postgres@localhost:5432/hospital_system",
        "SECRET_KEY=change-this-secret-before-production",
        "NEXT_PUBLIC_API_URL=http://localhost:8000",
        "ADMIN_EMAIL=admin@example.com",
        "PASSWORD=ChangeMe123!",
        "SEED_PASSWORD=Staff123!",
    ]
    blocked_samples = {
        "private_key": "-----BEGIN " + "RSA PRIVATE KEY-----",
        "aws_access_key": "AWS_ACCESS_KEY_ID=" + "AKIA" + ("A" * 16),
        "github_token": "GITHUB_TOKEN=" + "ghp_" + ("a" * 40),
        "credentialed_connection_url": (
            "DATABASE_URL=postgresql://app:" + ("S" * 20) + "@prod-db.example.net/hospital"
        ),
        "credential_assignment": "SESSION_ID=" + ("Abc123!" * 5),
    }

    for index, sample in enumerate(allowed_samples, start=1):
        findings = scan_text(f"allowed-{index}", sample)
        if findings:
            raise AssertionError(f"allowed sample {index} produced {findings[0].rule}")

    for expected_rule, sample in blocked_samples.items():
        findings = scan_text(expected_rule, sample)
        if not any(finding.rule == expected_rule for finding in findings):
            raise AssertionError(f"blocked sample did not produce {expected_rule}")


def format_findings(findings: Iterable[Finding]) -> str:
    return "\n".join(
        f"{finding.path}:{finding.line_number} {finding.rule}" for finding in findings
    )


def parse_args(argv: Sequence[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Scan tracked repository files for committed secrets."
    )
    parser.add_argument(
        "--repo-root",
        type=Path,
        default=Path.cwd(),
        help="repository root to scan; defaults to the current working directory",
    )
    parser.add_argument(
        "--self-test",
        action="store_true",
        help="run built-in scanner allowlist/blocklist tests before scanning",
    )
    return parser.parse_args(argv)


def main(argv: Sequence[str] | None = None) -> int:
    args = parse_args(argv or sys.argv[1:])
    if args.self_test:
        run_self_test()
        print("committed-secret scanner self-test passed")
        return 0

    repo_root = args.repo_root.resolve()
    findings = scan_repo(repo_root)
    if findings:
        print("Potential committed secrets found:")
        print(format_findings(findings))
        return 1

    print("No committed secrets found in tracked files.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
