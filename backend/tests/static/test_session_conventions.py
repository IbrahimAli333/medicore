from __future__ import annotations

from pathlib import Path

import pytest


def test_sessionlocal_usage_stays_private_to_session_helpers() -> None:
    app_root = Path(__file__).resolve().parents[2] / "app"
    needle = "Session" + "Local"
    allowed = {Path("db/session.py")}
    offenders: list[str] = []

    for path in app_root.rglob("*.py"):
        relative_path = path.relative_to(app_root)
        if relative_path in allowed:
            continue
        if needle in path.read_text(encoding="utf-8"):
            offenders.append(str(relative_path))

    assert offenders == []


def test_generic_all_tenants_bypass_is_removed() -> None:
    app_root = Path(__file__).resolve().parents[2] / "app"
    offenders = [
        str(path.relative_to(app_root))
        for path in app_root.rglob("*.py")
        if not path.name.startswith("test_")
        and "include_all_tenants" in path.read_text(encoding="utf-8")
    ]

    assert offenders == []


@pytest.mark.parametrize(
    ("needle", "caller"),
    [
        ("list_user_memberships_across_tenants", "crud/user.py"),
        ("list_user_membership_roles_across_tenants", "services/role_assignment.py"),
        ("admin_membership_exists_in_any_hospital", "services/first_admin_setup.py"),
        ("list_user_active_staff_profiles_across_tenants", "api/v1/endpoints/me.py"),
    ],
)
def test_cross_tenant_lookup_helper_usage_stays_narrow(needle: str, caller: str) -> None:
    app_root = Path(__file__).resolve().parents[2] / "app"
    allowed = {Path("db/session.py"), Path(caller)}
    offenders: list[str] = []

    for path in app_root.rglob("*.py"):
        relative_path = path.relative_to(app_root)
        if relative_path in allowed or path.name.startswith("test_"):
            continue
        if needle in path.read_text(encoding="utf-8"):
            offenders.append(str(relative_path))

    assert offenders == []


def test_tenant_bulk_dml_helper_usage_stays_narrow() -> None:
    app_root = Path(__file__).resolve().parents[2] / "app"
    needle = "execute_tenant_bulk_dml"
    allowed = {
        Path("db/session.py"),
        Path("modules/integrations/repository.py"),
        Path("services/account_status.py"),
    }
    offenders: list[str] = []

    for path in app_root.rglob("*.py"):
        relative_path = path.relative_to(app_root)
        if relative_path in allowed or path.name.startswith("test_"):
            continue
        if needle in path.read_text(encoding="utf-8"):
            offenders.append(str(relative_path))

    assert offenders == []
