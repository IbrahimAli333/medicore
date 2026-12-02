"""Staff profile protection, session ending on admin resets, and account deactivation.

Signs in through /auth/login with real session cookies and CSRF tokens, so
session revocation and the login block are exercised end to end. All accounts
are fake and every password is generated at runtime.
"""

from __future__ import annotations

import os
import secrets
from contextlib import contextmanager
from dataclasses import dataclass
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
from app.db.session import get_db
from app.main import app
from app.models.audit_log import AuditLog
from app.models.enums import UserRole
from app.models.hospital import Hospital, UserHospitalMembership
from app.models.session import AuthSession
from app.models.user import User
from app.modules.staff.models import StaffModuleAssignment, StaffProfile
from app.services.auth_rate_limit import clear_all_login_rate_limits

BACKEND_ROOT = Path(__file__).resolve().parents[2]
PASSWORD = secrets.token_urlsafe(16)
NEW_PASSWORD = secrets.token_urlsafe(16)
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
class Account:
    user_id: UUID
    email: str
    profile_id: UUID


@dataclass(frozen=True)
class Site:
    hospital_id: UUID
    other_hospital_id: UUID
    admin: Account
    hr: Account
    peer_hr: Account
    other_admin: Account
    doctor: Account
    shared_doctor: Account
    bare_admin_id: UUID


def _account(session, suffix: str, label: str, role: UserRole, hospital_id: UUID) -> Account:
    user_id, profile_id = uuid4(), uuid4()
    email = f"ctl-{label}-{suffix}@example.com"
    session.add(
        User(id=user_id, email=email, hashed_password=PASSWORD_HASH, full_name=f"Fake {label}", role=role, is_active=True)
    )
    session.flush()
    session.add(
        UserHospitalMembership(user_id=user_id, hospital_id=hospital_id, role=role, is_active=True, is_default=True)
    )
    session.flush()
    session.add(
        StaffProfile(
            id=profile_id,
            hospital_id=hospital_id,
            user_id=user_id,
            employee_id=f"CTL-{label}-{suffix}",
            status="active",
            is_active=True,
        )
    )
    return Account(user_id=user_id, email=email, profile_id=profile_id)


@pytest.fixture()
def site(factory) -> Site:
    suffix = uuid4().hex[:10]
    hospital_id, other_hospital_id = uuid4(), uuid4()
    with factory() as session:
        for hid, prefix in ((hospital_id, "CTL"), (other_hospital_id, "CTO")):
            session.add(
                Hospital(id=hid, name=f"{prefix} Hospital {suffix}", short_name=f"{prefix}{suffix[:6]}", timezone="UTC", country="AZ")
            )
        session.flush()
        admin = _account(session, suffix, "admin", UserRole.admin, hospital_id)
        hr = _account(session, suffix, "hr", UserRole.hr_staff, hospital_id)
        peer_hr = _account(session, suffix, "peer-hr", UserRole.hr_staff, hospital_id)
        other_admin = _account(session, suffix, "other-admin", UserRole.admin, hospital_id)
        doctor = _account(session, suffix, "doctor", UserRole.doctor, hospital_id)
        shared_doctor = _account(session, suffix, "shared-doctor", UserRole.doctor, hospital_id)
        # Also a doctor in a hospital where neither admin nor hr has a membership.
        session.add(
            UserHospitalMembership(
                user_id=shared_doctor.user_id,
                hospital_id=other_hospital_id,
                role=UserRole.doctor,
                is_active=True,
                is_default=False,
            )
        )
        bare_admin_id = uuid4()
        session.add(
            User(
                id=bare_admin_id,
                email=f"ctl-bare-admin-{suffix}@example.com",
                hashed_password=PASSWORD_HASH,
                full_name="Fake Bare Admin",
                role=UserRole.admin,
                is_active=True,
            )
        )
        session.flush()
        session.add(
            UserHospitalMembership(
                user_id=bare_admin_id, hospital_id=hospital_id, role=UserRole.admin, is_active=True, is_default=True
            )
        )
        session.commit()
    return Site(hospital_id, other_hospital_id, admin, hr, peer_hr, other_admin, doctor, shared_doctor, bare_admin_id)


def _login(email: str, password: str = PASSWORD):
    client = TestClient(app)
    response = client.post("/api/v1/auth/login", data={"username": email, "password": password})
    return client, response


def _client(site: Site, account: Account) -> TestClient:
    client, response = _login(account.email)
    assert response.status_code == 200, response.text
    client.headers["X-Hospital-Id"] = str(site.hospital_id)
    return client


def _csrf(client: TestClient) -> dict[str, str]:
    return {settings.CSRF_HEADER_NAME: client.cookies.get(settings.CSRF_COOKIE_NAME) or ""}


def _profile(factory, profile_id: UUID) -> StaffProfile | None:
    with factory() as session:
        profile = session.get(StaffProfile, profile_id)
        if profile is not None:
            session.expunge(profile)
        return profile


def _user_row(factory, user_id: UUID) -> User:
    with factory() as session:
        user = session.get(User, user_id)
        session.expunge(user)
        return user


def _membership_active(factory, user_id: UUID, hospital_id: UUID) -> bool:
    with factory() as session:
        return session.scalar(
            select(UserHospitalMembership.is_active).where(
                UserHospitalMembership.user_id == user_id,
                UserHospitalMembership.hospital_id == hospital_id,
            )
        )


def _active_sessions(factory, user_id: UUID) -> int:
    with factory() as session:
        return len(
            session.scalars(
                select(AuthSession.id).where(AuthSession.user_id == user_id, AuthSession.revoked_at.is_(None))
            ).all()
        )


def _denied_reasons(factory, actor_id: UUID) -> list[str]:
    with factory() as session:
        rows = session.scalars(
            select(AuditLog).where(AuditLog.actor_id == actor_id, AuditLog.action == "access_denied")
        ).all()
    return [row.details.get("reason") for row in rows]


# 1. hr_staff cannot manage admin or hr_staff staff profiles


@pytest.mark.parametrize("target", ["admin", "peer_hr", "hr"])
def test_hr_cannot_update_privileged_staff_profile(factory, site: Site, target: str) -> None:
    account = getattr(site, target)
    hr = _client(site, site.hr)

    response = hr.patch(
        f"/api/v1/staff/{account.profile_id}", json={"title": "Renamed", "status": "suspended"}, headers=_csrf(hr)
    )

    assert response.status_code == 403
    profile = _profile(factory, account.profile_id)
    assert profile.title is None and profile.status == "active"
    assert _user_row(factory, account.user_id).is_active is True
    assert _denied_reasons(factory, site.hr.user_id) == ["privileged_account_protected"]


@pytest.mark.parametrize("target", ["admin", "peer_hr"])
def test_hr_cannot_delete_privileged_staff_profile(factory, site: Site, target: str) -> None:
    account = getattr(site, target)
    hr = _client(site, site.hr)

    response = hr.delete(f"/api/v1/staff/{account.profile_id}", headers=_csrf(hr))

    assert response.status_code == 403
    assert _profile(factory, account.profile_id) is not None


@pytest.mark.parametrize("target", ["admin", "peer_hr", "hr"])
def test_hr_cannot_assign_modules_to_privileged_staff(factory, site: Site, target: str) -> None:
    account = getattr(site, target)
    hr = _client(site, site.hr)

    response = hr.post(
        f"/api/v1/staff/{account.profile_id}/module-assignments", json={"module_key": "patients"}, headers=_csrf(hr)
    )

    assert response.status_code == 403
    with factory() as session:
        assert session.scalars(
            select(StaffModuleAssignment).where(StaffModuleAssignment.staff_profile_id == account.profile_id)
        ).all() == []


def test_hr_cannot_create_a_staff_profile_for_an_admin(factory, site: Site) -> None:
    hr = _client(site, site.hr)

    response = hr.post(
        "/api/v1/staff",
        json={"user_id": str(site.bare_admin_id), "employee_id": f"CTL-BARE-{uuid4().hex[:6]}"},
        headers=_csrf(hr),
    )

    assert response.status_code == 403
    with factory() as session:
        assert session.scalar(select(StaffProfile.id).where(StaffProfile.user_id == site.bare_admin_id)) is None


def test_hr_can_still_manage_clinical_staff_profiles(factory, site: Site) -> None:
    hr = _client(site, site.hr)

    updated = hr.patch(f"/api/v1/staff/{site.doctor.profile_id}", json={"title": "Consultant"}, headers=_csrf(hr))
    assigned = hr.post(
        f"/api/v1/staff/{site.doctor.profile_id}/module-assignments", json={"module_key": "patients"}, headers=_csrf(hr)
    )
    deleted = hr.delete(f"/api/v1/staff/{site.doctor.profile_id}", headers=_csrf(hr))

    assert (updated.status_code, assigned.status_code, deleted.status_code) == (200, 201, 204)


def test_admin_can_manage_hr_staff_profiles(factory, site: Site) -> None:
    admin = _client(site, site.admin)

    response = admin.patch(f"/api/v1/staff/{site.hr.profile_id}", json={"title": "HR Lead"}, headers=_csrf(admin))

    assert response.status_code == 200
    assert _profile(factory, site.hr.profile_id).title == "HR Lead"


# 2. Admin password resets end every session of the account


def test_admin_password_reset_ends_every_session_of_the_user(factory, site: Site) -> None:
    first, _ = _login(site.doctor.email)
    second, _ = _login(site.doctor.email)
    admin = _client(site, site.admin)
    assert _active_sessions(factory, site.doctor.user_id) == 2

    reset = admin.patch(f"/api/v1/users/{site.doctor.user_id}", json={"password": NEW_PASSWORD}, headers=_csrf(admin))

    assert reset.status_code == 200
    assert _active_sessions(factory, site.doctor.user_id) == 0
    assert first.get("/api/v1/auth/me").status_code == 401
    assert second.get("/api/v1/auth/me").status_code == 401
    assert admin.get("/api/v1/auth/me").status_code == 200
    with factory() as session:
        reasons = session.scalars(
            select(AuthSession.revoked_reason).where(AuthSession.user_id == site.doctor.user_id)
        ).all()
        audit = session.scalar(
            select(AuditLog).where(AuditLog.action == "update_user", AuditLog.entity_id == str(site.doctor.user_id))
        )
    assert set(reasons) == {"password_reset"}
    assert audit.details == {"fields": ["password"], "sessions_revoked": 2}


def test_edits_without_a_password_keep_sessions(factory, site: Site) -> None:
    doctor, _ = _login(site.doctor.email)
    admin = _client(site, site.admin)

    response = admin.patch(f"/api/v1/users/{site.doctor.user_id}", json={"full_name": "Fake Renamed"}, headers=_csrf(admin))

    assert response.status_code == 200
    assert doctor.get("/api/v1/auth/me").status_code == 200


# 3. Deactivation blocks sign-in everywhere and ends sessions


def _assert_deactivated(factory, site: Site, account: Account, session_client: TestClient) -> None:
    assert _user_row(factory, account.user_id).is_active is False
    assert _membership_active(factory, account.user_id, site.hospital_id) is False
    assert _active_sessions(factory, account.user_id) == 0
    assert session_client.get("/api/v1/auth/me").status_code == 401
    _client_after, login = _login(account.email)
    assert login.status_code == 401
    # Same answer as a wrong password: no hint that the account exists but is disabled.
    assert login.json()["detail"] == "Incorrect email or password"


def test_deactivating_a_user_account_blocks_login_and_ends_sessions(factory, site: Site) -> None:
    doctor, _ = _login(site.doctor.email)
    admin = _client(site, site.admin)

    response = admin.patch(f"/api/v1/users/{site.doctor.user_id}", json={"is_active": False}, headers=_csrf(admin))

    assert response.status_code == 200
    _assert_deactivated(factory, site, site.doctor, doctor)

    reactivated = admin.patch(f"/api/v1/users/{site.doctor.user_id}", json={"is_active": True}, headers=_csrf(admin))
    assert reactivated.status_code == 200
    assert _user_row(factory, site.doctor.user_id).is_active is True
    assert _login(site.doctor.email)[1].status_code == 200
    with factory() as session:
        actions = session.scalars(
            select(AuditLog.action).where(AuditLog.entity_id == str(site.doctor.user_id))
        ).all()
    assert {"deactivate_account", "reactivate_account"} <= set(actions)


@pytest.mark.parametrize("change", [{"status": "terminated"}, {"status": "suspended"}, {"is_active": False}])
def test_deactivating_a_staff_profile_deactivates_the_account(factory, site: Site, change: dict) -> None:
    doctor, _ = _login(site.doctor.email)
    hr = _client(site, site.hr)

    response = hr.patch(f"/api/v1/staff/{site.doctor.profile_id}", json=change, headers=_csrf(hr))

    assert response.status_code == 200
    _assert_deactivated(factory, site, site.doctor, doctor)

    restore = {"status": "active"} if "status" in change else {"is_active": True}
    assert hr.patch(f"/api/v1/staff/{site.doctor.profile_id}", json=restore, headers=_csrf(hr)).status_code == 200
    assert _user_row(factory, site.doctor.user_id).is_active is True
    assert _login(site.doctor.email)[1].status_code == 200


def test_leave_does_not_deactivate_the_account(factory, site: Site) -> None:
    doctor, _ = _login(site.doctor.email)
    hr = _client(site, site.hr)

    response = hr.patch(f"/api/v1/staff/{site.doctor.profile_id}", json={"status": "on_leave"}, headers=_csrf(hr))

    assert response.status_code == 200
    assert _user_row(factory, site.doctor.user_id).is_active is True
    assert doctor.get("/api/v1/auth/me").status_code == 200


def test_users_cannot_deactivate_themselves(factory, site: Site) -> None:
    admin = _client(site, site.admin)

    response = admin.patch(f"/api/v1/users/{site.admin.user_id}", json={"is_active": False}, headers=_csrf(admin))

    assert response.status_code == 403
    assert _user_row(factory, site.admin.user_id).is_active is True
    assert _denied_reasons(factory, site.admin.user_id) == ["self_account_status_change_not_allowed"]


@pytest.mark.parametrize("path", ["users", "staff"])
def test_deactivation_needs_scope_over_every_hospital_of_the_account(factory, site: Site, path: str) -> None:
    doctor, _ = _login(site.shared_doctor.email)
    hr = _client(site, site.hr)
    if path == "users":
        response = hr.patch(f"/api/v1/users/{site.shared_doctor.user_id}", json={"is_active": False}, headers=_csrf(hr))
    else:
        response = hr.patch(
            f"/api/v1/staff/{site.shared_doctor.profile_id}", json={"status": "terminated"}, headers=_csrf(hr)
        )

    assert response.status_code == 403
    assert _user_row(factory, site.shared_doctor.user_id).is_active is True
    assert _profile(factory, site.shared_doctor.profile_id).status == "active"
    assert doctor.get("/api/v1/auth/me").status_code == 200
    assert _denied_reasons(factory, site.hr.user_id) == ["account_status_change_outside_scope"]


def test_hr_cannot_deactivate_an_admin(factory, site: Site) -> None:
    hr = _client(site, site.hr)

    response = hr.patch(f"/api/v1/users/{site.other_admin.user_id}", json={"is_active": False}, headers=_csrf(hr))

    assert response.status_code == 403
    assert _user_row(factory, site.other_admin.user_id).is_active is True
