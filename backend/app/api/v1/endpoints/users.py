from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_current_hospital, require_permissions
from app.crud.user import (
    add_user_hospital_membership,
    create_user,
    get_user_by_email,
    get_user_in_hospital,
    get_user_membership,
    get_users_in_hospital,
    update_user_membership,
)
from app.db.session import get_db
from app.models.enums import Permission
from app.models.hospital import Hospital
from app.models.user import User
from app.models.login_failure import AuthLoginFailure
from app.schemas.user import LoginFailureRead, UserCreate, UserRead, UserUpdate
from app.services.audit import record_audit_log
from app.services.account_status import set_account_active
from app.services.login_failures import retention_cutoff
from app.services.auth_sessions import revoke_other_auth_sessions
from app.services.role_assignment import (
    account_status_changes,
    require_account_update_allowed,
    require_role_assignable,
)

router = APIRouter(prefix="/users", tags=["users"])


@router.get("", response_model=list[UserRead])
def list_users(
    skip: int = 0,
    limit: int = 100,
    db: Session = Depends(get_db),
    current_hospital: Hospital = Depends(get_current_hospital),
    _: User = Depends(require_permissions(Permission.staff_view)),
) -> list[User]:
    return get_users_in_hospital(db, hospital_id=current_hospital.id, skip=skip, limit=limit)


@router.post("", response_model=UserRead, status_code=status.HTTP_201_CREATED)
def create_system_user(
    payload: UserCreate,
    request: Request,
    db: Session = Depends(get_db),
    current_hospital: Hospital = Depends(get_current_hospital),
    current_user: User = Depends(require_permissions(Permission.staff_manage)),
) -> User:
    require_role_assignable(db, current_user, request, payload.role)
    existing_user = get_user_by_email(db, str(payload.email))
    if existing_user:
        if get_user_membership(db, user_id=existing_user.id, hospital_id=current_hospital.id):
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="User already belongs to this hospital")
        user = add_user_hospital_membership(
            db,
            user=existing_user,
            obj_in=payload,
            hospital_id=current_hospital.id,
        )
        action = "add_user_membership"
    else:
        user = create_user(db, payload, hospital_id=current_hospital.id, must_change_password=True)
        action = "create_user"
    record_audit_log(
        db,
        actor_id=current_user.id,
        hospital_id=current_hospital.id,
        action=action,
        entity_type="user",
        entity_id=user.id,
        request=request,
        details={"email": user.email, "role": user.role.value},
    )
    return user


@router.get("/{user_id}", response_model=UserRead)
def read_user(
    user_id: UUID,
    db: Session = Depends(get_db),
    current_hospital: Hospital = Depends(get_current_hospital),
    _: User = Depends(require_permissions(Permission.staff_view)),
) -> User:
    user = get_user_in_hospital(db, user_id=user_id, hospital_id=current_hospital.id)
    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")
    return user


@router.patch("/{user_id}", response_model=UserRead)
def update_system_user(
    user_id: UUID,
    payload: UserUpdate,
    request: Request,
    db: Session = Depends(get_db),
    current_hospital: Hospital = Depends(get_current_hospital),
    current_user: User = Depends(require_permissions(Permission.staff_manage)),
) -> User:
    user = get_user_in_hospital(db, user_id=user_id, hospital_id=current_hospital.id)
    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")
    membership = get_user_membership(db, user_id=user_id, hospital_id=current_hospital.id)
    if not membership:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")
    require_account_update_allowed(
        db,
        current_user,
        request,
        target=user,
        membership=membership,
        payload=payload,
    )
    changes = payload.model_dump(exclude_unset=True)
    status_changes = account_status_changes(db, target=user, membership=membership, payload=payload)

    updated_user = update_user_membership(db, user=user, membership=membership, obj_in=payload)
    sessions_revoked = 0
    if changes.get("password"):
        # A reset means the old password may be compromised: end every session,
        # including any an attacker holds. Own-password changes never get here.
        sessions_revoked = revoke_other_auth_sessions(
            db, updated_user.id, keep_token_id=None, reason="password_reset"
        )
    if status_changes:
        sessions_revoked += set_account_active(
            db,
            user_id=updated_user.id,
            hospital_id=current_hospital.id,
            active=bool(changes["is_active"]),
            actor_id=current_user.id,
            request=request,
            source="user_update",
        )
    record_audit_log(
        db,
        actor_id=current_user.id,
        hospital_id=current_hospital.id,
        action="update_user",
        entity_type="user",
        entity_id=updated_user.id,
        request=request,
        details={
            # Field names only; values (the password in particular) are never audited.
            "fields": sorted(changes),
            "sessions_revoked": sessions_revoked,
        },
    )
    return updated_user


@router.get("/{user_id}/login-failures", response_model=list[LoginFailureRead])
def list_user_login_failures(
    user_id: UUID,
    limit: int = Query(default=50, ge=1, le=200),
    db: Session = Depends(get_db),
    current_hospital: Hospital = Depends(get_current_hospital),
    _: User = Depends(require_permissions(Permission.audit_logs_view)),
) -> list[AuthLoginFailure]:
    """Recent failed sign-ins for one account in this hospital, newest first."""
    if not get_user_in_hospital(db, user_id=user_id, hospital_id=current_hospital.id):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")
    return list(
        db.scalars(
            select(AuthLoginFailure)
            .where(
                AuthLoginFailure.user_id == user_id,
                # Past-retention rows may await the next purge; never show them.
                AuthLoginFailure.created_at >= retention_cutoff(),
            )
            .order_by(AuthLoginFailure.created_at.desc(), AuthLoginFailure.id)
            .limit(limit)
        ).all()
    )
