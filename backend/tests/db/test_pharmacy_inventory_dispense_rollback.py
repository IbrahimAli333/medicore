from __future__ import annotations

import os
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from pathlib import Path
from uuid import UUID, uuid4

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, delete, func, select
from sqlalchemy.orm import Session

import app.db.base  # noqa: F401 - register SQLAlchemy models for DB tests.
from app.db.session import execute_tenant_bulk_dml, set_session_tenant
from app.models.audit_log import AuditLog
from app.models.enums import CareSetting, UserRole
from app.models.hospital import Hospital, UserHospitalMembership
from app.models.patient import Patient
from app.models.user import User
from app.modules.inventory.models import (
    InventoryAuditEvent,
    InventoryItem,
    InventoryStockLocation,
    InventoryStockLot,
    InventoryStockMovement,
)
from app.modules.pharmacy.models import MedicationCatalog, MedicationDispense, MedicationOrder, PharmacyAuditEvent
from app.modules.pharmacy.repository import PharmacyRepository
from app.modules.pharmacy.schemas import PharmacyDispenseCreate
from app.modules.pharmacy.service import PharmacyService

BACKEND_ROOT = Path(__file__).resolve().parents[2]


class PharmacyAuditFailure(RuntimeError):
    pass


@dataclass(frozen=True)
class DispenseFixture:
    hospital_id: UUID
    user_id: UUID
    patient_id: UUID
    medication_id: UUID
    order_id: UUID
    location_id: UUID
    lot_id: UUID
    item_id: UUID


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


def _create_dispense_fixture(engine) -> DispenseFixture:
    suffix = uuid4().hex
    hospital_id = uuid4()
    user_id = uuid4()
    patient_id = uuid4()
    medication_id = uuid4()
    item_id = uuid4()
    location_id = uuid4()
    lot_id = uuid4()
    order_id = uuid4()

    with Session(engine, autoflush=False) as session:
        set_session_tenant(session, hospital_id)
        session.add_all(
            [
                Hospital(
                    id=hospital_id,
                    name=f"Dispense Rollback Hospital {suffix[:8]}",
                    short_name=f"DRH-{suffix[:8]}",
                    timezone="UTC",
                    country="US",
                    is_active=True,
                ),
                User(
                    id=user_id,
                    email=f"dispense-rollback-{suffix}@example.com",
                    hashed_password="hashed",
                    full_name="Dispense Rollback Pharmacist",
                    role=UserRole.pharmacist,
                    is_active=True,
                ),
                UserHospitalMembership(
                    user_id=user_id,
                    hospital_id=hospital_id,
                    role=UserRole.pharmacist,
                    is_active=True,
                    is_default=True,
                ),
                Patient(
                    id=patient_id,
                    hospital_id=hospital_id,
                    medical_record_number=f"RXRB-{suffix[:12]}",
                    first_name="Dispense",
                    last_name="Rollback",
                    date_of_birth=date(1980, 1, 1),
                    status="active",
                    is_deleted=False,
                ),
                MedicationCatalog(
                    id=medication_id,
                    code=f"RXRB-{suffix[:12]}",
                    name="Rollback Test Medication",
                    generic_name="rollbackium",
                    form="tablet",
                    strength="1 mg",
                    route="oral",
                    is_active=True,
                    created_by_id=user_id,
                    updated_by_id=user_id,
                ),
                InventoryItem(
                    id=item_id,
                    item_code=f"INV-RXRB-{suffix[:10]}",
                    name="Rollback Test Medication Stock",
                    item_type="medication",
                    medication_id=medication_id,
                    track_lot=True,
                    track_expiration=True,
                    reusable=False,
                    chargeable=False,
                    low_stock_threshold=Decimal("0.00"),
                    reorder_quantity=Decimal("0.00"),
                    standard_unit_cost=Decimal("2.50"),
                    is_active=True,
                    created_by_id=user_id,
                    updated_by_id=user_id,
                ),
                InventoryStockLocation(
                    id=location_id,
                    name="Rollback Test Pharmacy",
                    code=f"RXRB-LOC-{suffix[:8]}",
                    care_setting=CareSetting.pharmacy.value,
                    location_type="pharmacy",
                    is_active=True,
                    created_by_id=user_id,
                    updated_by_id=user_id,
                ),
                InventoryStockLot(
                    id=lot_id,
                    item_id=item_id,
                    location_id=location_id,
                    care_setting=CareSetting.pharmacy.value,
                    lot_number=f"RXRB-LOT-{suffix[:8]}",
                    received_date=date.today(),
                    quantity_on_hand=Decimal("10.00"),
                    quantity_reserved=Decimal("0.00"),
                    unit_cost=Decimal("2.50"),
                    status="available",
                    created_by_id=user_id,
                    updated_by_id=user_id,
                ),
                MedicationOrder(
                    id=order_id,
                    order_number=f"RXRB-ORD-{suffix[:10]}",
                    patient_id=patient_id,
                    prescribing_provider_id=user_id,
                    medication_id=medication_id,
                    medication_code=f"RXRB-{suffix[:12]}",
                    medication_name="Rollback Test Medication",
                    generic_name="rollbackium",
                    status="verified",
                    priority="routine",
                    dose="2",
                    dose_unit="tablet",
                    route="oral",
                    frequency="once",
                    quantity="2",
                    days_supply=1,
                    verified_by_id=user_id,
                    created_by_id=user_id,
                    updated_by_id=user_id,
                ),
            ]
        )
        session.commit()

    return DispenseFixture(
        hospital_id=hospital_id,
        user_id=user_id,
        patient_id=patient_id,
        medication_id=medication_id,
        order_id=order_id,
        location_id=location_id,
        lot_id=lot_id,
        item_id=item_id,
    )


def _count(session: Session, statement) -> int:
    return int(session.scalar(statement) or 0)


def _delete_dispense_fixture(engine, fixture: DispenseFixture) -> None:
    with Session(engine, autoflush=False) as session:
        set_session_tenant(session, fixture.hospital_id)
        execute_tenant_bulk_dml(
            session,
            delete(AuditLog).where(
                AuditLog.action.in_(("pharmacy_stock_decrement", "dispense_medication_order")),
                AuditLog.actor_id == fixture.user_id,
            )
        )
        execute_tenant_bulk_dml(
            session,
            delete(PharmacyAuditEvent).where(PharmacyAuditEvent.order_id == fixture.order_id),
        )
        execute_tenant_bulk_dml(
            session,
            delete(MedicationDispense).where(MedicationDispense.order_id == fixture.order_id),
        )
        execute_tenant_bulk_dml(
            session,
            delete(InventoryAuditEvent).where(
                InventoryAuditEvent.item_id == fixture.item_id,
                InventoryAuditEvent.action == "pharmacy_stock_decrement",
            )
        )
        execute_tenant_bulk_dml(
            session,
            delete(InventoryStockMovement).where(
                InventoryStockMovement.item_id == fixture.item_id,
                InventoryStockMovement.reference_type == "pharmacy_order",
                InventoryStockMovement.reference_id == str(fixture.order_id),
            )
        )
        execute_tenant_bulk_dml(session, delete(MedicationOrder).where(MedicationOrder.id == fixture.order_id))
        execute_tenant_bulk_dml(session, delete(InventoryStockLot).where(InventoryStockLot.id == fixture.lot_id))
        execute_tenant_bulk_dml(session, delete(InventoryItem).where(InventoryItem.id == fixture.item_id))
        execute_tenant_bulk_dml(
            session,
            delete(InventoryStockLocation).where(InventoryStockLocation.id == fixture.location_id),
        )
        execute_tenant_bulk_dml(
            session,
            delete(MedicationCatalog).where(MedicationCatalog.id == fixture.medication_id),
        )
        execute_tenant_bulk_dml(session, delete(Patient).where(Patient.id == fixture.patient_id))
        execute_tenant_bulk_dml(
            session,
            delete(UserHospitalMembership).where(
                UserHospitalMembership.user_id == fixture.user_id,
                UserHospitalMembership.hospital_id == fixture.hospital_id,
            )
        )
        session.execute(delete(User).where(User.id == fixture.user_id))
        session.execute(delete(Hospital).where(Hospital.id == fixture.hospital_id))
        session.commit()


def test_dispense_rolls_back_inventory_and_audit_rows_when_pharmacy_audit_fails(
    monkeypatch: pytest.MonkeyPatch,
    db_engine,
) -> None:
    fixture = _create_dispense_fixture(db_engine)
    try:
        def fail_pharmacy_audit(*_args, **_kwargs):
            raise PharmacyAuditFailure("forced pharmacy audit failure")

        monkeypatch.setattr(PharmacyRepository, "add_audit_event", fail_pharmacy_audit)

        with Session(db_engine, autoflush=False) as request_db:
            set_session_tenant(request_db, fixture.hospital_id)

            with pytest.raises(PharmacyAuditFailure):
                PharmacyService(request_db).dispense_order(
                    fixture.order_id,
                    PharmacyDispenseCreate(
                        quantity_dispensed="2",
                        days_supply=1,
                        lot_number="SERVICE-LOT",
                        notes="force rollback after inventory movement",
                    ),
                    fixture.user_id,
                    None,
                )
            request_db.rollback()

        with Session(db_engine, autoflush=False) as session:
            set_session_tenant(session, fixture.hospital_id)

            lot = session.get(InventoryStockLot, fixture.lot_id)
            order = session.get(MedicationOrder, fixture.order_id)

            movement_count = _count(
                session,
                select(func.count(InventoryStockMovement.id)).where(
                    InventoryStockMovement.item_id == fixture.item_id,
                    InventoryStockMovement.reference_type == "pharmacy_order",
                    InventoryStockMovement.reference_id == str(fixture.order_id),
                ),
            )
            dispense_count = _count(
                session,
                select(func.count(MedicationDispense.id)).where(MedicationDispense.order_id == fixture.order_id),
            )
            inventory_audit_count = _count(
                session,
                select(func.count(InventoryAuditEvent.id)).where(
                    InventoryAuditEvent.item_id == fixture.item_id,
                    InventoryAuditEvent.action == "pharmacy_stock_decrement",
                ),
            )
            pharmacy_audit_count = _count(
                session,
                select(func.count(PharmacyAuditEvent.id)).where(PharmacyAuditEvent.order_id == fixture.order_id),
            )
            audit_log_count = _count(
                session,
                select(func.count(AuditLog.id)).where(
                    AuditLog.action.in_(("pharmacy_stock_decrement", "dispense_medication_order")),
                    AuditLog.actor_id == fixture.user_id,
                ),
            )

        assert lot is not None
        assert lot.quantity_on_hand == Decimal("10.00")
        assert lot.status == "available"

        assert order is not None
        assert order.status == "verified"
        assert order.dispensed_at is None
        assert order.dispensed_by_id is None

        assert movement_count == 0
        assert dispense_count == 0
        assert inventory_audit_count == 0
        assert pharmacy_audit_count == 0
        assert audit_log_count == 0
    finally:
        _delete_dispense_fixture(db_engine, fixture)
