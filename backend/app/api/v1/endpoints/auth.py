from __future__ import annotations

from datetime import datetime, timedelta, timezone
import secrets
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.orm import Session

from app.api.deps import get_current_active_user_pending_password_change, get_current_user
from app.core.config import settings
from app.core.security import TokenDecodeError, create_access_token, decode_access_token, verify_password
from app.crud.user import authenticate_user, change_own_password
from app.db.session import get_db
from app.models.user import User
from app.schemas.user import PasswordChange, UserCreate, UserRead
from app.services.auth_rate_limit import clear_login_rate_limit, check_login_rate_limit, record_failed_login
from app.services.auth_sessions import create_auth_session, revoke_auth_session, revoke_other_auth_sessions
from app.services.audit import record_audit_log
from app.services.first_admin_setup import create_first_admin
from app.services.login_failures import email_fingerprint, record_login_failure

router = APIRouter(prefix="/auth", tags=["auth"])
LOCAL_BOOTSTRAP_ENVIRONMENTS = {"local", "development", "test"}


def _set_session_cookie(response: Response, token: str) -> None:
    response.set_cookie(
        key=settings.SESSION_COOKIE_NAME,
        value=token,
        max_age=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        httponly=True,
        secure=settings.SESSION_COOKIE_SECURE,
        samesite=settings.SESSION_COOKIE_SAMESITE,
        domain=settings.SESSION_COOKIE_DOMAIN,
        path=settings.SESSION_COOKIE_PATH,
    )


def _set_csrf_cookie(response: Response) -> str:
    csrf_token = secrets.token_urlsafe(32)
    response.set_cookie(
        key=settings.CSRF_COOKIE_NAME,
        value=csrf_token,
        max_age=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        httponly=False,
        secure=settings.SESSION_COOKIE_SECURE,
        samesite=settings.SESSION_COOKIE_SAMESITE,
        domain=settings.SESSION_COOKIE_DOMAIN,
        path=settings.SESSION_COOKIE_PATH,
    )
    return csrf_token


def _clear_session_cookie(response: Response) -> None:
    response.delete_cookie(
        key=settings.SESSION_COOKIE_NAME,
        domain=settings.SESSION_COOKIE_DOMAIN,
        path=settings.SESSION_COOKIE_PATH,
    )
    response.delete_cookie(
        key=settings.CSRF_COOKIE_NAME,
        domain=settings.SESSION_COOKIE_DOMAIN,
        path=settings.SESSION_COOKIE_PATH,
    )


def _commit(db: Session) -> None:
    # Failure records must outlive the error response, which rolls the request back.
    commit = getattr(db, "commit", None)
    if callable(commit):
        commit()


def _decode_session_token(token: str) -> tuple[str | None, UUID | None]:
    try:
        payload = decode_access_token(token)
    except TokenDecodeError:
        return None, None

    token_id = payload.get("jti")
    subject = payload.get("sub")
    try:
        user_id = UUID(subject) if subject else None
    except ValueError:
        user_id = None
    return token_id, user_id


def _require_bootstrap_allowed(request: Request) -> None:
    setup_token = settings.BOOTSTRAP_ADMIN_SETUP_TOKEN
    if setup_token:
        supplied_token = request.headers.get(settings.BOOTSTRAP_ADMIN_SETUP_TOKEN_HEADER)
        if not supplied_token or not secrets.compare_digest(supplied_token, setup_token):
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Bootstrap setup token is invalid")
        return

    if settings.ENVIRONMENT.lower() in LOCAL_BOOTSTRAP_ENVIRONMENTS:
        return

    raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Bootstrap admin is disabled")


@router.post("/login", response_model=UserRead)
def login_access_token(
    response: Response,
    request: Request,
    db: Session = Depends(get_db),
    form_data: OAuth2PasswordRequestForm = Depends(),
) -> User:
    email = form_data.username.strip().lower()
    try:
        check_login_rate_limit(db, request, email)
    except HTTPException as exc:
        if exc.status_code == status.HTTP_429_TOO_MANY_REQUESTS:
            record_login_failure(db, request, email=email, reason="rate_limited")
            _commit(db)
        raise

    user = authenticate_user(db, email=email, password=form_data.password)
    if not user or not user.is_active:
        record_failed_login(db, request, email)
        record_audit_log(
            db,
            actor_id=user.id if user else None,
            action="login_failure",
            entity_type="auth",
            request=request,
            details={
                "reason": "inactive_user" if user else "invalid_credentials",
                "email_fingerprint": email_fingerprint(email),
            },
        )
        # Admin-facing record; the caller gets the same answer in every case.
        record_login_failure(db, request, email=email, reason="inactive_account" if user else None)
        _commit(db)
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Incorrect email or password")

    clear_login_rate_limit(db, request, email)
    expires_at = datetime.now(timezone.utc) + timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    token_id = uuid4().hex
    token = create_access_token(
        subject=user.id,
        expires_delta=expires_at - datetime.now(timezone.utc),
        additional_claims={"role": user.role.value, "jti": token_id},
    )
    create_auth_session(
        db,
        user_id=user.id,
        token_id=token_id,
        expires_at=expires_at,
        request=request,
    )
    record_audit_log(
        db,
        actor_id=user.id,
        action="login_success",
        entity_type="auth",
        entity_id=user.id,
        request=request,
        details={
            "email_fingerprint": email_fingerprint(email),
            "must_change_password": user.must_change_password,
        },
    )
    _set_session_cookie(response, token)
    _set_csrf_cookie(response)
    return user


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT, response_model=None)
def logout(
    response: Response,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> None:
    token = request.cookies.get(settings.SESSION_COOKIE_NAME)
    token_id, _actor_id = _decode_session_token(token) if token else (None, None)
    if token_id:
        revoke_auth_session(db, token_id, reason="logout")
    record_audit_log(
        db,
        actor_id=current_user.id,
        action="logout",
        entity_type="auth",
        entity_id=current_user.id,
        request=request,
        details={"session_revoked": bool(token_id)},
    )
    _clear_session_cookie(response)
    return None


@router.get("/csrf-token")
def read_csrf_token(response: Response) -> dict[str, str]:
    return {"csrf_token": _set_csrf_cookie(response)}


@router.get("/me", response_model=UserRead)
def read_current_user(current_user: User = Depends(get_current_active_user_pending_password_change)) -> User:
    return current_user


def _request_token_id(request: Request) -> str | None:
    authorization = request.headers.get("authorization", "")
    scheme, _, bearer = authorization.partition(" ")
    token = bearer if scheme.lower() == "bearer" and bearer else request.cookies.get(settings.SESSION_COOKIE_NAME)
    token_id, _user_id = _decode_session_token(token) if token else (None, None)
    return token_id


@router.post("/change-password", response_model=UserRead)
def change_password(
    payload: PasswordChange,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user_pending_password_change),
) -> User:
    """Change the signed-in user's own password. Clears the must-change flag."""
    email = current_user.email
    # Wrong current passwords count toward the same lockout as failed sign-ins.
    check_login_rate_limit(db, request, email)
    if not verify_password(payload.current_password, current_user.hashed_password):
        record_failed_login(db, request, email)
        record_audit_log(
            db,
            actor_id=current_user.id,
            action="password_change_failure",
            entity_type="auth",
            entity_id=current_user.id,
            request=request,
            details={"reason": "invalid_current_password"},
        )
        db.commit()
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Current password is incorrect")
    if verify_password(payload.new_password, current_user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="New password must be different from the current password",
        )

    clear_login_rate_limit(db, request, email)
    was_required = current_user.must_change_password
    user = change_own_password(db, current_user, payload.new_password)
    revoked = revoke_other_auth_sessions(
        db,
        user.id,
        keep_token_id=_request_token_id(request),
        reason="password_changed",
    )
    record_audit_log(
        db,
        actor_id=user.id,
        action="password_change",
        entity_type="auth",
        entity_id=user.id,
        request=request,
        details={"was_required": was_required, "other_sessions_revoked": revoked},
    )
    return user


@router.post("/bootstrap-admin", response_model=UserRead, status_code=status.HTTP_201_CREATED)
def bootstrap_admin(
    payload: UserCreate,
    request: Request,
    db: Session = Depends(get_db),
) -> User:
    """Create the first admin of a fresh install. Closed for good once it succeeds or any admin exists."""
    _require_bootstrap_allowed(request)
    user, default_hospital = create_first_admin(db, payload)
    record_audit_log(
        db,
        actor_id=user.id,
        hospital_id=default_hospital.id if default_hospital else None,
        action="bootstrap_admin",
        entity_type="user",
        entity_id=user.id,
        request=request,
        details={"email": user.email},
    )
    return user
