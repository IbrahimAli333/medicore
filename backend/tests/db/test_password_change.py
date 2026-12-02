"""Self-service password change and the must-change-password flag, end to end.

These tests sign in through /auth/login with real session cookies and CSRF
tokens, so enforcement is exercised through the real auth dependencies.
All accounts and passwords are fake.
"""

from __future__ import annotations

import os
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from uuid import UUID, uuid4

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select, text
from sqlalchemy.orm import sessionmaker

import app.db.base  # noqa: F401 - register SQLAlchemy models for DB tests.
import app.services.audit as audit_service
from app.api.deps import PASSWORD_CHANGE_REQUIRED_DETAIL
from app.core.config import settings
from app.core.security import get_password_hash, verify_password
from app.db.session import get_db
from app.main import app
from app.models.audit_log import AuditLog
from app.models.enums import UserRole
from app.models.hospital import Hospital, UserHospitalMembership
from app.models.session import AuthSession
from app.models.user import User
from app.services.auth_rate_limit import clear_all_login_rate_limits

BACKEND_ROOT = Path(__file__).resolve().parents[2]
ADMIN_PASSWORD = "Fake-Admin-Password-1"
TEMP_PASSWORD = "Fake-Temp-Password-1"
NEW_PASSWORD = "Fake-New-Password-2"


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
def session_factory(db_engine, monkeypatch: pytest.MonkeyPatch):
    factory = sessionmaker(autocommit=False, autoflush=False, bind=db_engine)

    @contextmanager
    def test_system_session():
        with factory() as session:
            yield session

    def override_db():
        with factory() as session:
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
        yield factory
    finally:
        app.dependency_overrides.clear()
        clear_all_login_rate_limits()


@dataclass(frozen=True)
class Accounts:
    suffix: str
    hospital_id: UUID
    admin_id: UUID
    admin_email: str


@pytest.fixture()
def accounts(session_factory) -> Accounts:
    suffix = uuid4().hex[:10]
    hospital_id = uuid4()
    admin_id = uuid4()
    admin_email = f"pwd-admin-{suffix}@example.com"
    with session_factory() as session:
        session.add(
            Hospital(
                id=hospital_id,
                name=f"Password Test Hospital {suffix}",
                short_name=f"PTH{suffix[:6]}",
                timezone="UTC",
                country="US",
            )
        )
        session.add(
            User(
                id=admin_id,
                email=admin_email,
                hashed_password=get_password_hash(ADMIN_PASSWORD),
                full_name="Fake Admin",
                role=UserRole.admin,
                is_active=True,
            )
        )
        session.flush()
        session.add(
            UserHospitalMembership(
                user_id=admin_id,
                hospital_id=hospital_id,
                role=UserRole.admin,
                is_active=True,
                is_default=True,
            )
        )
        session.commit()
    return Accounts(suffix=suffix, hospital_id=hospital_id, admin_id=admin_id, admin_email=admin_email)


def _login(email: str, password: str) -> tuple[TestClient, object]:
    client = TestClient(app)
    response = client.post("/api/v1/auth/login", data={"username": email, "password": password})
    return client, response


def _csrf(client: TestClient) -> dict[str, str]:
    return {settings.CSRF_HEADER_NAME: client.cookies.get(settings.CSRF_COOKIE_NAME) or ""}


def _admin_client(accounts: Accounts) -> TestClient:
    client, response = _login(accounts.admin_email, ADMIN_PASSWORD)
    assert response.status_code == 200
    client.headers["X-Hospital-Id"] = str(accounts.hospital_id)
    return client


def _create_user(accounts: Accounts, label: str = "doctor") -> tuple[UUID, str]:
    admin = _admin_client(accounts)
    email = f"pwd-{label}-{accounts.suffix}@example.com"
    response = admin.post(
        "/api/v1/users",
        json={"email": email, "full_name": f"Fake {label}", "password": TEMP_PASSWORD, "role": "doctor"},
        headers=_csrf(admin),
    )
    assert response.status_code == 201, response.text
    assert response.json()["must_change_password"] is True
    return UUID(response.json()["id"]), email


def _user(session_factory, user_id: UUID) -> User:
    with session_factory() as session:
        user = session.get(User, user_id)
        session.expunge(user)
        return user


def _change(client: TestClient, current: str, new: str):
    return client.post(
        "/api/v1/auth/change-password",
        json={"current_password": current, "new_password": new},
        headers=_csrf(client),
    )


def test_existing_rows_default_to_not_requiring_a_change(session_factory, accounts: Accounts) -> None:
    user_id = uuid4()
    with session_factory() as session:
        session.execute(
            text(
                "INSERT INTO users (id, email, hashed_password, full_name, role, is_active) "
                "VALUES (:id, :email, 'x', 'Fake Legacy', 'doctor', true)"
            ),
            {"id": user_id, "email": f"pwd-legacy-{accounts.suffix}@example.com"},
        )
        session.commit()

    assert _user(session_factory, user_id).must_change_password is False


def test_new_user_accounts_must_change_password(session_factory, accounts: Accounts) -> None:
    user_id, _email = _create_user(accounts)

    assert _user(session_factory, user_id).must_change_password is True


def test_new_staff_accounts_must_change_password(session_factory, accounts: Accounts) -> None:
    admin = _admin_client(accounts)
    response = admin.post(
        "/api/v1/staff/accounts",
        json={
            "user": {
                "email": f"pwd-staff-{accounts.suffix}@example.com",
                "full_name": "Fake Nurse",
                "password": TEMP_PASSWORD,
                "role": "nurse",
            },
            "profile": {"employee_id": f"EMP-PWD-{accounts.suffix}", "status": "active"},
        },
        headers=_csrf(admin),
    )

    assert response.status_code == 201, response.text
    assert _user(session_factory, UUID(response.json()["user"]["id"])).must_change_password is True


def test_flagged_user_can_sign_in_but_only_reach_password_change(session_factory, accounts: Accounts) -> None:
    _user_id, email = _create_user(accounts)

    client, login = _login(email, TEMP_PASSWORD)

    assert login.status_code == 200
    assert login.json()["must_change_password"] is True
    assert client.get("/api/v1/auth/me").json()["must_change_password"] is True
    for path in ("/api/v1/me/hospitals", "/api/v1/users", "/api/v1/patients"):
        blocked = client.get(path, headers={"X-Hospital-Id": str(accounts.hospital_id)})
        assert blocked.status_code == 403, path
        assert blocked.json()["detail"] == PASSWORD_CHANGE_REQUIRED_DETAIL
    assert client.post("/api/v1/auth/logout", headers=_csrf(client)).status_code == 204


def test_password_change_clears_the_flag_and_rotates_the_password(session_factory, accounts: Accounts) -> None:
    user_id, email = _create_user(accounts)
    client, _login_response = _login(email, TEMP_PASSWORD)

    response = _change(client, TEMP_PASSWORD, NEW_PASSWORD)

    assert response.status_code == 200, response.text
    assert response.json()["must_change_password"] is False
    user = _user(session_factory, user_id)
    assert user.must_change_password is False
    assert verify_password(NEW_PASSWORD, user.hashed_password)
    assert client.get("/api/v1/me/hospitals").status_code == 200
    assert _login(email, TEMP_PASSWORD)[1].status_code == 401
    assert _login(email, NEW_PASSWORD)[1].status_code == 200
    with session_factory() as session:
        audit = session.scalar(
            select(AuditLog).where(AuditLog.actor_id == user_id, AuditLog.action == "password_change")
        )
    assert audit is not None
    assert audit.details["was_required"] is True
    assert NEW_PASSWORD not in str(audit.details)


def test_signed_in_user_can_change_password_without_the_flag(session_factory, accounts: Accounts) -> None:
    client = _admin_client(accounts)

    response = _change(client, ADMIN_PASSWORD, NEW_PASSWORD)

    assert response.status_code == 200
    assert verify_password(NEW_PASSWORD, _user(session_factory, accounts.admin_id).hashed_password)


def test_wrong_current_password_is_rejected_and_audited(session_factory, accounts: Accounts) -> None:
    user_id, email = _create_user(accounts)
    client, _login_response = _login(email, TEMP_PASSWORD)

    response = _change(client, "Not-The-Password-1", NEW_PASSWORD)

    # 400, not 401: the session is still valid and the frontend must not sign the user out.
    assert response.status_code == 400
    user = _user(session_factory, user_id)
    assert user.must_change_password is True
    assert verify_password(TEMP_PASSWORD, user.hashed_password)
    with session_factory() as session:
        actions = session.scalars(select(AuditLog.action).where(AuditLog.actor_id == user_id)).all()
    assert "password_change_failure" in actions


def test_wrong_current_passwords_are_rate_limited(session_factory, accounts: Accounts, monkeypatch) -> None:
    monkeypatch.setattr(settings, "AUTH_LOGIN_RATE_LIMIT_ATTEMPTS", 2)
    _user_id, email = _create_user(accounts)
    client, _login_response = _login(email, TEMP_PASSWORD)

    statuses = [_change(client, "Not-The-Password-1", NEW_PASSWORD).status_code for _ in range(3)]

    assert statuses == [400, 400, 429]
    assert _change(client, TEMP_PASSWORD, NEW_PASSWORD).status_code == 429


@pytest.mark.parametrize(
    ("new_password", "status_code"),
    [(TEMP_PASSWORD, 400), ("short", 422), ("x" * 129, 422)],
)
def test_new_password_must_differ_and_meet_length(
    session_factory, accounts: Accounts, new_password: str, status_code: int
) -> None:
    user_id, email = _create_user(accounts)
    client, _login_response = _login(email, TEMP_PASSWORD)

    response = _change(client, TEMP_PASSWORD, new_password)

    assert response.status_code == status_code
    assert _user(session_factory, user_id).must_change_password is True


def test_password_change_requires_csrf_header(session_factory, accounts: Accounts) -> None:
    _user_id, email = _create_user(accounts)
    client, _login_response = _login(email, TEMP_PASSWORD)

    response = client.post(
        "/api/v1/auth/change-password",
        json={"current_password": TEMP_PASSWORD, "new_password": NEW_PASSWORD},
    )

    assert response.status_code == 403


def test_password_change_requires_a_session() -> None:
    response = TestClient(app).post(
        "/api/v1/auth/change-password",
        json={"current_password": TEMP_PASSWORD, "new_password": NEW_PASSWORD},
    )

    assert response.status_code == 401


def test_password_change_revokes_other_sessions_only(session_factory, accounts: Accounts) -> None:
    user_id, email = _create_user(accounts)
    first, _ = _login(email, TEMP_PASSWORD)
    second, _ = _login(email, TEMP_PASSWORD)

    assert _change(first, TEMP_PASSWORD, NEW_PASSWORD).status_code == 200

    assert first.get("/api/v1/auth/me").status_code == 200
    assert second.get("/api/v1/auth/me").status_code == 401
    with session_factory() as session:
        reasons = session.scalars(
            select(AuthSession.revoked_reason).where(AuthSession.user_id == user_id)
        ).all()
    assert sorted(reason or "active" for reason in reasons) == ["active", "password_changed"]


def test_admin_reset_sets_the_flag_ends_sessions_and_gates_the_next_login(session_factory, accounts: Accounts) -> None:
    user_id, email = _create_user(accounts)
    user_client, _ = _login(email, TEMP_PASSWORD)
    assert _change(user_client, TEMP_PASSWORD, NEW_PASSWORD).status_code == 200
    assert user_client.get("/api/v1/me/hospitals").status_code == 200

    admin = _admin_client(accounts)
    reset = admin.patch(f"/api/v1/users/{user_id}", json={"password": TEMP_PASSWORD}, headers=_csrf(admin))

    assert reset.status_code == 200
    assert reset.json()["must_change_password"] is True
    # The existing session is ended outright.
    assert user_client.get("/api/v1/me/hospitals").status_code == 401
    # Signing in again with the temporary password only reaches the change-password gate.
    fresh, login = _login(email, TEMP_PASSWORD)
    assert login.status_code == 200
    blocked = fresh.get("/api/v1/me/hospitals")
    assert blocked.status_code == 403
    assert blocked.json()["detail"] == PASSWORD_CHANGE_REQUIRED_DETAIL


def test_admin_edit_without_password_keeps_the_flag_unchanged(session_factory, accounts: Accounts) -> None:
    user_id, email = _create_user(accounts)
    user_client, _ = _login(email, TEMP_PASSWORD)
    assert _change(user_client, TEMP_PASSWORD, NEW_PASSWORD).status_code == 200

    admin = _admin_client(accounts)
    response = admin.patch(f"/api/v1/users/{user_id}", json={"full_name": "Fake Renamed"}, headers=_csrf(admin))

    assert response.status_code == 200
    assert _user(session_factory, user_id).must_change_password is False
