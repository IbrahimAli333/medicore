from __future__ import annotations

from datetime import datetime, timezone
from typing import Optional
from uuid import UUID

from fastapi import Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.session import AuthSession


def create_auth_session(
    db: Session,
    *,
    user_id: UUID,
    token_id: str,
    expires_at: datetime,
    request: Request,
) -> AuthSession:
    session = AuthSession(
        user_id=user_id,
        token_id=token_id,
        expires_at=expires_at,
        ip_address=request.client.host if request.client else None,
        user_agent=request.headers.get("user-agent"),
    )
    db.add(session)
    db.commit()
    db.refresh(session)
    return session


def get_auth_session(db: Session, token_id: str) -> AuthSession | None:
    return db.scalar(select(AuthSession).where(AuthSession.token_id == token_id))


def is_auth_session_active(db: Session, token_id: str) -> bool:
    session = get_auth_session(db, token_id)
    if session is None:
        return False
    if session.revoked_at is not None:
        return False
    expires_at = session.expires_at
    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=timezone.utc)
    return expires_at > datetime.now(timezone.utc)


def revoke_auth_session(db: Session, token_id: str, *, reason: str) -> AuthSession | None:
    session = get_auth_session(db, token_id)
    if session is None:
        return None
    if session.revoked_at is None:
        session.revoked_at = datetime.now(timezone.utc)
        session.revoked_reason = reason
        db.add(session)
        db.commit()
        db.refresh(session)
    return session


def revoke_other_auth_sessions(
    db: Session,
    user_id: UUID,
    *,
    keep_token_id: Optional[str],
    reason: str,
) -> int:
    """Revoke every unrevoked session of the user except ``keep_token_id``."""
    statement = select(AuthSession).where(AuthSession.user_id == user_id, AuthSession.revoked_at.is_(None))
    if keep_token_id:
        statement = statement.where(AuthSession.token_id != keep_token_id)
    sessions = db.scalars(statement).all()
    now = datetime.now(timezone.utc)
    for session in sessions:
        session.revoked_at = now
        session.revoked_reason = reason
        db.add(session)
    db.flush()
    return len(sessions)
