import bcrypt

from app.core.security import get_password_hash, verify_password


def test_hash_round_trip() -> None:
    hashed = get_password_hash("Staff123!")

    assert hashed.startswith("$2b$")
    assert verify_password("Staff123!", hashed)
    assert not verify_password("staff123!", hashed)


def test_existing_2b_and_2a_hashes_still_verify() -> None:
    for prefix in (b"2b", b"2a"):
        legacy = bcrypt.hashpw(b"Staff123!", bcrypt.gensalt(rounds=4, prefix=prefix)).decode()

        assert verify_password("Staff123!", legacy)


def test_passwords_longer_than_72_bytes_match_on_the_first_72_like_passlib() -> None:
    long_password = "x" * 72 + "tail-one"
    hashed = get_password_hash(long_password)

    assert verify_password("x" * 72 + "tail-two", hashed)
    assert not verify_password("x" * 71, hashed)


def test_malformed_hash_never_matches() -> None:
    assert not verify_password("anything", "")
    assert not verify_password("anything", "not-a-bcrypt-hash")
