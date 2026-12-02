"""Which roles a caller may grant, and which accounts a caller may manage.

Account endpoints are gated by ``Permission.staff_manage``, which admin and
hr_staff both hold. That permission alone must not let a caller grant a role
at or above their own account-management level, or take over an account by
resetting its password. The matrix below is explicit on purpose: a new role,
or a new holder of ``staff_manage``, must be placed here deliberately
(``test_role_assignment.py`` fails otherwise).

Resetting another user's password is reserved for admins, and only for
accounts whose every hospital membership is in a hospital where the caller is
an active admin. The password is global, so a reset in one hospital is also a
sign-in to every other hospital the account belongs to.

Deactivating or reactivating an account is global too (``users.is_active``
blocks sign-in everywhere), so it needs the caller to be able to manage the
account in every hospital it belongs to.
"""

from __future__ import annotations

from collections.abc import Iterable
from typing import Optional
from uuid import UUID

from fastapi import Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.session import list_user_membership_roles_across_tenants
from app.models.enums import UserRole
from app.models.hospital import UserHospitalMembership
from app.models.user import User
from app.schemas.user import UserUpdate
from app.services.access_control import deny_access, get_effective_role

# Roles that can manage accounts or hospital-wide settings. Holding one of
# these is equivalent to being able to create further privileged accounts.
PRIVILEGED_ROLES: frozenset[UserRole] = frozenset({UserRole.admin, UserRole.hr_staff})

# caller role -> roles that caller may assign, and whose accounts they may
# manage. Roles absent from this map may not assign any role.
ASSIGNABLE_ROLES: dict[UserRole, frozenset[UserRole]] = {
    UserRole.admin: frozenset(UserRole),
    UserRole.hr_staff: frozenset(UserRole) - PRIVILEGED_ROLES,
}


def assignable_roles(caller_role: UserRole) -> frozenset[UserRole]:
    return ASSIGNABLE_ROLES.get(caller_role, frozenset())


def can_assign_role(caller_role: UserRole, role: UserRole) -> bool:
    return role in assignable_roles(caller_role)


def can_manage_account(caller_role: UserRole, target_roles: Iterable[UserRole]) -> bool:
    allowed = assignable_roles(caller_role)
    return all(role in allowed for role in target_roles)


def can_reset_password(caller_role: UserRole) -> bool:
    return caller_role == UserRole.admin


def _admin_covers_every_membership(db: Session, caller: User, target: User) -> bool:
    """True when the caller is an active admin in every hospital the target belongs to."""
    target_hospitals = {
        hospital_id for hospital_id, _role in list_user_membership_roles_across_tenants(db, user_id=target.id)
    }
    caller_admin_hospitals = {
        hospital_id
        for hospital_id, role in list_user_membership_roles_across_tenants(db, user_id=caller.id, active_only=True)
        if role == UserRole.admin
    }
    return target_hospitals <= caller_admin_hospitals


def can_manage_account_everywhere(db: Session, caller: User, target: User) -> bool:
    """True when, in every hospital the target belongs to, the caller holds an
    active membership whose role may manage the target's role there."""
    target_memberships = list_user_membership_roles_across_tenants(db, user_id=target.id)
    caller_roles = dict(list_user_membership_roles_across_tenants(db, user_id=caller.id, active_only=True))
    for hospital_id, target_role in target_memberships:
        caller_role = caller_roles.get(hospital_id)
        if caller_role is None or not can_manage_account(caller_role, [target_role]):
            return False
    return True


def _role_in_hospital(db: Session, user_id: UUID, hospital_id: UUID) -> UserRole:
    role = db.scalar(
        select(UserHospitalMembership.role).where(
            UserHospitalMembership.user_id == user_id,
            UserHospitalMembership.hospital_id == hospital_id,
        )
    )
    # No membership here: fall back to the legacy global role.
    return role if role is not None else db.scalar(select(User.role).where(User.id == user_id))


def require_staff_profile_manageable(
    db: Session,
    current_user: User,
    request: Optional[Request],
    *,
    user_id: UUID,
    hospital_id: UUID,
    staff_profile_id: Optional[UUID] = None,
) -> None:
    """Staff profile writes follow the same rule as account writes: hr_staff may
    not change the profile, module access or status of an admin or hr_staff
    account, their own included."""
    caller_role = get_effective_role(db, current_user)
    target_role = _role_in_hospital(db, user_id, hospital_id)
    if target_role is not None and not can_manage_account(caller_role, [target_role]):
        deny_access(
            db,
            current_user,
            request,
            reason="privileged_account_protected",
            entity_type="staff_profile",
            entity_id=staff_profile_id or user_id,
            details={"caller_role": caller_role.value, "target_role": target_role.value},
        )


def require_account_status_change_allowed(
    db: Session,
    current_user: User,
    request: Optional[Request],
    *,
    target: User,
    active: bool,
) -> None:
    details = {"requested_active": active}
    if target.id == current_user.id:
        deny_access(
            db,
            current_user,
            request,
            reason="self_account_status_change_not_allowed",
            entity_type="user",
            entity_id=target.id,
            details=details,
        )
    if not can_manage_account_everywhere(db, current_user, target):
        deny_access(
            db,
            current_user,
            request,
            reason="account_status_change_outside_scope",
            entity_type="user",
            entity_id=target.id,
            details=details,
        )


def require_role_assignable(
    db: Session,
    current_user: User,
    request: Optional[Request],
    role: UserRole,
    *,
    target_user_id: Optional[UUID] = None,
) -> None:
    caller_role = get_effective_role(db, current_user)
    if not can_assign_role(caller_role, role):
        deny_access(
            db,
            current_user,
            request,
            reason="role_assignment_not_allowed",
            entity_type="user",
            entity_id=target_user_id,
            details={"caller_role": caller_role.value, "requested_role": role.value},
        )


def account_status_changes(
    db: Session,
    *,
    target: User,
    membership: UserHospitalMembership,
    payload: UserUpdate,
) -> bool:
    requested = payload.model_dump(exclude_unset=True).get("is_active")
    if requested is None:
        return False
    # ``target.is_active`` may carry the membership view; read the account flag itself.
    account_active = db.scalar(select(User.is_active).where(User.id == target.id))
    return requested != membership.is_active or requested != account_active


def require_account_update_allowed(
    db: Session,
    current_user: User,
    request: Optional[Request],
    *,
    target: User,
    membership: UserHospitalMembership,
    payload: UserUpdate,
) -> None:
    caller_role = get_effective_role(db, current_user)
    changes = payload.model_dump(exclude_unset=True)
    requested_role = changes.get("role")
    role_changes = requested_role is not None and requested_role != membership.role
    is_self = target.id == current_user.id
    details = {"caller_role": caller_role.value, "target_role": membership.role.value}

    if role_changes and is_self and caller_role != UserRole.admin:
        deny_access(
            db,
            current_user,
            request,
            reason="self_role_change_not_allowed",
            entity_type="user",
            entity_id=target.id,
            details={**details, "requested_role": requested_role.value},
        )
    if role_changes:
        require_role_assignable(db, current_user, request, requested_role, target_user_id=target.id)

    if account_status_changes(db, target=target, membership=membership, payload=payload):
        require_account_status_change_allowed(
            db, current_user, request, target=target, active=bool(changes["is_active"])
        )

    if is_self:
        if changes.get("password"):
            # Own password changes must prove the current password (POST /auth/change-password),
            # so a borrowed session cannot lock the owner out.
            deny_access(
                db,
                current_user,
                request,
                reason="self_password_change_requires_current_password",
                entity_type="user",
                entity_id=target.id,
                details={**details, "field": "password"},
            )
        # Callers may keep their own name current; role is handled above.
        return
    if not can_manage_account(caller_role, [membership.role]):
        deny_access(
            db,
            current_user,
            request,
            reason="privileged_account_protected",
            entity_type="user",
            entity_id=target.id,
            details=details,
        )
    if changes.get("password"):
        if not can_reset_password(caller_role):
            deny_access(
                db,
                current_user,
                request,
                reason="password_reset_requires_admin",
                entity_type="user",
                entity_id=target.id,
                details={**details, "field": "password"},
            )
        if not _admin_covers_every_membership(db, current_user, target):
            deny_access(
                db,
                current_user,
                request,
                reason="password_reset_outside_admin_scope",
                entity_type="user",
                entity_id=target.id,
                details={**details, "field": "password"},
            )
