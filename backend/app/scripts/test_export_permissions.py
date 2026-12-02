from __future__ import annotations

from pathlib import Path

from app.models.enums import Permission, UserRole, get_role_permissions
from app.scripts.export_permissions import permission_manifest, render_typescript
from app.services.role_assignment import can_assign_role


def test_permission_manifest_matches_backend_role_matrix() -> None:
    manifest = permission_manifest()

    assert manifest["roles"] == [role.value for role in UserRole]
    assert manifest["permissions"] == [permission.value for permission in Permission]
    assert manifest["rolePermissions"] == {
        role.value: sorted(permission.value for permission in get_role_permissions(role))
        for role in UserRole
    }


def test_permission_export_renders_typescript_constants() -> None:
    rendered = render_typescript()

    assert "BACKEND_ROLE_PERMISSIONS" in rendered
    assert '"admin"' in rendered
    assert '"patients.view"' in rendered
    assert '"insurance.claim_submit"' in rendered
    assert "Do not edit by hand" in rendered


def test_permission_manifest_includes_claim_submit_contract() -> None:
    manifest = permission_manifest()
    role_permissions = manifest["rolePermissions"]

    assert "insurance.claim_submit" in manifest["permissions"]
    for role in ("admin", "billing_officer", "insurance_officer"):
        assert "insurance.claim_submit" in role_permissions[role]
    assert "insurance.claim_submit" not in role_permissions["finance_staff"]


def test_frontend_permission_export_is_current() -> None:
    repo_root = Path(__file__).resolve().parents[3]
    generated = repo_root / "frontend/src/lib/auth/backend-permissions.generated.ts"

    assert generated.read_text(encoding="utf-8") == render_typescript()


def test_assignable_roles_export_matches_the_backend_rule() -> None:
    assignable = permission_manifest()["assignableRoles"]

    for caller in UserRole:
        assert assignable[caller.value] == [role.value for role in UserRole if can_assign_role(caller, role)]
    assert "admin" not in assignable["hr_staff"] and "hr_staff" not in assignable["hr_staff"]
    assert "doctor" in assignable["hr_staff"]
    assert assignable["doctor"] == []
    assert "BACKEND_ASSIGNABLE_ROLES" in render_typescript()
