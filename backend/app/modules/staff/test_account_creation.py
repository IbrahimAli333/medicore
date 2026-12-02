from __future__ import annotations

import os
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace
from uuid import uuid4

import pytest
from alembic import command
from alembic.config import Config
from fastapi import HTTPException
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session

import app.db.base  # noqa: F401 - register SQLAlchemy relationships for isolated test runs.
from app.db.session import set_session_membership_context, set_session_tenant
from app.models.enums import UserRole
from app.models.hospital import Hospital, UserHospitalMembership
from app.models.user import User
from app.modules.staff.models import StaffProfile
from app.modules.staff import service as staff_service_module
from app.modules.staff.schemas import StaffAccountCreate, StaffAccountProfileCreate, StaffProfileRead, StaffStatus
from app.modules.staff.service import StaffService
from app.schemas.user import UserCreate

BACKEND_ROOT = Path(__file__).resolve().parents[3]


class FakeDb:
    def __init__(self) -> None:
        self.added: list[object] = []
        self.commits = 0
        self.rollbacks = 0
        self.flushes = 0

    def add(self, obj: object) -> None:
        self.added.append(obj)

    def flush(self) -> None:
        self.flushes += 1

    def commit(self) -> None:
        self.commits += 1

    def rollback(self) -> None:
        self.rollbacks += 1

    def refresh(self, _obj: object) -> None:
        pass


def _hospital() -> Hospital:
    now = datetime.now(timezone.utc)
    return Hospital(
        id=uuid4(),
        name="Staff Hospital",
        short_name="Staff",
        timezone="UTC",
        country="US",
        is_active=True,
        created_at=now,
        updated_at=now,
    )


def _test_database_url() -> str:
    database_url = os.getenv("TEST_DATABASE_URL")
    if not database_url:
        pytest.skip("TEST_DATABASE_URL is not configured")
    return database_url


def _upgrade_test_database(database_url: str) -> None:
    config = Config(str(BACKEND_ROOT / "alembic.ini"))
    os.environ["ALEMBIC_DATABASE_URL"] = database_url
    command.upgrade(config, "head")


def _payload(
    *,
    department_id=None,
    employee_id: str = "EMP-1",
    email: str | None = None,
    is_active: bool = True,
) -> StaffAccountCreate:
    return StaffAccountCreate(
        user=UserCreate(
            email=email or f"staff-{uuid4()}@example.com",
            full_name="Staff User",
            password="Password123!",
            role=UserRole.doctor,
            is_active=is_active,
        ),
        profile=StaffAccountProfileCreate(
            employee_id=employee_id,
            department_id=department_id,
            status=StaffStatus.active,
        ),
    )


def test_create_staff_account_rolls_back_on_duplicate_employee_id(monkeypatch: pytest.MonkeyPatch) -> None:
    db = FakeDb()
    service = StaffService(db)
    service.repository = SimpleNamespace(get_by_employee_id=lambda _employee_id: object())
    monkeypatch.setattr(staff_service_module, "get_user_by_email", lambda _db, _email: None)

    with pytest.raises(HTTPException) as exc:
        service.create_staff_account(_payload(), hospital=_hospital(), actor_id=uuid4(), request=None)

    assert exc.value.status_code == 409
    assert db.added == []
    assert db.commits == 0
    assert db.rollbacks == 1


def test_create_staff_account_persists_tenant_user_membership_and_profile() -> None:
    database_url = _test_database_url()
    _upgrade_test_database(database_url)

    engine = create_engine(database_url, pool_pre_ping=True)
    hospital_id = uuid4()
    actor_id = uuid4()
    staff_email = f"staff-success-{uuid4()}@example.com"
    employee_id = f"EMP-{uuid4()}"
    try:
        with Session(engine) as session:
            hospital = Hospital(
                id=hospital_id,
                name=f"Staff Account Hospital {hospital_id}",
                short_name="Staff",
                timezone="UTC",
                country="US",
                is_active=True,
            )
            actor = User(
                id=actor_id,
                email=f"staff-actor-{actor_id}@example.com",
                hashed_password="hashed",
                full_name="Staff Actor",
                role=UserRole.admin,
                is_active=True,
            )
            session.add_all([hospital, actor])
            session.commit()

            set_session_tenant(session, hospital_id)
            set_session_membership_context(session, role=UserRole.admin, is_active=True)

            staff = StaffService(session).create_staff_account(
                _payload(email=staff_email, employee_id=employee_id, is_active=False),
                hospital=hospital,
                actor_id=actor_id,
                request=None,
            )

            response_model = StaffProfileRead.model_validate(staff)
            assert response_model.employee_id == employee_id
            assert response_model.user.email == staff_email
            assert response_model.user.is_active is False
            assert staff.hospital_id == hospital_id
            session.commit()

        with Session(engine) as verify_session:
            user = verify_session.scalar(select(User).where(User.email == staff_email))
            assert user is not None
            assert user.is_active is False

            membership = verify_session.scalar(
                select(UserHospitalMembership).where(
                    UserHospitalMembership.user_id == user.id,
                    UserHospitalMembership.hospital_id == hospital_id,
                )
            )
            assert membership is not None
            assert membership.role == UserRole.doctor
            assert membership.is_active is False
            assert membership.is_default is True

            persisted_staff = verify_session.scalar(
                select(StaffProfile).where(
                    StaffProfile.hospital_id == hospital_id,
                    StaffProfile.employee_id == employee_id,
                )
            )
            assert persisted_staff is not None
            assert persisted_staff.user_id == user.id
            assert persisted_staff.created_by_id == actor_id
    finally:
        engine.dispose()


def test_create_staff_account_rolls_back_on_invalid_department(monkeypatch: pytest.MonkeyPatch) -> None:
    class MissingDepartmentRepository:
        def __init__(self, _db) -> None:
            pass

        def get(self, _department_id):
            return None

    db = FakeDb()
    service = StaffService(db)
    service.repository = SimpleNamespace(get_by_employee_id=lambda _employee_id: None)
    monkeypatch.setattr(staff_service_module, "get_user_by_email", lambda _db, _email: None)
    monkeypatch.setattr(staff_service_module, "DepartmentRepository", MissingDepartmentRepository)

    with pytest.raises(HTTPException) as exc:
        service.create_staff_account(
            _payload(department_id=uuid4()),
            hospital=_hospital(),
            actor_id=uuid4(),
            request=None,
        )

    assert exc.value.status_code == 404
    assert db.added == []
    assert db.commits == 0
    assert db.rollbacks == 1
