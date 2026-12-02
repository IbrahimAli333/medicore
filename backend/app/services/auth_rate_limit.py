from __future__ import annotations

from collections import defaultdict, deque
from datetime import datetime, timezone
from hashlib import sha256
from time import monotonic
from typing import Literal

from fastapi import HTTPException, Request, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models.auth_rate_limit import AuthLoginRateLimit

_attempts: dict[str, deque[float]] = defaultdict(deque)


def _identifier(request: Request, email: str) -> str:
    ip = request.client.host if request.client else "unknown"
    normalized = f"{ip}:{email.strip().lower()}"
    return sha256(f"{settings.SECRET_KEY}:{normalized}".encode("utf-8")).hexdigest()


def _backend_name() -> Literal["memory", "database"]:
    if settings.AUTH_LOGIN_RATE_LIMIT_BACKEND != "auto":
        return settings.AUTH_LOGIN_RATE_LIMIT_BACKEND
    if settings.ENVIRONMENT.lower() in {"local", "development", "test"}:
        return "memory"
    return "database"


def _prune(identifier: str, now: float) -> deque[float]:
    attempts = _attempts[identifier]
    while attempts and now - attempts[0] > settings.AUTH_LOGIN_RATE_LIMIT_WINDOW_SECONDS:
        attempts.popleft()
    return attempts


def _window_expired(first_attempt_at: datetime, now: datetime) -> bool:
    if first_attempt_at.tzinfo is None:
        first_attempt_at = first_attempt_at.replace(tzinfo=timezone.utc)
    return (now - first_attempt_at).total_seconds() > settings.AUTH_LOGIN_RATE_LIMIT_WINDOW_SECONDS


def _get_db_bucket(db: Session, identifier: str) -> AuthLoginRateLimit | None:
    return db.get(AuthLoginRateLimit, identifier, with_for_update=True)


def _check_memory_rate_limit(identifier: str) -> None:
    attempts = _prune(identifier, monotonic())
    if len(attempts) >= settings.AUTH_LOGIN_RATE_LIMIT_ATTEMPTS:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many login attempts. Try again later.",
        )


def _check_database_rate_limit(db: Session, identifier: str) -> None:
    now = datetime.now(timezone.utc)
    bucket = _get_db_bucket(db, identifier)
    if bucket and _window_expired(bucket.first_attempt_at, now):
        db.delete(bucket)
        db.commit()
        return
    if bucket and bucket.attempts >= settings.AUTH_LOGIN_RATE_LIMIT_ATTEMPTS:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many login attempts. Try again later.",
        )


def check_login_rate_limit(db: Session, request: Request, email: str) -> None:
    identifier = _identifier(request, email)
    if _backend_name() == "database":
        _check_database_rate_limit(db, identifier)
        return
    _check_memory_rate_limit(identifier)


def record_failed_login(db: Session, request: Request, email: str) -> None:
    identifier = _identifier(request, email)
    if _backend_name() == "database":
        now = datetime.now(timezone.utc)
        bucket = _get_db_bucket(db, identifier)
        if not bucket or _window_expired(bucket.first_attempt_at, now):
            bucket = AuthLoginRateLimit(identifier=identifier, attempts=1, first_attempt_at=now)
        else:
            bucket.attempts += 1
        db.add(bucket)
        try:
            db.commit()
        except IntegrityError:
            db.rollback()
            bucket = _get_db_bucket(db, identifier)
            if bucket and not _window_expired(bucket.first_attempt_at, now):
                bucket.attempts += 1
            else:
                bucket = AuthLoginRateLimit(identifier=identifier, attempts=1, first_attempt_at=now)
            db.add(bucket)
            db.commit()
        return

    attempts = _prune(identifier, monotonic())
    attempts.append(monotonic())


def clear_login_rate_limit(db: Session, request: Request, email: str) -> None:
    identifier = _identifier(request, email)
    if _backend_name() == "database":
        bucket = _get_db_bucket(db, identifier)
        if bucket:
            db.delete(bucket)
            db.commit()
        return
    _attempts.pop(identifier, None)


def clear_all_login_rate_limits() -> None:
    _attempts.clear()
