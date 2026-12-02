from __future__ import annotations

import os
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import Session

import app.db.base  # noqa: F401 - register SQLAlchemy models for DB tests.
from app.modules.billing import service as billing_service
from app.db.session import tenant_context
from app.models.audit_log import AuditLog
from app.models.patient import Patient
from app.modules.appointments.models import Appointment
from app.modules.billing.models import (
    BillingInvoice,
    BillingLineItem,
    BillingPayment,
    ServiceCatalogItem,
    TariffPlan,
    TariffRate,
)
from app.modules.insurance.models import InsuranceAuthorization, InsuranceClaim, PatientInsurancePolicy
from app.modules.emergency.service import EmergencyService
from app.modules.visits.models import Visit
from app.scripts.seed_staff import DEFAULT_HOSPITAL_ID
from app.scripts.seed_synthetic_pilot import (
    APPOINTMENT_COUNT,
    CLAIM_COUNT,
    INVOICE_COUNT,
    PATIENT_COUNT,
    POLICY_COUNT,
    SYNTHETIC_MARKER,
    VISIT_COUNT,
    refresh_synthetic_pilot_waits_in_session,
    seed_synthetic_pilot_in_session,
)

BACKEND_ROOT = Path(__file__).resolve().parents[2]


class FixedPilotDate(date):
    @classmethod
    def today(cls) -> date:
        return date(2026, 8, 11)


def _test_database_url() -> str:
    database_url = os.getenv("TEST_DATABASE_URL")
    if not database_url:
        pytest.skip("TEST_DATABASE_URL is not configured")
    return database_url


def test_synthetic_pilot_seed_is_idempotent_connected_and_encrypted(monkeypatch: pytest.MonkeyPatch) -> None:
    # Invoice issuance must use the same clock as this fixed-date seed fixture.
    monkeypatch.setattr(billing_service, "date", FixedPilotDate)
    database_url = _test_database_url()
    os.environ["ALEMBIC_DATABASE_URL"] = database_url
    command.upgrade(Config(str(BACKEND_ROOT / "alembic.ini")), "head")
    engine = create_engine(database_url, pool_pre_ping=True)
    connection = engine.connect()
    transaction = connection.begin()
    db = Session(bind=connection, autoflush=False)

    try:
        with tenant_context(db, DEFAULT_HOSPITAL_ID):
            fixed_today = FixedPilotDate.today()
            fixed_now = datetime(2026, 8, 11, 10, 0, tzinfo=timezone.utc)
            first = seed_synthetic_pilot_in_session(db, today=fixed_today, now=fixed_now)
            active_triage = db.scalar(select(Visit).where(Visit.notes == f"{SYNTHETIC_MARKER}; generated visit 5."))
            active_check_in = db.scalar(select(Visit).where(Visit.notes == f"{SYNTHETIC_MARKER}; generated visit 6."))
            terminal_visit = db.scalar(select(Visit).where(Visit.notes == f"{SYNTHETIC_MARKER}; generated visit 1."))
            assert active_triage is not None
            assert active_check_in is not None
            assert terminal_visit is not None
            terminal_timestamps = (
                terminal_visit.admitted_at,
                terminal_visit.triaged_at,
                terminal_visit.seen_at,
                terminal_visit.discharged_at,
            )
            active_triage_timestamps = (active_triage.admitted_at, active_triage.triaged_at)
            active_check_in_timestamps = (active_check_in.admitted_at, active_check_in.triaged_at)

            unrelated_visit = Visit(
                patient_id=active_triage.patient_id,
                attending_doctor_id=active_triage.attending_doctor_id,
                assigned_nurse_id=active_triage.assigned_nurse_id,
                department_id=active_triage.department_id,
                care_setting=active_triage.care_setting,
                visit_type=active_triage.visit_type,
                service_type=active_triage.service_type,
                reason_for_visit="Unrelated local test visit",
                status="checked_in",
                admitted_at=fixed_now - timedelta(days=2),
                notes="not synthetic pilot owned",
            )
            db.add(unrelated_visit)
            db.flush()
            unrelated_admitted_at = unrelated_visit.admitted_at

            audit_count = db.scalar(
                select(func.count(AuditLog.id)).where(AuditLog.details["source"].astext == SYNTHETIC_MARKER)
            )
            rerun_now = fixed_now + timedelta(hours=2)
            second = seed_synthetic_pilot_in_session(db, today=fixed_today, now=rerun_now)

            assert first == second
            assert first.patients == PATIENT_COUNT
            assert first.appointments == APPOINTMENT_COUNT
            assert first.visits == VISIT_COUNT
            assert first.policies == POLICY_COUNT
            assert first.claims == CLAIM_COUNT
            assert first.invoices == INVOICE_COUNT
            assert db.scalar(select(func.count(Patient.id)).where(Patient.notes.contains(SYNTHETIC_MARKER))) == PATIENT_COUNT
            assert db.scalar(select(func.count(Appointment.id)).where(Appointment.notes.contains(SYNTHETIC_MARKER))) == APPOINTMENT_COUNT
            assert db.scalar(select(func.count(Visit.id)).where(Visit.notes.contains(SYNTHETIC_MARKER))) == VISIT_COUNT
            assert db.scalar(select(func.count(BillingInvoice.id)).where(BillingInvoice.notes.contains(SYNTHETIC_MARKER))) == INVOICE_COUNT
            assert db.scalar(select(func.count(BillingPayment.id)).where(BillingPayment.payment_reference.like("SYN-PAY-%"))) == 4
            assert db.scalar(select(func.count(ServiceCatalogItem.id)).where(ServiceCatalogItem.code.like("SYN-SVC-%"))) == INVOICE_COUNT
            assert db.scalar(select(func.count(TariffPlan.id)).where(TariffPlan.code == "SYN-PILOT-AZN")) == 1
            assert db.scalar(select(func.count(TariffRate.id)).where(TariffRate.state == "published")) >= INVOICE_COUNT
            assert db.scalar(
                select(func.count(BillingLineItem.id)).where(
                    BillingLineItem.service_catalog_item_id.is_not(None),
                    BillingLineItem.tariff_plan_id.is_not(None),
                    BillingLineItem.tariff_rate_id.is_not(None),
                    BillingLineItem.catalog_code_snapshot.is_not(None),
                    BillingLineItem.tariff_code_snapshot.is_not(None),
                    BillingLineItem.unit_price == Decimal("120.00"),
                )
            ) == INVOICE_COUNT
            invoice_statuses = dict(
                db.execute(
                    select(BillingInvoice.status, func.count(BillingInvoice.id))
                    .where(BillingInvoice.notes.contains(SYNTHETIC_MARKER))
                    .group_by(BillingInvoice.status)
                ).all()
            )
            assert invoice_statuses == {"draft": 2, "issued": 2, "partially_paid": 2, "paid": 2}
            assert db.scalar(
                select(func.count(PatientInsurancePolicy.id)).where(
                    PatientInsurancePolicy.policy_number.like("SYN-POL-%")
                )
            ) == POLICY_COUNT
            assert db.scalar(select(func.count(InsuranceClaim.id)).where(InsuranceClaim.notes.contains(SYNTHETIC_MARKER))) == CLAIM_COUNT
            assert db.scalar(
                select(func.count(AuditLog.id)).where(AuditLog.details["source"].astext == SYNTHETIC_MARKER)
            ) == audit_count

            db.refresh(active_triage)
            db.refresh(active_check_in)
            assert (active_triage.admitted_at, active_triage.triaged_at) == active_triage_timestamps
            assert (active_check_in.admitted_at, active_check_in.triaged_at) == active_check_in_timestamps

            original_appointment_notes = active_check_in.appointment.notes
            active_check_in.appointment.notes = "not a deterministic synthetic appointment"
            db.flush()
            with pytest.raises(RuntimeError, match="refusing to refresh"):
                refresh_synthetic_pilot_waits_in_session(db, now=rerun_now)
            db.refresh(active_triage)
            db.refresh(active_check_in)
            assert (active_triage.admitted_at, active_triage.triaged_at) == active_triage_timestamps
            assert (active_check_in.admitted_at, active_check_in.triaged_at) == active_check_in_timestamps
            active_check_in.appointment.notes = original_appointment_notes
            db.flush()

            refresh = refresh_synthetic_pilot_waits_in_session(db, now=rerun_now)
            repeated_refresh = refresh_synthetic_pilot_waits_in_session(db, now=rerun_now)
            assert refresh.refreshed == 2
            assert repeated_refresh == refresh
            assert db.scalar(select(func.count(Visit.id)).where(Visit.notes.contains(SYNTHETIC_MARKER))) == VISIT_COUNT
            assert db.scalar(
                select(func.count(AuditLog.id)).where(AuditLog.details["source"].astext == SYNTHETIC_MARKER)
            ) == audit_count

            db.refresh(active_triage)
            db.refresh(active_check_in)
            db.refresh(terminal_visit)
            db.refresh(unrelated_visit)
            assert active_triage.admitted_at == rerun_now - timedelta(minutes=18)
            assert active_triage.triaged_at == rerun_now - timedelta(minutes=10)
            assert active_triage.seen_at is None
            assert active_triage.discharged_at is None
            assert active_check_in.admitted_at == rerun_now - timedelta(minutes=6)
            assert active_check_in.triaged_at is None
            assert active_check_in.seen_at is None
            assert active_check_in.discharged_at is None
            assert (
                terminal_visit.admitted_at,
                terminal_visit.triaged_at,
                terminal_visit.seen_at,
                terminal_visit.discharged_at,
            ) == terminal_timestamps
            assert unrelated_visit.admitted_at == unrelated_admitted_at

            staff_options = EmergencyService(db).list_staff_options()
            option_names = {option.full_name for option in staff_options}
            assert "Dr. Nathan Reed" in option_names
            assert "Maya Thompson" in option_names

            raw_identity, raw_social = connection.exec_driver_sql(
                "SELECT identity_number, social_guarantee_number FROM patients "
                "WHERE hospital_id = %s AND medical_record_number = 'SYN-PILOT-001'",
                (str(DEFAULT_HOSPITAL_ID),),
            ).one()
            assert raw_identity.startswith("enc:v1:")
            assert raw_social.startswith("enc:v1:")
            assert "SYN-ID-0001" not in raw_identity
            assert "SYN-SG-0001" not in raw_social

            connected_claim = db.scalar(select(InsuranceClaim).where(InsuranceClaim.notes.contains(SYNTHETIC_MARKER)))
            assert connected_claim is not None
            assert connected_claim.patient_id == connected_claim.policy.patient_id
            assert connected_claim.visit_id is not None

            linked_authorization = db.scalar(
                select(InsuranceAuthorization).where(InsuranceAuthorization.visit_id.is_not(None))
            )
            assert linked_authorization is not None
            assert linked_authorization.visit_reference is not None
            assert linked_authorization.visit_reference.startswith("VIS-")
            assert linked_authorization.patient.medical_record_number in linked_authorization.visit_reference
            assert str(linked_authorization.visit_id) not in linked_authorization.visit_reference
    finally:
        db.close()
        if transaction.is_active:
            transaction.rollback()
        connection.close()
        engine.dispose()
