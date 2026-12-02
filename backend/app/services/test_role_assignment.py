from __future__ import annotations

import pytest

from app.models.enums import Permission, UserRole, role_has_permission
from app.services.role_assignment import (
    ASSIGNABLE_ROLES,
    PRIVILEGED_ROLES,
    assignable_roles,
    can_assign_role,
    can_manage_account,
    can_reset_password,
)

ACCOUNT_OR_ADMIN_PERMISSIONS = {
    Permission.staff_manage,
    Permission.admin_settings_view,
    Permission.admin_settings_manage,
    Permission.audit_logs_view,
    Permission.audit_logs_manage,
}


def test_admin_may_assign_every_role() -> None:
    assert assignable_roles(UserRole.admin) == frozenset(UserRole)


def test_hr_staff_may_assign_only_non_privileged_roles() -> None:
    assert not can_assign_role(UserRole.hr_staff, UserRole.admin)
    assert not can_assign_role(UserRole.hr_staff, UserRole.hr_staff)
    assert can_assign_role(UserRole.hr_staff, UserRole.doctor)
    assert can_assign_role(UserRole.hr_staff, UserRole.department_manager)


@pytest.mark.parametrize("role", [role for role in UserRole if role not in ASSIGNABLE_ROLES])
def test_roles_outside_the_matrix_assign_nothing(role: UserRole) -> None:
    assert assignable_roles(role) == frozenset()
    assert not can_assign_role(role, UserRole.receptionist)


def test_account_management_requires_every_target_role_to_be_assignable() -> None:
    assert can_manage_account(UserRole.hr_staff, [UserRole.doctor, UserRole.nurse])
    assert not can_manage_account(UserRole.hr_staff, [UserRole.receptionist, UserRole.admin])
    assert can_manage_account(UserRole.admin, [UserRole.admin])


@pytest.mark.parametrize("role", list(UserRole))
def test_only_admin_may_reset_another_users_password(role: UserRole) -> None:
    assert can_reset_password(role) is (role == UserRole.admin)


@pytest.mark.parametrize("role", list(UserRole))
def test_every_account_or_admin_role_is_privileged(role: UserRole) -> None:
    # A role that gains account-management or admin permissions must be added to
    # PRIVILEGED_ROLES, otherwise hr_staff could grant it.
    if any(role_has_permission(role, permission) for permission in ACCOUNT_OR_ADMIN_PERMISSIONS):
        assert role in PRIVILEGED_ROLES


@pytest.mark.parametrize("role", list(UserRole))
def test_every_staff_manager_role_has_an_explicit_matrix_entry(role: UserRole) -> None:
    if role_has_permission(role, Permission.staff_manage):
        assert role in ASSIGNABLE_ROLES
