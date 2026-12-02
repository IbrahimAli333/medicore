from __future__ import annotations

import os
from collections.abc import Iterator
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session

import app.db.base  # noqa: F401 - register SQLAlchemy models for DB tests.
from app.api.v1.endpoints.me import list_my_hospitals
from app.db.session import tenant_context
from app.models.user import User
from app.scripts.seed_staff import DEFAULT_HOSPITAL_ID
from app.scripts.seed_synthetic_pilot import seed_synthetic_pilot_in_session

BACKEND_ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture
def seeded_db() -> Iterator[Session]:
    database_url = os.getenv("TEST_DATABASE_URL")
    if not database_url:
        pytest.skip("TEST_DATABASE_URL is not configured")
    os.environ["ALEMBIC_DATABASE_URL"] = database_url
    command.upgrade(Config(str(BACKEND_ROOT / "alembic.ini")), "head")
    engine = create_engine(database_url, pool_pre_ping=True)
    connection = engine.connect()
    transaction = connection.begin()
    db = Session(bind=connection, autoflush=False)
    try:
        with tenant_context(db, DEFAULT_HOSPITAL_ID):
            seed_synthetic_pilot_in_session(db)
            yield db
    finally:
        db.close()
        if transaction.is_active:
            transaction.rollback()
        connection.close()
        engine.dispose()


def test_me_hospitals_loads_staff_profile_module_assignments(seeded_db: Session) -> None:
    # The web app calls this right after sign-in; staff with a profile must get 200, not a tenant-scope 403.
    receptionist = seeded_db.scalar(select(User).where(User.email == "sofia.martinez@medicore.dev"))
    assert receptionist is not None

    hospitals = list_my_hospitals(db=seeded_db, current_user=receptionist)

    assert [hospital.id for hospital in hospitals] == [DEFAULT_HOSPITAL_ID]
    assert hospitals[0].staff_care_setting is not None
    assert hospitals[0].assigned_modules, "seeded receptionist should have module assignments"
