from __future__ import annotations

import os
from collections.abc import Iterator
from decimal import Decimal
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from fastapi import HTTPException
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session

import app.db.base  # noqa: F401 - register SQLAlchemy models for DB tests.
from app.db.session import tenant_context
from app.models.user import User
from app.modules.billing.models import BillingInvoice
from app.modules.billing.schemas import BillingPaymentCreate, PaymentMethod
from app.modules.billing.service import BillingService
from app.scripts.seed_staff import DEFAULT_HOSPITAL_ID
from app.scripts.seed_synthetic_pilot import seed_synthetic_pilot_in_session, synthetic_request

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


def _open_invoice(db: Session) -> BillingInvoice:
    invoice = db.scalar(
        select(BillingInvoice)
        .where(BillingInvoice.status.in_(("issued", "partially_paid")), BillingInvoice.balance_amount > 0)
        .order_by(BillingInvoice.invoice_number)
        .limit(1)
    )
    assert invoice is not None, "synthetic seed should leave an invoice with an open balance"
    return invoice


def _actor(db: Session) -> User:
    actor = db.scalar(select(User).where(User.email == "amara.johnson@medicore.dev"))
    assert actor is not None
    return actor


def _pay(db: Session, invoice_id, amount: Decimal, method: PaymentMethod = PaymentMethod.cash) -> BillingInvoice:
    return BillingService(db).record_payment(
        invoice_id,
        BillingPaymentCreate(amount=amount, payment_method=method),
        _actor(db).id,
        synthetic_request(),
    )


def test_payment_above_outstanding_balance_is_rejected(seeded_db: Session) -> None:
    invoice = _open_invoice(seeded_db)
    balance = invoice.balance_amount
    payments_before = len(invoice.payments)

    with pytest.raises(HTTPException) as exc_info:
        _pay(seeded_db, invoice.id, balance + Decimal("0.01"))

    assert exc_info.value.status_code == 422
    assert exc_info.value.detail == "Payment exceeds the outstanding balance"
    seeded_db.refresh(invoice)
    assert invoice.balance_amount == balance
    assert len(invoice.payments) == payments_before


def test_split_payments_settle_invoice_then_further_payment_is_rejected(seeded_db: Session) -> None:
    invoice = _open_invoice(seeded_db)
    balance = invoice.balance_amount
    first = (balance / 2).quantize(Decimal("0.01"))

    after_first = _pay(seeded_db, invoice.id, first)
    assert after_first.status == "partially_paid"
    assert after_first.balance_amount == balance - first

    settled = _pay(seeded_db, invoice.id, balance - first, PaymentMethod.card)
    assert settled.status == "paid"
    assert settled.balance_amount == Decimal("0.00")

    with pytest.raises(HTTPException) as exc_info:
        _pay(seeded_db, invoice.id, Decimal("0.01"))
    assert exc_info.value.status_code == 422


def _insured_invoice(db: Session) -> BillingInvoice:
    invoice = db.scalar(
        select(BillingInvoice)
        .where(
            BillingInvoice.status.in_(("issued", "partially_paid")),
            BillingInvoice.insurance_responsibility_amount > 0,
            BillingInvoice.balance_amount > 0,
        )
        .order_by(BillingInvoice.invoice_number)
        .limit(1)
    )
    assert invoice is not None, "synthetic seed should leave an insured invoice with an open patient balance"
    assert not any(p.payment_method == "insurance_remittance" for p in invoice.payments)
    return invoice


def test_insurer_remittance_settles_insurance_share_not_patient_balance(seeded_db: Session) -> None:
    invoice = _insured_invoice(seeded_db)
    patient_balance = invoice.balance_amount
    insurance_share = invoice.insurance_responsibility_amount
    paid_before = invoice.paid_amount

    after = _pay(seeded_db, invoice.id, insurance_share, PaymentMethod.insurance_remittance)

    assert after.balance_amount == patient_balance
    assert after.paid_amount == paid_before + insurance_share
    assert after.status == "partially_paid"


def test_remittance_above_insurance_share_is_rejected(seeded_db: Session) -> None:
    invoice = _insured_invoice(seeded_db)

    with pytest.raises(HTTPException) as exc_info:
        _pay(seeded_db, invoice.id, invoice.insurance_responsibility_amount + Decimal("0.01"), PaymentMethod.insurance_remittance)

    assert exc_info.value.status_code == 422
    assert exc_info.value.detail == "Remittance exceeds the outstanding insurance share"
