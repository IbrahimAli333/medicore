"""Failed sign-ins are recorded per account for admins, without enabling enumeration.

Uses real /auth/login calls. All accounts are fake and every password is
generated at runtime.
"""

from __future__ import annotations

import os
import secrets
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path
from uuid import UUID, uuid4

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker

import app.db.base  # noqa: F401 - register SQLAlchemy models for DB tests.
import app.services.audit as audit_service
from app.core.config import settings
from app.core.security import get_password_hash
from app.crud import user as user_crud
from app.db.session import get_db
from app.main import app
from app.models.enums import UserRole
from app.models.hospital import Hospital, UserHospitalMembership
from app.models.login_failure import AuthLoginFailure
from app.models.user import User
from app.services.auth_rate_limit import clear_all_login_rate_limits
from app.scripts import purge_login_failures as purge_script
from app.services.login_failures import email_fingerprint, purge_expired_login_failures

BACKEND_ROOT = Path(__file__).resolve().parents[2]
PASSWORD = secrets.token_urlsafe(16)
WRONG_PASSWORD = secrets.token_urlsafe(16)
PASSWORD_HASH = get_password_hash(PASSWORD)


def _test_database_url() -> str:
    database_url = os.getenv("TEST_DATABASE_URL")
    if not database_url:
        pytest.skip("TEST_DATABASE_URL is not configured")
    return database_url


@pytest.fixture(scope="module")
def db_engine():
    database_url = _test_database_url()
    os.environ["ALEMBIC_DATABASE_URL"] = database_url
    command.upgrade(Config(str(BACKEND_ROOT / "alembic.ini")), "head")
    engine = create_engine(database_url, pool_pre_ping=True)
    try:
        yield engine
    finally:
        engine.dispose()


@pytest.fixture()
def factory(db_engine, monkeypatch: pytest.MonkeyPatch):
    session_factory = sessionmaker(autocommit=False, autoflush=False, bind=db_engine)

    @contextmanager
    def test_system_session():
        with session_factory() as session:
            yield session

    def override_db():
        with session_factory() as session:
            try:
                yield session
                session.commit()
            except Exception:
                session.rollback()
                raise

    monkeypatch.setattr(audit_service, "system_session", test_system_session)
    monkeypatch.setattr(settings, "AUTH_LOGIN_RATE_LIMIT_BACKEND", "memory")
    clear_all_login_rate_limits()
    app.dependency_overrides[get_db] = override_db
    try:
        yield session_factory
    finally:
        app.dependency_overrides.clear()
        clear_all_login_rate_limits()


@dataclass(frozen=True)
class Site:
    suffix: str
    hospital_id: UUID
    admin_email: str
    hr_email: str
    doctor_id: UUID
    doctor_email: str
    inactive_id: UUID
    inactive_email: str
    outsider_id: UUID
    outsider_email: str


def _add(session, hospital_id: UUID | None, email: str, role: UserRole, *, active: bool = True) -> UUID:
    user_id = uuid4()
    session.add(User(id=user_id, email=email, hashed_password=PASSWORD_HASH, full_name="Fake", role=role, is_active=active))
    session.flush()
    if hospital_id is not None:
        session.add(
            UserHospitalMembership(user_id=user_id, hospital_id=hospital_id, role=role, is_active=active, is_default=True)
        )
    return user_id


@pytest.fixture()
def site(factory) -> Site:
    suffix = uuid4().hex[:10]
    hospital_id, other_hospital_id = uuid4(), uuid4()
    emails = {label: f"lf-{label}-{suffix}@example.com" for label in ("admin", "hr", "doctor", "inactive", "outsider")}
    with factory() as session:
        for hid, prefix in ((hospital_id, "LFH"), (other_hospital_id, "LFO")):
            session.add(Hospital(id=hid, name=f"{prefix} {suffix}", short_name=f"{prefix}{suffix[:6]}", timezone="UTC", country="AZ"))
        session.flush()
        _add(session, hospital_id, emails["admin"], UserRole.admin)
        _add(session, hospital_id, emails["hr"], UserRole.hr_staff)
        doctor_id = _add(session, hospital_id, emails["doctor"], UserRole.doctor)
        inactive_id = _add(session, hospital_id, emails["inactive"], UserRole.doctor, active=False)
        outsider_id = _add(session, other_hospital_id, emails["outsider"], UserRole.doctor)
        session.commit()
    return Site(
        suffix, hospital_id, emails["admin"], emails["hr"], doctor_id, emails["doctor"],
        inactive_id, emails["inactive"], outsider_id, emails["outsider"],
    )


def _login(email: str, password: str, *, user_agent: str = "fake-agent/1.0"):
    client = TestClient(app, headers={"User-Agent": user_agent})
    return client, client.post("/api/v1/auth/login", data={"username": email, "password": password})


def _failures(factory, **where) -> list[AuthLoginFailure]:
    with factory() as session:
        statement = select(AuthLoginFailure).order_by(AuthLoginFailure.created_at)
        for column, value in where.items():
            statement = statement.where(getattr(AuthLoginFailure, column) == value)
        rows = session.scalars(statement).all()
        for row in rows:
            session.expunge(row)
        return rows


def _stored_text(row: AuthLoginFailure) -> str:
    return " ".join(str(getattr(row, column.name)) for column in AuthLoginFailure.__table__.columns)


def _review(email: str, hospital_id: UUID, user_id: UUID, **params):
    client, login = _login(email, PASSWORD)
    assert login.status_code == 200
    return client.get(
        f"/api/v1/users/{user_id}/login-failures", params=params, headers={"X-Hospital-Id": str(hospital_id)}
    )


def test_wrong_password_is_recorded_against_the_account(factory, site: Site) -> None:
    _client, response = _login(site.doctor_email, WRONG_PASSWORD, user_agent="fake-browser/2.0")

    assert response.status_code == 401
    [row] = _failures(factory, user_id=site.doctor_id)
    assert row.reason == "invalid_password"
    assert row.ip_address == "testclient"
    assert row.user_agent == "fake-browser/2.0"
    assert row.email_fingerprint == email_fingerprint(site.doctor_email)
    stored = _stored_text(row)
    assert WRONG_PASSWORD not in stored and PASSWORD not in stored
    assert site.doctor_email not in stored


def test_unknown_email_is_recorded_without_the_typed_value(factory, site: Site) -> None:
    # People sometimes type a password into the email field; it must not be kept.
    typed = f"not-an-account-{site.suffix}@example.com"

    _client, response = _login(typed, WRONG_PASSWORD)

    assert response.status_code == 401
    [row] = _failures(factory, email_fingerprint=email_fingerprint(typed))
    assert row.user_id is None
    assert row.reason == "unknown_account"
    assert typed not in _stored_text(row)


def test_inactive_account_is_recorded_as_inactive(factory, site: Site) -> None:
    _client, response = _login(site.inactive_email, PASSWORD)

    assert response.status_code == 401
    assert [row.reason for row in _failures(factory, user_id=site.inactive_id)] == ["inactive_account"]


def test_rate_limited_attempts_are_recorded(factory, site: Site, monkeypatch) -> None:
    monkeypatch.setattr(settings, "AUTH_LOGIN_RATE_LIMIT_ATTEMPTS", 2)

    statuses = [_login(site.doctor_email, WRONG_PASSWORD)[1].status_code for _ in range(3)]

    assert statuses == [401, 401, 429]
    assert [row.reason for row in _failures(factory, user_id=site.doctor_id)] == [
        "invalid_password",
        "invalid_password",
        "rate_limited",
    ]


def test_successful_sign_in_records_nothing(factory, site: Site) -> None:
    assert _login(site.doctor_email, PASSWORD)[1].status_code == 200

    assert _failures(factory, user_id=site.doctor_id) == []


def test_callers_cannot_tell_accounts_apart(factory, site: Site) -> None:
    responses = [
        _login(site.doctor_email, WRONG_PASSWORD)[1],
        _login(f"missing-{site.suffix}@example.com", WRONG_PASSWORD)[1],
        _login(site.inactive_email, PASSWORD)[1],
    ]

    assert {response.status_code for response in responses} == {401}
    assert {response.text for response in responses} == {'{"detail":"Incorrect email or password"}'}
    header_names = [set(response.headers) - {"x-request-id", "date"} for response in responses]
    assert header_names[0] == header_names[1] == header_names[2]


def test_unknown_emails_still_spend_a_password_check(monkeypatch) -> None:
    calls: list[str] = []
    monkeypatch.setattr(user_crud, "verify_password", lambda password, hashed: calls.append(hashed) or False)

    class NoUsers:
        def scalar(self, _statement):
            return None

    assert user_crud.authenticate_user(NoUsers(), "nobody@example.com", WRONG_PASSWORD) is None
    assert len(calls) == 1 and calls[0].startswith("$2")


def test_admin_reviews_failures_per_user_newest_first(factory, site: Site) -> None:
    _login(site.doctor_email, WRONG_PASSWORD, user_agent="first/1")
    _login(site.doctor_email, WRONG_PASSWORD, user_agent="second/1")

    response = _review(site.admin_email, site.hospital_id, site.doctor_id)

    assert response.status_code == 200
    body = response.json()
    assert [item["user_agent"] for item in body] == ["second/1", "first/1"]
    assert {item["reason"] for item in body} == {"invalid_password"}
    assert set(body[0]) == {"id", "created_at", "reason", "ip_address", "user_agent"}
    limited = _review(site.admin_email, site.hospital_id, site.doctor_id, limit=1)
    assert len(limited.json()) == 1


def test_review_is_admin_only(factory, site: Site) -> None:
    response = _review(site.hr_email, site.hospital_id, site.doctor_id)

    assert response.status_code == 403


def test_review_is_limited_to_users_of_the_current_hospital(factory, site: Site) -> None:
    _login(site.outsider_email, WRONG_PASSWORD)

    response = _review(site.admin_email, site.hospital_id, site.outsider_id)

    assert response.status_code == 404


# Retention: rows hold IP addresses and user agents, so they expire.


def _aged_failure(factory, user_id: UUID | None, age_days: float) -> UUID:
    failure_id = uuid4()
    with factory() as session:
        session.add(
            AuthLoginFailure(
                id=failure_id,
                user_id=user_id,
                email_fingerprint="0" * 64,
                reason="invalid_password",
                ip_address="192.0.2.1",
                user_agent="aged/1",
                created_at=datetime.now(timezone.utc) - timedelta(days=age_days),
            )
        )
        session.commit()
    return failure_id


def _exists(factory, failure_id: UUID) -> bool:
    with factory() as session:
        return session.get(AuthLoginFailure, failure_id) is not None


def test_purge_deletes_only_records_past_retention(factory, site: Site) -> None:
    expired = _aged_failure(factory, site.doctor_id, 91)
    kept = _aged_failure(factory, site.doctor_id, 89)

    with factory() as session:
        deleted = purge_expired_login_failures(session)
        session.commit()

    assert deleted >= 1
    assert not _exists(factory, expired)
    assert _exists(factory, kept)


def test_retention_period_is_configurable(factory, site: Site, monkeypatch) -> None:
    monkeypatch.setattr(settings, "LOGIN_FAILURE_RETENTION_DAYS", 30)
    expired = _aged_failure(factory, site.doctor_id, 31)
    kept = _aged_failure(factory, site.doctor_id, 29)

    with factory() as session:
        purge_expired_login_failures(session)
        session.commit()

    assert not _exists(factory, expired)
    assert _exists(factory, kept)


def test_recording_a_failure_purges_expired_records(factory, site: Site) -> None:
    expired = _aged_failure(factory, None, 120)

    _login(site.doctor_email, WRONG_PASSWORD)

    assert not _exists(factory, expired)
    assert [row.reason for row in _failures(factory, user_id=site.doctor_id)] == ["invalid_password"]


def test_review_never_shows_records_past_retention(factory, site: Site) -> None:
    expired = _aged_failure(factory, site.doctor_id, 100)
    recent = _aged_failure(factory, site.doctor_id, 1)

    response = _review(site.admin_email, site.hospital_id, site.doctor_id)

    assert [item["id"] for item in response.json()] == [str(recent)]
    # Not purged yet (nothing new was recorded), but already invisible.
    assert _exists(factory, expired)


def test_purge_command_deletes_expired_records(factory, site: Site, monkeypatch, capsys) -> None:
    @contextmanager
    def test_system_session():
        with factory() as session:
            yield session

    monkeypatch.setattr(purge_script, "system_session", test_system_session)
    expired = _aged_failure(factory, site.doctor_id, 200)

    assert purge_script.main([]) == 0

    assert not _exists(factory, expired)
    assert "older than 90 days" in capsys.readouterr().out
