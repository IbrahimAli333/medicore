from __future__ import annotations

from collections.abc import Callable
from typing import Optional
from uuid import UUID

from fastapi import Depends, HTTPException, Request, status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.orm import Session
from sqlalchemy.orm.attributes import set_committed_value

from app.core.config import settings
from app.core.security import TokenDecodeError, decode_access_token
from app.crud.hospital import get_user_hospital_membership, list_user_hospital_memberships
from app.crud.user import get_user
from app.db.session import get_db, set_session_membership_context, set_session_tenant
from app.middleware.request_logging import set_request_hospital, set_request_user
from app.models.enums import Permission, UserRole
from app.models.hospital import Hospital
from app.models.user import User
from app.schemas.token import TokenPayload
from app.services.access_control import deny_access, has_permission_in_scope
from app.services.auth_sessions import is_auth_session_active


oauth2_scheme = OAuth2PasswordBearer(tokenUrl=f"{settings.API_V1_STR}/auth/login", auto_error=False)
HOSPITAL_HEADER = "X-Hospital-Id"
# The frontend matches on this detail to route the user to the change-password screen.
PASSWORD_CHANGE_REQUIRED_DETAIL = "Password change required"


def _apply_membership_context(db: Session, user: User, membership) -> None:
    set_session_tenant(db, membership.hospital_id)
    set_session_membership_context(db, role=membership.role, is_active=membership.is_active)
    set_committed_value(user, "role", membership.role)


def get_current_user(
    request: Request,
    db: Session = Depends(get_db),
    token: Optional[str] = Depends(oauth2_scheme),
) -> User:
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )
    token = token or request.cookies.get(settings.SESSION_COOKIE_NAME)
    if not token:
        raise credentials_exception

    try:
        payload = decode_access_token(token)
        token_data = TokenPayload(sub=payload.get("sub"), jti=payload.get("jti"))
    except TokenDecodeError as exc:
        raise credentials_exception from exc

    if token_data.sub is None or token_data.jti is None:
        raise credentials_exception

    if not is_auth_session_active(db, token_data.jti):
        raise credentials_exception

    try:
        user_id = UUID(token_data.sub)
    except ValueError as exc:
        raise credentials_exception from exc

    user = get_user(db, user_id=user_id)
    if user is None:
        raise credentials_exception
    set_request_user(request, user.id)
    return user


def get_current_active_user_pending_password_change(current_user: User = Depends(get_current_user)) -> User:
    """Active user, even one who still has to replace a temporary password.

    Only the endpoints a user needs in order to change that password use this.
    """
    if not current_user.is_active:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Inactive user")
    return current_user


def get_current_active_user(
    current_user: User = Depends(get_current_active_user_pending_password_change),
) -> User:
    if current_user.must_change_password:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=PASSWORD_CHANGE_REQUIRED_DETAIL)
    return current_user


def get_current_hospital(
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
) -> Hospital:
    header_value = request.headers.get(HOSPITAL_HEADER) or request.query_params.get("hospital_id")
    if header_value:
        try:
            hospital_id = UUID(header_value)
        except ValueError as exc:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"{HOSPITAL_HEADER} must be a valid UUID",
            ) from exc

        membership = get_user_hospital_membership(db, user_id=current_user.id, hospital_id=hospital_id)
        if not membership:
            deny_access(
                db,
                current_user,
                request,
                reason="hospital_scope_denied",
                entity_type="hospital",
                entity_id=hospital_id,
            )
        _apply_membership_context(db, current_user, membership)
        set_request_hospital(request, membership.hospital_id)
        return membership.hospital

    memberships = list_user_hospital_memberships(db, user_id=current_user.id)
    if len(memberships) == 1:
        _apply_membership_context(db, current_user, memberships[0])
        set_request_hospital(request, memberships[0].hospital_id)
        return memberships[0].hospital
    if not memberships:
        deny_access(
            db,
            current_user,
            request,
            reason="hospital_membership_missing",
            entity_type="hospital",
        )
    raise HTTPException(
        status_code=status.HTTP_400_BAD_REQUEST,
        detail=f"{HOSPITAL_HEADER} is required when the user has access to multiple hospitals",
    )


def require_roles(*allowed_roles: UserRole) -> Callable[[User], User]:
    def dependency(
        request: Request,
        db: Session = Depends(get_db),
        current_user: User = Depends(get_current_active_user),
        _current_hospital: Hospital = Depends(get_current_hospital),
    ) -> User:
        if current_user.role not in allowed_roles:
            deny_access(
                db,
                current_user,
                request,
                reason="role_not_allowed",
                details={"allowed_roles": [role.value for role in allowed_roles], "role": current_user.role.value},
            )
        return current_user

    return dependency


def require_permissions(*permissions: Permission, require_all: bool = False) -> Callable[[User], User]:
    def dependency(
        request: Request,
        db: Session = Depends(get_db),
        current_user: User = Depends(get_current_active_user),
        _current_hospital: Hospital = Depends(get_current_hospital),
    ) -> User:
        if not permissions:
            return current_user

        checks = [has_permission_in_scope(db, current_user, permission) for permission in permissions]
        permitted = all(checks) if require_all else any(checks)
        if not permitted:
            deny_access(
                db,
                current_user,
                request,
                reason="permission_not_allowed",
                details={
                    "permissions": [permission.value for permission in permissions],
                    "require_all": require_all,
                    "role": current_user.role.value,
                },
            )
        return current_user

    return dependency
