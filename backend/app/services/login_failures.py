"""Failed sign-in records for admins, without helping anyone enumerate accounts.

The caller of /auth/login always gets the same 401 whatever went wrong; only
admins, through GET /users/{id}/login-failures, see the recorded reason. The
typed password and email are never stored.

Rows hold IP addresses and user agents, so they are kept for
``LOGIN_FAILURE_RETENTION_DAYS`` only. Expired rows are deleted whenever a new
failure is recorded, hourly by the notifications worker, and on demand with
``python -m app.scripts.purge_login_failures``; reads never return them.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from hashlib import sha256
from typing import Optional

from fastapi import Request
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models.login_failure import AuthLoginFailure
from app.models.user import User

USER_AGENT_MAX_LENGTH = 512


def email_fingerprint(email: str) -> str:
    normalized = email.strip().lower()
    return sha256(f"{settings.SECRET_KEY}:{normalized}".encode("utf-8")).hexdigest()


def retention_cutoff(now: Optional[datetime] = None) -> datetime:
    """Records created before this moment are past retention."""
    return (now or datetime.now(timezone.utc)) - timedelta(days=settings.LOGIN_FAILURE_RETENTION_DAYS)


def purge_expired_login_failures(db: Session, *, now: Optional[datetime] = None) -> int:
    """Delete failed sign-in records older than the retention period. Returns how many."""
    result = db.execute(delete(AuthLoginFailure).where(AuthLoginFailure.created_at < retention_cutoff(now)))
    return result.rowcount or 0


def record_login_failure(
    db: Session,
    request: Request,
    *,
    email: str,
    reason: Optional[str] = None,
) -> AuthLoginFailure:
    """Record a failed attempt, linked to the account when one has this email.

    With ``reason=None`` the reason is derived: ``invalid_password`` for an
    existing account, ``unknown_account`` otherwise.
    """
    account_id = db.scalar(select(User.id).where(User.email == email.strip().lower()))
    if reason is None:
        reason = "invalid_password" if account_id else "unknown_account"
    user_agent = request.headers.get("user-agent")
    failure = AuthLoginFailure(
        user_id=account_id,
        email_fingerprint=email_fingerprint(email),
        reason=reason,
        ip_address=request.client.host if request.client else None,
        user_agent=user_agent[:USER_AGENT_MAX_LENGTH] if user_agent else None,
    )
    db.add(failure)
    # Uses the created_at index, so this stays cheap even under a password-spraying burst.
    purge_expired_login_failures(db)
    db.flush()
    return failure
