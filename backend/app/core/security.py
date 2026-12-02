from datetime import datetime, timedelta, timezone
from typing import Any, Optional, Union
from uuid import UUID

import bcrypt
import jwt
from jwt import PyJWTError

from app.core.config import settings


# bcrypt only reads the first 72 bytes. passlib (used before) truncated
# silently, so truncate the same way to keep existing hashes verifying.
BCRYPT_MAX_PASSWORD_BYTES = 72


class TokenDecodeError(Exception):
    """Raised when a session token cannot be validated."""


def _password_bytes(password: str) -> bytes:
    return password.encode("utf-8")[:BCRYPT_MAX_PASSWORD_BYTES]


def verify_password(plain_password: str, hashed_password: str) -> bool:
    try:
        return bcrypt.checkpw(_password_bytes(plain_password), hashed_password.encode("utf-8"))
    except ValueError:
        # Not a bcrypt hash (e.g. an empty or malformed value): never a match.
        return False


def get_password_hash(password: str) -> str:
    return bcrypt.hashpw(_password_bytes(password), bcrypt.gensalt()).decode("utf-8")


def create_access_token(
    subject: Union[str, UUID],
    expires_delta: Optional[timedelta] = None,
    additional_claims: Optional[dict[str, Any]] = None,
) -> str:
    expire = datetime.now(timezone.utc) + (expires_delta or timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES))
    to_encode: dict[str, Any] = {"exp": expire, "sub": str(subject)}
    if additional_claims:
        to_encode.update(additional_claims)
    return jwt.encode(to_encode, settings.SECRET_KEY, algorithm=settings.ALGORITHM)


def decode_access_token(token: str) -> dict[str, Any]:
    try:
        return jwt.decode(
            token,
            settings.SECRET_KEY,
            algorithms=[settings.ALGORITHM],
            options={"require": ["exp"]},
        )
    except PyJWTError as exc:
        raise TokenDecodeError from exc
