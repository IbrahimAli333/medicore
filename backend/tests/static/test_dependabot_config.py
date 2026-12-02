from pathlib import Path

import yaml

REPO_ROOT = Path(__file__).resolve().parents[3]
CONFIG = REPO_ROOT / ".github" / "dependabot.yml"

# What each ecosystem must find in the directories it watches.
MANIFESTS = {
    "pip": ("requirements.txt",),
    "npm": ("package.json", "package-lock.json"),
    "docker": ("Dockerfile",),
}


def _updates() -> list[dict]:
    config = yaml.safe_load(CONFIG.read_text(encoding="utf-8"))
    assert config["version"] == 2
    return config["updates"]


def _directories(update: dict) -> list[str]:
    return update.get("directories") or [update["directory"]]


def test_dependabot_covers_pip_npm_docker_and_actions() -> None:
    watched = {(update["package-ecosystem"], directory) for update in _updates() for directory in _directories(update)}

    assert {
        ("pip", "/backend"),
        ("npm", "/frontend"),
        ("docker", "/backend"),
        ("docker", "/frontend"),
        ("github-actions", "/"),
    } <= watched


def test_dependabot_directories_hold_the_expected_manifests() -> None:
    for update in _updates():
        for directory in _directories(update):
            path = REPO_ROOT / directory.lstrip("/")
            for manifest in MANIFESTS.get(update["package-ecosystem"], ()):
                assert (path / manifest).is_file(), f"{update['package-ecosystem']}: {path / manifest} is missing"
    assert any((REPO_ROOT / ".github" / "workflows").glob("*.yml"))


def test_every_update_has_a_schedule() -> None:
    for update in _updates():
        assert update["schedule"]["interval"] in {"daily", "weekly", "monthly"}


def test_major_versions_are_ignored_until_after_the_pilot() -> None:
    for update in _updates():
        rules = update.get("ignore", [])
        assert {"dependency-name": "*", "update-types": ["version-update:semver-major"]} in rules, update[
            "package-ecosystem"
        ]


def test_backend_python_image_stays_on_the_qualified_interpreter() -> None:
    [docker] = [update for update in _updates() if update["package-ecosystem"] == "docker"]

    assert {"dependency-name": "python", "versions": [">= 3.13"]} in docker["ignore"]
