from __future__ import annotations

import os
from contextlib import contextmanager
from datetime import date
from pathlib import Path
from uuid import UUID, uuid4

import pytest
from alembic import command
from alembic.config import Config
from fastapi import HTTPException, status
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session, sessionmaker

import app.db.base  # noqa: F401 - register SQLAlchemy models for DB tests.
import app.services.audit as audit_service
from app.db.session import set_session_tenant
from app.models.audit_log import AuditLog
from app.models.enums import UserRole
from app.models.hospital import Hospital, UserHospitalMembership
from app.models.patient import Patient
from app.models.user import User
from app.services.access_control import deny_access

BACKEND_ROOT = Path(__file__).resolve().parents[2]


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
def durable_audit_session_factory(monkeypatch: pytest.MonkeyPatch, db_engine) -> None:
    test_session_factory = sessionmaker(autocommit=False, autoflush=False, bind=db_engine)

    @contextmanager
    def test_system_session():
        with test_session_factory() as session:
            yield session

    monkeypatch.setattr(audit_service, "system_session", test_system_session)


def _create_actor(engine) -> tuple[UUID, UUID]:
    hospital_id = uuid4()
    user_id = uuid4()
    with Session(engine) as session:
        session.add(
            Hospital(
                id=hospital_id,
                name="Denied Audit Test Hospital",
                short_name=f"DAT-{hospital_id.hex[:8]}",
                timezone="UTC",
                country="US",
            )
        )
        session.add(
            User(
                id=user_id,
                email=f"denied-audit-{user_id.hex}@example.com",
                hashed_password="hashed",
                full_name="Denied Audit User",
                role=UserRole.doctor,
                is_active=True,
            )
        )
        session.add(
            UserHospitalMembership(
                user_id=user_id,
                hospital_id=hospital_id,
                role=UserRole.doctor,
                is_active=True,
                is_default=True,
            )
        )
        session.commit()
    return hospital_id, user_id


def _latest_denied_audit(session: Session, user_id: UUID) -> AuditLog | None:
    return session.scalar(
        select(AuditLog)
        .where(AuditLog.actor_id == user_id, AuditLog.action == "access_denied")
        .order_by(AuditLog.created_at.desc())
        .limit(1)
    )


def test_deny_access_persists_access_denied_audit_despite_raising_403(
    db_engine,
    durable_audit_session_factory,
) -> None:
    hospital_id, user_id = _create_actor(db_engine)
    reason = f"unit_denied_{uuid4().hex}"

    with Session(db_engine, autoflush=False) as request_db:
        set_session_tenant(request_db, hospital_id)
        current_user = request_db.get(User, user_id)

        with pytest.raises(HTTPException) as exc_info:
            deny_access(
                request_db,
                current_user,
                None,
                reason=reason,
                entity_type="patient",
                entity_id=uuid4(),
                details={"permission": "patients.view"},
            )

        assert exc_info.value.status_code == status.HTTP_403_FORBIDDEN
        request_db.rollback()

    with Session(db_engine) as session:
        audit = _latest_denied_audit(session, user_id)

    assert audit is not None
    assert audit.hospital_id == hospital_id
    assert audit.details == {"reason": reason, "permission": "patients.view"}


def test_denied_access_auditing_does_not_commit_unrelated_request_changes(
    db_engine,
    durable_audit_session_factory,
) -> None:
    hospital_id, user_id = _create_actor(db_engine)
    patient_id = uuid4()
    reason = f"unit_denied_pending_{uuid4().hex}"

    with Session(db_engine, autoflush=False) as request_db:
        set_session_tenant(request_db, hospital_id)
        current_user = request_db.get(User, user_id)
        request_db.add(
            Patient(
                id=patient_id,
                hospital_id=hospital_id,
                medical_record_number=f"DENY-{patient_id.hex[:12]}",
                first_name="Pending",
                last_name="Rollback",
                date_of_birth=date(1980, 1, 1),
                status="active",
                is_deleted=False,
            )
        )

        with pytest.raises(HTTPException):
            deny_access(
                request_db,
                current_user,
                None,
                reason=reason,
                entity_type="patient",
                entity_id=patient_id,
            )
        request_db.rollback()

    with Session(db_engine) as session:
        audit = _latest_denied_audit(session, user_id)
        patient = session.get(Patient, patient_id)

    assert audit is not None
    assert audit.details == {"reason": reason}
    assert patient is None
