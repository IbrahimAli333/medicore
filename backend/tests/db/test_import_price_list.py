from __future__ import annotations

import os
from collections.abc import Iterator
from datetime import date, datetime, time, timezone
from decimal import Decimal
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session

import app.db.base  # noqa: F401 - register SQLAlchemy models for DB tests.
from app.db.session import tenant_context
from app.models.user import User
from app.modules.billing.models import ServiceCatalogItem, TariffPlan
from app.scripts.import_price_list import _current_rate, import_price_list_in_session, read_rows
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
    db = Session(bind=connection, autoflush=False, join_transaction_mode="create_savepoint")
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


def _csv(tmp_path: Path, body: str) -> Path:
    path = tmp_path / "prices.csv"
    path.write_text("code,name,revenue_category,unit_price\n" + body, encoding="utf-8")
    return path


def _finance(db: Session) -> User:
    actor = db.scalar(select(User).where(User.email == "daniel.brooks@medicore.dev"))
    assert actor is not None
    return actor


def _import(db: Session, rows, effective_from: date):
    return import_price_list_in_session(
        db,
        rows,
        actor=_finance(db),
        plan_code="TEST-STANDARD",
        plan_name="Test standard price list",
        currency="AZN",
        effective_from=effective_from,
    )


def test_import_creates_services_and_is_idempotent(seeded_db: Session, tmp_path: Path) -> None:
    rows, errors = read_rows(_csv(tmp_path, "TST-CONS,Həkim konsultasiyası,consultation,40.00\nTST-ECG,EKQ,diagnostics,\"25,50\"\n"))
    assert errors == []

    first = _import(seeded_db, rows, date(2026, 10, 1))
    assert (first.items_created, first.rates_published, first.errors) == (2, 2, [])
    plan = seeded_db.scalar(select(TariffPlan).where(TariffPlan.code == "TEST-STANDARD"))
    assert plan is not None and plan.state == "active"

    again = _import(seeded_db, rows, date(2026, 10, 1))
    assert (again.items_created, again.rates_published, again.rates_repriced, again.unchanged) == (0, 0, 0, 2)


def test_new_price_supersedes_old_one_from_its_effective_date(seeded_db: Session, tmp_path: Path) -> None:
    rows, _ = read_rows(_csv(tmp_path, "TST-CONS,Həkim konsultasiyası,consultation,40.00\n"))
    _import(seeded_db, rows, date(2026, 10, 1))
    repriced_rows, _ = read_rows(_csv(tmp_path, "TST-CONS,Həkim konsultasiyası,consultation,45.00\n"))

    summary = _import(seeded_db, repriced_rows, date(2026, 11, 1))

    assert (summary.rates_repriced, summary.errors) == (1, [])
    plan = seeded_db.scalar(select(TariffPlan).where(TariffPlan.code == "TEST-STANDARD"))
    item = seeded_db.scalar(select(ServiceCatalogItem).where(ServiceCatalogItem.code == "TST-CONS"))
    october = datetime.combine(date(2026, 10, 15), time.min, tzinfo=timezone.utc)
    november = datetime.combine(date(2026, 11, 15), time.min, tzinfo=timezone.utc)
    assert _current_rate(seeded_db, plan.id, item.id, october).unit_price == Decimal("40.00")
    assert _current_rate(seeded_db, plan.id, item.id, november).unit_price == Decimal("45.00")


def test_bad_rows_are_reported_with_line_numbers(tmp_path: Path) -> None:
    rows, errors = read_rows(
        _csv(tmp_path, "A,Ok,consultation,10\nB,,consultation,abc\nA,Dup,consultation,5\nC,Neg,lab,-1\n")
    )

    assert [row.code for row in rows] == ["A"]
    assert errors == [
        "line 3: name is empty; unit_price 'abc' is not a number",
        "line 4: code 'A' repeats line 2",
        "line 5: unit_price must be positive with at most 2 decimals",
    ]
