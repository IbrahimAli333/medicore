"""Application-level encryption for sensitive identifier fields.

Values are encrypted with Fernet (AES-128-CBC + HMAC) using a key resolved
from configuration. Ciphertext is stored with an explicit ``enc:v1:`` prefix
so encrypted values are self-describing and future key/version rotation can
detect what a stored value is without guessing.

Key resolution:
- ``FIELD_ENCRYPTION_KEY`` (env) when set — required in production.
- In non-production environments without an explicit key, a stable key is
  derived from ``SECRET_KEY`` so local development and tests work without
  extra configuration. Production refuses to boot on a missing or
  placeholder key (see ``app.core.config``).
"""

from __future__ import annotations

import base64
import hashlib
from functools import lru_cache
from typing import Optional

from cryptography.fernet import Fernet, InvalidToken
from sqlalchemy import Text
from sqlalchemy.types import TypeDecorator

ENCRYPTED_VALUE_PREFIX = "enc:v1:"
MASK_PREFIX = "••••"
MASK_VISIBLE_SUFFIX_LENGTH = 4

FIELD_ENCRYPTION_KEY_PLACEHOLDERS = {
    "change-me",
    "change-this-field-encryption-key-before-production",
}


class FieldCryptoError(RuntimeError):
    """Raised when a sensitive field value cannot be encrypted or decrypted."""


def validate_field_encryption_key(key: str) -> None:
    """Raise ``ValueError`` unless *key* is a usable Fernet key."""
    try:
        Fernet(key.encode("utf-8"))
    except (ValueError, TypeError) as exc:
        raise ValueError(
            "FIELD_ENCRYPTION_KEY must be a urlsafe base64-encoded 32-byte Fernet key"
        ) from exc


def derive_development_key(secret_key: str) -> str:
    """Derive a stable non-production Fernet key from SECRET_KEY."""
    digest = hashlib.sha256(f"{secret_key}:field-encryption:v1".encode("utf-8")).digest()
    return base64.urlsafe_b64encode(digest).decode("ascii")


def _resolve_key() -> str:
    from app.core.config import settings

    if settings.FIELD_ENCRYPTION_KEY:
        return settings.FIELD_ENCRYPTION_KEY
    if settings.is_production:
        # config validation refuses this state before the app can serve
        # traffic; guard again here for direct script/migration usage.
        raise FieldCryptoError("FIELD_ENCRYPTION_KEY must be configured in production")
    return derive_development_key(settings.SECRET_KEY)


@lru_cache(maxsize=4)
def _fernet_for_key(key: str) -> Fernet:
    return Fernet(key.encode("utf-8"))


def _fernet() -> Fernet:
    return _fernet_for_key(_resolve_key())


def is_encrypted_value(value: Optional[str]) -> bool:
    return bool(value) and value.startswith(ENCRYPTED_VALUE_PREFIX)


def encrypt_value(value: Optional[str]) -> Optional[str]:
    """Encrypt a plaintext value; ``None`` and already-encrypted values pass through."""
    if value is None or value == "":
        return value
    if is_encrypted_value(value):
        return value
    token = _fernet().encrypt(value.encode("utf-8")).decode("ascii")
    return f"{ENCRYPTED_VALUE_PREFIX}{token}"


def decrypt_value(value: Optional[str]) -> Optional[str]:
    """Decrypt a stored value.

    Values without the ``enc:v1:`` prefix are returned unchanged; this keeps
    reads working across the migration window where legacy plaintext rows may
    still exist.
    """
    if value is None or value == "":
        return value
    if not is_encrypted_value(value):
        return value
    token = value[len(ENCRYPTED_VALUE_PREFIX) :]
    try:
        return _fernet().decrypt(token.encode("ascii")).decode("utf-8")
    except InvalidToken as exc:
        raise FieldCryptoError(
            "Unable to decrypt stored sensitive field value; check FIELD_ENCRYPTION_KEY"
        ) from exc


def mask_identifier(value: Optional[str]) -> Optional[str]:
    """Mask an identifier for display, keeping at most the last 4 characters."""
    if value is None or value == "":
        return value
    if is_masked_value(value):
        return value
    if len(value) <= MASK_VISIBLE_SUFFIX_LENGTH:
        return MASK_PREFIX
    return f"{MASK_PREFIX}{value[-MASK_VISIBLE_SUFFIX_LENGTH:]}"


def is_masked_value(value: Optional[str]) -> bool:
    """True when *value* is a masked display form previously produced by us."""
    return bool(value) and value.startswith(MASK_PREFIX)


class EncryptedString(TypeDecorator):
    """SQLAlchemy type storing values encrypted at rest.

    Bound plaintext parameters are encrypted before hitting the database;
    loaded values are decrypted transparently. Backed by ``Text`` because
    Fernet ciphertext is longer than the original column limits.
    """

    impl = Text
    cache_ok = True

    def process_bind_param(self, value: Optional[str], dialect) -> Optional[str]:  # noqa: ARG002
        return encrypt_value(value)

    def process_result_value(self, value: Optional[str], dialect) -> Optional[str]:  # noqa: ARG002
        return decrypt_value(value)
