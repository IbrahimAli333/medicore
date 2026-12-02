from __future__ import annotations

import pytest
from cryptography.fernet import Fernet

from app.core import field_crypto
from app.core.field_crypto import (
    ENCRYPTED_VALUE_PREFIX,
    EncryptedString,
    FieldCryptoError,
    decrypt_value,
    derive_development_key,
    encrypt_value,
    is_encrypted_value,
    is_masked_value,
    mask_identifier,
    validate_field_encryption_key,
)


def test_encrypt_decrypt_round_trip() -> None:
    plaintext = "FAKE-ID-1001"
    stored = encrypt_value(plaintext)
    assert stored is not None
    assert stored.startswith(ENCRYPTED_VALUE_PREFIX)
    assert plaintext not in stored
    assert decrypt_value(stored) == plaintext


def test_none_and_empty_pass_through() -> None:
    assert encrypt_value(None) is None
    assert encrypt_value("") == ""
    assert decrypt_value(None) is None
    assert decrypt_value("") == ""


def test_already_encrypted_value_is_not_double_encrypted() -> None:
    stored = encrypt_value("AZE1234567")
    assert encrypt_value(stored) == stored


def test_legacy_plaintext_passes_through_decrypt() -> None:
    assert decrypt_value("legacy-plaintext") == "legacy-plaintext"
    assert is_encrypted_value("legacy-plaintext") is False


def test_tampered_ciphertext_raises_field_crypto_error() -> None:
    stored = encrypt_value("FAKE-ID-1001")
    assert stored is not None
    tampered = stored[:-2] + "xx"
    with pytest.raises(FieldCryptoError):
        decrypt_value(tampered)


def test_wrong_key_raises_field_crypto_error(monkeypatch: pytest.MonkeyPatch) -> None:
    stored = encrypt_value("FAKE-ID-1001")
    other_key = Fernet.generate_key().decode("ascii")
    monkeypatch.setattr(field_crypto, "_resolve_key", lambda: other_key)
    with pytest.raises(FieldCryptoError):
        decrypt_value(stored)


def test_derived_development_key_is_valid_and_stable() -> None:
    key = derive_development_key("some-secret")
    validate_field_encryption_key(key)
    assert key == derive_development_key("some-secret")
    assert key != derive_development_key("another-secret")


def test_validate_field_encryption_key_rejects_garbage() -> None:
    with pytest.raises(ValueError):
        validate_field_encryption_key("not-a-key")


def test_mask_identifier_keeps_last_four() -> None:
    assert mask_identifier("FAKE-ID-1001") == "••••1001"
    assert mask_identifier("AB12") == "••••"
    assert mask_identifier("A") == "••••"
    assert mask_identifier(None) is None
    assert mask_identifier("") == ""


def test_mask_identifier_is_idempotent() -> None:
    masked = mask_identifier("FAKE-ID-1001")
    assert mask_identifier(masked) == masked


def test_is_masked_value() -> None:
    assert is_masked_value("••••1001") is True
    assert is_masked_value("FAKE-ID-1001") is False
    assert is_masked_value(None) is False
    assert is_masked_value("") is False


def test_encrypted_string_type_round_trip() -> None:
    column_type = EncryptedString()
    stored = column_type.process_bind_param("FAKE-SGN-42", dialect=None)
    assert stored is not None
    assert stored.startswith(ENCRYPTED_VALUE_PREFIX)
    assert column_type.process_result_value(stored, dialect=None) == "FAKE-SGN-42"
    assert column_type.process_bind_param(None, dialect=None) is None
    assert column_type.process_result_value(None, dialect=None) is None
