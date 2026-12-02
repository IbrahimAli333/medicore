from __future__ import annotations

import os
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from uuid import UUID, uuid4

import pytest
from alembic import command
from alembic.config import Config
from fastapi import Depends
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session, sessionmaker

import app.db.base  # noqa: F401 - register SQLAlchemy models for DB tests.
import app.services.audit as audit_service
from app.api import deps as deps_module
from app.core.security import get_password_hash
from app.db.session import get_db
from app.main import app
from app.models.audit_log import AuditLog
from app.models.enums import UserRole
from app.models.hospital import Hospital, UserHospitalMembership
from app.models.user import User
from app.modules.staff.models import StaffProfile

BACKEND_ROOT = Path(__file__).resolve().parents[2]
ORIGINAL_HASH = get_password_hash("Original-Password-1")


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
def db_session_factory(db_engine, monkeypatch: pytest.MonkeyPatch):
    session_factory = sessionmaker(autocommit=False, autoflush=False, bind=db_engine)

    @contextmanager
    def test_system_session():
        with session_factory() as session:
            yield session

    # Durable access_denied audits open their own session; point it at the test database.
    monkeypatch.setattr(audit_service, "system_session", test_system_session)
    return session_factory


@dataclass(frozen=True)
class RoleFixture:
    suffix: str
    hospital_id: UUID
    other_hospital_id: UUID
    admin_id: UUID
    hr_id: UUID
    peer_hr_id: UUID
    target_admin_id: UUID
    doctor_id: UUID
    cross_admin_id: UUID
    cross_admin_email: str


def _user(user_id: UUID, email: str, role: UserRole) -> User:
    return User(
        id=user_id,
        email=email,
        hashed_password=ORIGINAL_HASH,
        full_name=f"Role Test {role.value}",
        role=role,
        is_active=True,
    )


def _membership(user_id: UUID, hospital_id: UUID, role: UserRole, *, is_default: bool = True) -> UserHospitalMembership:
    return UserHospitalMembership(
        user_id=user_id,
        hospital_id=hospital_id,
        role=role,
        is_active=True,
        is_default=is_default,
    )


@pytest.fixture()
def roles(db_session_factory) -> RoleFixture:
    suffix = uuid4().hex[:10]
    hospital_id = uuid4()
    other_hospital_id = uuid4()
    admin_id = uuid4()
    hr_id = uuid4()
    peer_hr_id = uuid4()
    target_admin_id = uuid4()
    doctor_id = uuid4()
    cross_admin_id = uuid4()
    cross_admin_email = f"role-cross-admin-{suffix}@example.com"

    with db_session_factory() as session:
        session.add_all(
            [
                Hospital(
                    id=hospital_id,
                    name=f"Role Assignment Hospital {suffix}",
                    short_name=f"RAH{suffix[:6]}",
                    timezone="UTC",
                    country="US",
                ),
                Hospital(
                    id=other_hospital_id,
                    name=f"Role Assignment Other Hospital {suffix}",
                    short_name=f"RAO{suffix[:6]}",
                    timezone="UTC",
                    country="US",
                ),
            ]
        )
        session.add_all(
            [
                _user(admin_id, f"role-admin-{suffix}@example.com", UserRole.admin),
                _user(hr_id, f"role-hr-{suffix}@example.com", UserRole.hr_staff),
                _user(peer_hr_id, f"role-peer-hr-{suffix}@example.com", UserRole.hr_staff),
                _user(target_admin_id, f"role-target-admin-{suffix}@example.com", UserRole.admin),
                _user(doctor_id, f"role-doctor-{suffix}@example.com", UserRole.doctor),
                _user(cross_admin_id, cross_admin_email, UserRole.receptionist),
            ]
        )
        session.flush()
        session.add_all(
            [
                _membership(admin_id, hospital_id, UserRole.admin),
                _membership(hr_id, hospital_id, UserRole.hr_staff),
                _membership(peer_hr_id, hospital_id, UserRole.hr_staff),
                _membership(target_admin_id, hospital_id, UserRole.admin),
                _membership(doctor_id, hospital_id, UserRole.doctor),
                # Receptionist here, admin in another hospital: sharing one global password.
                _membership(cross_admin_id, hospital_id, UserRole.receptionist),
                _membership(cross_admin_id, other_hospital_id, UserRole.admin, is_default=False),
            ]
        )
        session.flush()
        session.add_all(
            [
                StaffProfile(
                    hospital_id=hospital_id,
                    user_id=hr_id,
                    employee_id=f"HR-{suffix}",
                    status="active",
                    is_active=True,
                ),
                StaffProfile(
                    hospital_id=hospital_id,
                    user_id=peer_hr_id,
                    employee_id=f"HRP-{suffix}",
                    status="active",
                    is_active=True,
                ),
            ]
        )
        session.commit()

    return RoleFixture(
        suffix=suffix,
        hospital_id=hospital_id,
        other_hospital_id=other_hospital_id,
        admin_id=admin_id,
        hr_id=hr_id,
        peer_hr_id=peer_hr_id,
        target_admin_id=target_admin_id,
        doctor_id=doctor_id,
        cross_admin_id=cross_admin_id,
        cross_admin_email=cross_admin_email,
    )


@contextmanager
def _client_as(session_factory, user_id: UUID):
    def override_db():
        with session_factory() as session:
            try:
                yield session
                session.commit()
            except Exception:
                session.rollback()
                raise

    def override_current_user(db: Session = Depends(get_db)):
        return db.get(User, user_id)

    app.dependency_overrides[get_db] = override_db
    app.dependency_overrides[deps_module.get_current_user] = override_current_user
    try:
        yield TestClient(app)
    finally:
        app.dependency_overrides.clear()


def _headers(fixture: RoleFixture) -> dict[str, str]:
    return {"X-Hospital-Id": str(fixture.hospital_id)}


def _post(session_factory, fixture: RoleFixture, actor_id: UUID, path: str, json: dict):
    with _client_as(session_factory, actor_id) as client:
        return client.post(path, json=json, headers=_headers(fixture))


def _patch(session_factory, fixture: RoleFixture, actor_id: UUID, user_id: UUID, json: dict):
    with _client_as(session_factory, actor_id) as client:
        return client.patch(f"/api/v1/users/{user_id}", json=json, headers=_headers(fixture))


def _user_payload(fixture: RoleFixture, role: UserRole, label: str) -> dict:
    return {
        "email": f"role-new-{label}-{fixture.suffix}@example.com",
        "full_name": f"New {label}",
        "password": "Password123!",
        "role": role.value,
    }


def _staff_account_payload(fixture: RoleFixture, role: UserRole, label: str) -> dict:
    return {
        "user": _user_payload(fixture, role, label),
        "profile": {"employee_id": f"EMP-{label}-{fixture.suffix}", "status": "active"},
    }


def _membership_role(session_factory, user_id: UUID, hospital_id: UUID) -> UserRole | None:
    with session_factory() as session:
        return session.scalar(
            select(UserHospitalMembership.role).where(
                UserHospitalMembership.user_id == user_id,
                UserHospitalMembership.hospital_id == hospital_id,
            )
        )


def _password_hash(session_factory, user_id: UUID) -> str:
    with session_factory() as session:
        return session.get(User, user_id).hashed_password


def _user_exists(session_factory, email: str) -> bool:
    with session_factory() as session:
        return session.scalar(select(User.id).where(User.email == email)) is not None


def _denied_reasons(session_factory, actor_id: UUID) -> list[str]:
    with session_factory() as session:
        rows = session.scalars(
            select(AuditLog).where(AuditLog.actor_id == actor_id, AuditLog.action == "access_denied")
        ).all()
    assert all(row.hospital_id is not None and row.entity_type == "user" for row in rows)
    return [row.details.get("reason") for row in rows]


# POST /api/v1/users


@pytest.mark.parametrize("role", [UserRole.admin, UserRole.hr_staff])
def test_hr_staff_cannot_create_privileged_user(db_session_factory, roles: RoleFixture, role: UserRole) -> None:
    payload = _user_payload(roles, role, f"user-{role.value}")

    response = _post(db_session_factory, roles, roles.hr_id, "/api/v1/users", payload)

    assert response.status_code == 403
    assert not _user_exists(db_session_factory, payload["email"])
    assert _denied_reasons(db_session_factory, roles.hr_id) == ["role_assignment_not_allowed"]


def test_hr_staff_cannot_grant_admin_membership_to_existing_user(db_session_factory, roles: RoleFixture) -> None:
    existing_id = uuid4()
    email = f"role-existing-{roles.suffix}@example.com"
    with db_session_factory() as session:
        session.add(_user(existing_id, email, UserRole.doctor))
        session.flush()
        session.add(_membership(existing_id, roles.other_hospital_id, UserRole.doctor))
        session.commit()
    payload = _user_payload(roles, UserRole.admin, "existing")
    payload["email"] = email

    response = _post(db_session_factory, roles, roles.hr_id, "/api/v1/users", payload)

    assert response.status_code == 403
    assert _membership_role(db_session_factory, existing_id, roles.hospital_id) is None
    assert _denied_reasons(db_session_factory, roles.hr_id) == ["role_assignment_not_allowed"]


def test_hr_staff_can_create_clinical_user(db_session_factory, roles: RoleFixture) -> None:
    payload = _user_payload(roles, UserRole.doctor, "doctor")

    response = _post(db_session_factory, roles, roles.hr_id, "/api/v1/users", payload)

    assert response.status_code == 201
    assert response.json()["role"] == "doctor"


def test_admin_can_create_admin_user(db_session_factory, roles: RoleFixture) -> None:
    payload = _user_payload(roles, UserRole.admin, "admin-by-admin")

    response = _post(db_session_factory, roles, roles.admin_id, "/api/v1/users", payload)

    assert response.status_code == 201
    assert response.json()["role"] == "admin"


# PATCH /api/v1/users/{id}


def test_hr_staff_cannot_promote_self_to_admin(db_session_factory, roles: RoleFixture) -> None:
    response = _patch(db_session_factory, roles, roles.hr_id, roles.hr_id, {"role": "admin"})

    assert response.status_code == 403
    assert _membership_role(db_session_factory, roles.hr_id, roles.hospital_id) == UserRole.hr_staff
    assert _denied_reasons(db_session_factory, roles.hr_id) == ["self_role_change_not_allowed"]


def test_hr_staff_cannot_change_own_role_even_to_lower_role(db_session_factory, roles: RoleFixture) -> None:
    response = _patch(db_session_factory, roles, roles.hr_id, roles.hr_id, {"role": "doctor"})

    assert response.status_code == 403
    assert _membership_role(db_session_factory, roles.hr_id, roles.hospital_id) == UserRole.hr_staff


def test_hr_staff_can_update_own_name_with_unchanged_role(db_session_factory, roles: RoleFixture) -> None:
    response = _patch(
        db_session_factory,
        roles,
        roles.hr_id,
        roles.hr_id,
        {"full_name": "HR Renamed", "role": "hr_staff"},
    )

    assert response.status_code == 200
    assert response.json()["full_name"] == "HR Renamed"


@pytest.mark.parametrize("actor", ["hr_id", "admin_id"])
def test_own_password_cannot_be_changed_through_account_management(
    db_session_factory, roles: RoleFixture, actor: str
) -> None:
    # PATCH /users/{id} does not check the current password; /auth/change-password does.
    actor_id = getattr(roles, actor)
    response = _patch(db_session_factory, roles, actor_id, actor_id, {"password": "New-Password-123"})

    assert response.status_code == 403
    assert _password_hash(db_session_factory, actor_id) == ORIGINAL_HASH
    assert _denied_reasons(db_session_factory, actor_id) == ["self_password_change_requires_current_password"]


def test_hr_staff_cannot_promote_other_user_to_admin(db_session_factory, roles: RoleFixture) -> None:
    response = _patch(db_session_factory, roles, roles.hr_id, roles.doctor_id, {"role": "admin"})

    assert response.status_code == 403
    assert _membership_role(db_session_factory, roles.doctor_id, roles.hospital_id) == UserRole.doctor
    assert _denied_reasons(db_session_factory, roles.hr_id) == ["role_assignment_not_allowed"]


def test_hr_staff_cannot_reset_admin_password(db_session_factory, roles: RoleFixture) -> None:
    response = _patch(
        db_session_factory, roles, roles.hr_id, roles.target_admin_id, {"password": "Takeover-Password-1"}
    )

    assert response.status_code == 403
    assert _password_hash(db_session_factory, roles.target_admin_id) == ORIGINAL_HASH
    assert _denied_reasons(db_session_factory, roles.hr_id) == ["privileged_account_protected"]


@pytest.mark.parametrize(
    "payload",
    [{"role": "doctor"}, {"is_active": False}, {"full_name": "Renamed Admin"}],
)
def test_hr_staff_cannot_modify_admin_account(db_session_factory, roles: RoleFixture, payload: dict) -> None:
    response = _patch(db_session_factory, roles, roles.hr_id, roles.target_admin_id, payload)

    assert response.status_code == 403
    assert _membership_role(db_session_factory, roles.target_admin_id, roles.hospital_id) == UserRole.admin


def test_hr_staff_cannot_reset_peer_hr_password(db_session_factory, roles: RoleFixture) -> None:
    response = _patch(db_session_factory, roles, roles.hr_id, roles.peer_hr_id, {"password": "Takeover-Password-1"})

    assert response.status_code == 403
    assert _password_hash(db_session_factory, roles.peer_hr_id) == ORIGINAL_HASH


def test_hr_staff_cannot_reset_password_of_admin_in_another_hospital(db_session_factory, roles: RoleFixture) -> None:
    response = _patch(
        db_session_factory, roles, roles.hr_id, roles.cross_admin_id, {"password": "Takeover-Password-1"}
    )

    assert response.status_code == 403
    assert _password_hash(db_session_factory, roles.cross_admin_id) == ORIGINAL_HASH
    assert _denied_reasons(db_session_factory, roles.hr_id) == ["password_reset_requires_admin"]


def test_hr_staff_cannot_reset_non_privileged_user_password(db_session_factory, roles: RoleFixture) -> None:
    response = _patch(
        db_session_factory,
        roles,
        roles.hr_id,
        roles.doctor_id,
        {"role": "nurse", "password": "Reset-Password-123"},
    )

    assert response.status_code == 403
    assert _password_hash(db_session_factory, roles.doctor_id) == ORIGINAL_HASH
    # The whole update is rejected, not just the password field.
    assert _membership_role(db_session_factory, roles.doctor_id, roles.hospital_id) == UserRole.doctor
    assert _denied_reasons(db_session_factory, roles.hr_id) == ["password_reset_requires_admin"]


def test_hr_staff_can_still_manage_non_privileged_user(db_session_factory, roles: RoleFixture) -> None:
    response = _patch(
        db_session_factory,
        roles,
        roles.hr_id,
        roles.doctor_id,
        {"role": "nurse", "is_active": False},
    )

    assert response.status_code == 200
    assert _membership_role(db_session_factory, roles.doctor_id, roles.hospital_id) == UserRole.nurse
    assert _password_hash(db_session_factory, roles.doctor_id) == ORIGINAL_HASH


def test_admin_can_promote_user_and_reset_admin_password(db_session_factory, roles: RoleFixture) -> None:
    promote = _patch(db_session_factory, roles, roles.admin_id, roles.doctor_id, {"role": "admin"})
    reset = _patch(db_session_factory, roles, roles.admin_id, roles.target_admin_id, {"password": "Reset-Password-123"})

    assert promote.status_code == 200
    assert _membership_role(db_session_factory, roles.doctor_id, roles.hospital_id) == UserRole.admin
    assert reset.status_code == 200
    assert _password_hash(db_session_factory, roles.target_admin_id) != ORIGINAL_HASH


def test_admin_can_reset_non_privileged_user_password(db_session_factory, roles: RoleFixture) -> None:
    response = _patch(db_session_factory, roles, roles.admin_id, roles.doctor_id, {"password": "Reset-Password-123"})

    assert response.status_code == 200
    assert _password_hash(db_session_factory, roles.doctor_id) != ORIGINAL_HASH


def test_admin_cannot_reset_password_of_user_in_hospital_they_do_not_administer(
    db_session_factory, roles: RoleFixture
) -> None:
    # cross_admin is a receptionist here but admin in other_hospital, where roles.admin has no membership.
    response = _patch(
        db_session_factory, roles, roles.admin_id, roles.cross_admin_id, {"password": "Takeover-Password-1"}
    )

    assert response.status_code == 403
    assert _password_hash(db_session_factory, roles.cross_admin_id) == ORIGINAL_HASH
    assert _denied_reasons(db_session_factory, roles.admin_id) == ["password_reset_outside_admin_scope"]


def test_admin_of_every_target_hospital_can_reset_cross_hospital_password(db_session_factory, roles: RoleFixture) -> None:
    with db_session_factory() as session:
        session.add(_membership(roles.admin_id, roles.other_hospital_id, UserRole.admin, is_default=False))
        session.commit()

    response = _patch(
        db_session_factory, roles, roles.admin_id, roles.cross_admin_id, {"password": "Reset-Password-123"}
    )

    assert response.status_code == 200
    assert _password_hash(db_session_factory, roles.cross_admin_id) != ORIGINAL_HASH


def test_inactive_admin_membership_does_not_cover_cross_hospital_reset(db_session_factory, roles: RoleFixture) -> None:
    with db_session_factory() as session:
        membership = _membership(roles.admin_id, roles.other_hospital_id, UserRole.admin, is_default=False)
        membership.is_active = False
        session.add(membership)
        session.commit()

    response = _patch(
        db_session_factory, roles, roles.admin_id, roles.cross_admin_id, {"password": "Takeover-Password-1"}
    )

    assert response.status_code == 403
    assert _password_hash(db_session_factory, roles.cross_admin_id) == ORIGINAL_HASH


# POST /api/v1/staff/accounts


@pytest.mark.parametrize("role", [UserRole.admin, UserRole.hr_staff])
def test_hr_staff_cannot_create_privileged_staff_account(db_session_factory, roles: RoleFixture, role: UserRole) -> None:
    payload = _staff_account_payload(roles, role, f"staff-{role.value}")

    response = _post(db_session_factory, roles, roles.hr_id, "/api/v1/staff/accounts", payload)

    assert response.status_code == 403
    assert not _user_exists(db_session_factory, payload["user"]["email"])
    assert _denied_reasons(db_session_factory, roles.hr_id) == ["role_assignment_not_allowed"]


def test_hr_staff_can_create_clinical_staff_account(db_session_factory, roles: RoleFixture) -> None:
    payload = _staff_account_payload(roles, UserRole.nurse, "staff-nurse")

    response = _post(db_session_factory, roles, roles.hr_id, "/api/v1/staff/accounts", payload)

    assert response.status_code == 201
    assert response.json()["user"]["role"] == "nurse"


def test_admin_can_create_admin_staff_account(db_session_factory, roles: RoleFixture) -> None:
    payload = _staff_account_payload(roles, UserRole.admin, "staff-admin")

    response = _post(db_session_factory, roles, roles.admin_id, "/api/v1/staff/accounts", payload)

    assert response.status_code == 201
    assert response.json()["user"]["role"] == "admin"
