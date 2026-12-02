"""First-admin setup on a fresh install, including one that already has seed users.

Each test gets its own freshly migrated throwaway database, because "fresh
install" cannot be simulated in the shared test database (other tests leave
admins behind). All accounts are fake.
"""

from __future__ import annotations

import os
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from uuid import UUID, uuid4

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select, text
from sqlalchemy.engine import make_url
from sqlalchemy.orm import sessionmaker

import app.db.base  # noqa: F401 - register SQLAlchemy models for DB tests.
from app.core.config import settings
from app.core.security import get_password_hash
from app.db.session import get_db
from app.main import app
from app.models.audit_log import AuditLog
from app.models.enums import UserRole
from app.models.hospital import Hospital, UserHospitalMembership
from app.models.system_setup import SystemSetupState
from app.models.user import User
from app.services.first_admin_setup import EMAIL_TAKEN_DETAIL, SETUP_COMPLETE_DETAIL

BACKEND_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_HOSPITAL_ID = UUID("00000000-0000-0000-0000-000000000001")
SEED_PASSWORD_HASH = get_password_hash("Fake-Seed-Password-1")
BOOTSTRAP_REVISION = "202609250002"


def _test_database_url() -> str:
    database_url = os.getenv("TEST_DATABASE_URL")
    if not database_url:
        pytest.skip("TEST_DATABASE_URL is not configured")
    return database_url


def _upgrade(database_url: str, revision: str = "head") -> None:
    previous = os.environ.get("ALEMBIC_DATABASE_URL")
    os.environ["ALEMBIC_DATABASE_URL"] = database_url
    try:
        command.upgrade(Config(str(BACKEND_ROOT / "alembic.ini")), revision)
    finally:
        if previous is None:
            os.environ.pop("ALEMBIC_DATABASE_URL", None)
        else:
            os.environ["ALEMBIC_DATABASE_URL"] = previous


def _create_database(base_url, name: str, *, template: str | None = None) -> None:
    maintenance = create_engine(base_url.set(database="postgres"), isolation_level="AUTOCOMMIT")
    try:
        with maintenance.connect() as connection:
            suffix = f' TEMPLATE "{template}"' if template else ""
            connection.execute(text(f'CREATE DATABASE "{name}"{suffix}'))
    finally:
        maintenance.dispose()


def _drop_database(base_url, name: str) -> None:
    maintenance = create_engine(base_url.set(database="postgres"), isolation_level="AUTOCOMMIT")
    try:
        with maintenance.connect() as connection:
            connection.execute(text(f'DROP DATABASE IF EXISTS "{name}" WITH (FORCE)'))
    finally:
        maintenance.dispose()


def _throwaway_name() -> str:
    return f"first_admin_{uuid4().hex[:10]}_test"


@pytest.fixture()
def fresh_database_url():
    """An empty, migration-free database next to TEST_DATABASE_URL, dropped afterwards."""
    base_url = make_url(_test_database_url())
    name = _throwaway_name()
    _create_database(base_url, name)
    try:
        yield base_url.set(database=name).render_as_string(hide_password=False)
    finally:
        _drop_database(base_url, name)


@pytest.fixture(scope="module")
def migrated_template():
    """A database migrated to head once per module; tests clone it instead of re-migrating."""
    base_url = make_url(_test_database_url())
    name = _throwaway_name()
    _create_database(base_url, name)
    try:
        url = base_url.set(database=name).render_as_string(hide_password=False)
        _upgrade(url)
        engine = create_engine(url)
        with sessionmaker(bind=engine)() as session:
            if session.get(Hospital, DEFAULT_HOSPITAL_ID) is None:
                session.add(
                    Hospital(
                        id=DEFAULT_HOSPITAL_ID,
                        name="Fake Default Hospital",
                        short_name="FDH",
                        timezone="UTC",
                        country="AZ",
                    )
                )
                session.commit()
        engine.dispose()
        yield base_url, name
    finally:
        _drop_database(base_url, name)


@pytest.fixture()
def fresh_install(migrated_template):
    """A fresh install at head: migrated, default hospital present, no users."""
    base_url, template = migrated_template
    name = _throwaway_name()
    _create_database(base_url, name, template=template)
    engine = create_engine(base_url.set(database=name), pool_pre_ping=True)
    factory = sessionmaker(autocommit=False, autoflush=False, bind=engine)

    def override_db():
        with factory() as session:
            try:
                yield session
                session.commit()
            except Exception:
                session.rollback()
                raise

    app.dependency_overrides[get_db] = override_db
    try:
        yield factory
    finally:
        app.dependency_overrides.clear()
        engine.dispose()
        _drop_database(base_url, name)


def _add_user(factory, email: str, role: UserRole, *, hospital_role: UserRole | None = None) -> UUID:
    user_id = uuid4()
    with factory() as session:
        session.add(
            User(
                id=user_id,
                email=email,
                hashed_password=SEED_PASSWORD_HASH,
                full_name=f"Fake {role.value}",
                role=role,
                is_active=True,
            )
        )
        session.flush()
        session.add(
            UserHospitalMembership(
                user_id=user_id,
                hospital_id=DEFAULT_HOSPITAL_ID,
                role=hospital_role or role,
                is_active=True,
                is_default=True,
            )
        )
        session.commit()
    return user_id


def _seed_staff(factory) -> None:
    # Mirrors what make seed-dev-staff leaves behind: staff users, no admin.
    _add_user(factory, "seed.doctor@example.com", UserRole.doctor)
    _add_user(factory, "seed.hr@example.com", UserRole.hr_staff)
    _add_user(factory, "seed.reception@example.com", UserRole.receptionist)


def _bootstrap(email: str = "first.admin@example.com"):
    return TestClient(app).post(
        "/api/v1/auth/bootstrap-admin",
        json={"email": email, "full_name": "Fake First Admin", "password": "Fake-Admin-Password-1"},
    )


def _setup_row(factory) -> SystemSetupState | None:
    with factory() as session:
        row = session.scalars(select(SystemSetupState)).one_or_none()
        if row is not None:
            session.expunge(row)
        return row


def test_fresh_install_without_users_can_create_the_first_admin(fresh_install) -> None:
    response = _bootstrap()

    assert response.status_code == 201, response.text
    assert response.json()["role"] == "admin"
    assert response.json()["must_change_password"] is False
    row = _setup_row(fresh_install)
    assert row is not None and str(row.first_admin_user_id) == response.json()["id"]
    with fresh_install() as session:
        membership = session.scalar(
            select(UserHospitalMembership).where(UserHospitalMembership.user_id == UUID(response.json()["id"]))
        )
        audit = session.scalar(select(AuditLog).where(AuditLog.action == "bootstrap_admin"))
    assert membership.role == UserRole.admin and membership.hospital_id == DEFAULT_HOSPITAL_ID
    assert audit is not None


def test_fresh_install_with_seed_users_can_create_the_first_admin(fresh_install) -> None:
    _seed_staff(fresh_install)

    response = _bootstrap()

    assert response.status_code == 201, response.text
    assert _setup_row(fresh_install) is not None


def test_setup_cannot_run_twice(fresh_install) -> None:
    assert _bootstrap().status_code == 201

    second = _bootstrap("second.admin@example.com")

    assert second.status_code == 409
    assert second.json()["detail"] == SETUP_COMPLETE_DETAIL
    with fresh_install() as session:
        admins = session.scalars(select(User.email).where(User.role == UserRole.admin)).all()
    assert admins == ["first.admin@example.com"]


def test_setup_stays_closed_after_every_admin_is_removed(fresh_install) -> None:
    admin_id = UUID(_bootstrap().json()["id"])
    with fresh_install() as session:
        session.execute(text("UPDATE user_hospital_memberships SET role = 'doctor' WHERE user_id = :id"), {"id": admin_id})
        session.execute(text("UPDATE users SET role = 'doctor', is_active = false WHERE id = :id"), {"id": admin_id})
        session.commit()

    response = _bootstrap("takeover@example.com")

    assert response.status_code == 409
    with fresh_install() as session:
        assert session.scalar(select(User.id).where(User.email == "takeover@example.com")) is None


@pytest.mark.parametrize(
    ("global_role", "hospital_role"),
    [(UserRole.admin, UserRole.admin), (UserRole.doctor, UserRole.admin), (UserRole.admin, UserRole.doctor)],
)
def test_setup_is_closed_when_any_admin_exists(fresh_install, global_role: UserRole, hospital_role: UserRole) -> None:
    _add_user(fresh_install, "existing.admin@example.com", global_role, hospital_role=hospital_role)

    response = _bootstrap()

    assert response.status_code == 409
    assert _setup_row(fresh_install) is None


def test_setup_does_not_promote_an_existing_seed_account(fresh_install) -> None:
    _seed_staff(fresh_install)

    response = _bootstrap("seed.hr@example.com")

    assert response.status_code == 409
    assert response.json()["detail"] == EMAIL_TAKEN_DETAIL
    with fresh_install() as session:
        seed_hr = session.scalar(select(User).where(User.email == "seed.hr@example.com"))
        assert seed_hr.role == UserRole.hr_staff
        assert seed_hr.hashed_password == SEED_PASSWORD_HASH
    # Setup is still open for a new email.
    assert _setup_row(fresh_install) is None
    assert _bootstrap().status_code == 201


def test_concurrent_setup_requests_create_exactly_one_admin(fresh_install) -> None:
    emails = [f"race.admin.{index}@example.com" for index in range(4)]

    with ThreadPoolExecutor(max_workers=len(emails)) as pool:
        statuses = sorted(response.status_code for response in pool.map(_bootstrap, emails))

    assert statuses == [201, 409, 409, 409]
    with fresh_install() as session:
        assert len(session.scalars(select(User.id).where(User.role == UserRole.admin)).all()) == 1


def test_production_still_requires_the_setup_token(fresh_install, monkeypatch) -> None:
    monkeypatch.setattr(settings, "ENVIRONMENT", "production")
    monkeypatch.setattr(settings, "BOOTSTRAP_ADMIN_SETUP_TOKEN", "fake-setup-token")

    without_token = _bootstrap()
    with_token = TestClient(app).post(
        "/api/v1/auth/bootstrap-admin",
        headers={settings.BOOTSTRAP_ADMIN_SETUP_TOKEN_HEADER: "fake-setup-token"},
        json={"email": "first.admin@example.com", "full_name": "Fake First Admin", "password": "Fake-Admin-Password-1"},
    )

    assert without_token.status_code == 403
    assert with_token.status_code == 201


# Migration backfill: installs that are already past setup must be closed by the upgrade.


def _upgrade_with_existing_data(database_url: str, statements: list[str]) -> SystemSetupState | None:
    _upgrade(database_url, "202609250001")
    engine = create_engine(database_url)
    try:
        with engine.begin() as connection:
            connection.execute(
                text(
                    "INSERT INTO hospitals (id, name, short_name, timezone, country, is_active) "
                    "VALUES (:id, 'Fake Hospital', 'FH', 'UTC', 'AZ', true) ON CONFLICT (id) DO NOTHING"
                ),
                {"id": DEFAULT_HOSPITAL_ID},
            )
            for statement in statements:
                connection.execute(text(statement), {"hospital_id": DEFAULT_HOSPITAL_ID, "user_id": uuid4()})
        _upgrade(database_url, BOOTSTRAP_REVISION)
        with sessionmaker(bind=engine)() as session:
            row = session.scalars(select(SystemSetupState)).one_or_none()
            if row is not None:
                session.expunge(row)
            return row
    finally:
        engine.dispose()


def _insert_user_sql(role: str, membership_role: str | None = None) -> list[str]:
    return [
        "INSERT INTO users (id, email, hashed_password, full_name, role, is_active) "
        f"VALUES (:user_id, 'backfill-{role}@example.com', 'x', 'Fake', '{role}', true)",
        "INSERT INTO user_hospital_memberships (id, user_id, hospital_id, role, is_active, is_default) "
        f"SELECT gen_random_uuid(), id, :hospital_id, '{membership_role or role}', true, true "
        f"FROM users WHERE email = 'backfill-{role}@example.com'",
    ]


def test_upgrade_closes_setup_for_installs_that_already_have_an_admin(fresh_database_url) -> None:
    row = _upgrade_with_existing_data(fresh_database_url, _insert_user_sql("receptionist", "admin"))

    assert row is not None
    assert row.first_admin_user_id is not None


def test_upgrade_closes_setup_when_bootstrap_already_ran(fresh_database_url) -> None:
    row = _upgrade_with_existing_data(
        fresh_database_url,
        [
            "INSERT INTO audit_logs (id, action, entity_type, details) "
            "VALUES (gen_random_uuid(), 'bootstrap_admin', 'user', '{}'::jsonb)"
        ],
    )

    assert row is not None
    assert row.first_admin_user_id is None


def test_upgrade_leaves_setup_open_for_seed_only_installs(fresh_database_url) -> None:
    row = _upgrade_with_existing_data(fresh_database_url, _insert_user_sql("hr_staff") + _insert_user_sql("doctor"))

    assert row is None
