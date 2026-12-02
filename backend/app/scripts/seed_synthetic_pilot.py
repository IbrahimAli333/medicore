from __future__ import annotations

import argparse
import json
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta, timezone
from decimal import Decimal
from uuid import UUID

from fastapi import Request
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

import app.db.base  # noqa: F401 - register SQLAlchemy models before script execution.
from app.crud.patient import create_patient
from app.db.session import tenant_session
from app.models.enums import CareSetting
from app.models.patient import Patient
from app.models.user import User
from app.modules.appointments.models import Appointment
from app.modules.appointments.schemas import AppointmentCreate, AppointmentStatus
from app.modules.appointments.service import AppointmentService
from app.modules.billing.models import BillingInvoice, BillingPayment, ServiceCatalogItem, TariffPlan, TariffRate
from app.modules.billing.schemas import (
    BillingInvoiceCreate,
    BillingLineItemCreate,
    BillingPaymentCreate,
    PaymentMethod,
    ServiceCatalogItemCreate,
    TariffPlanCreate,
    TariffRateCreate,
)
from app.modules.billing.service import BillingService
from app.modules.insurance.models import (
    InsuranceAuthorization,
    InsuranceClaim,
    InsuranceProvider,
    PatientInsurancePolicy,
)
from app.modules.insurance.schemas import (
    AuthorizationStatus,
    ClaimStatus,
    ClaimStatusUpdate,
    InsuranceAuthorizationCreate,
    InsuranceClaimCreate,
    InsuranceProviderCreate,
    PatientInsurancePolicyCreate,
    PolicyStatus,
)
from app.modules.insurance.service import InsuranceService
from app.modules.visits.models import Visit
from app.modules.visits.schemas import VisitCreate, VisitServiceType, VisitStatus, VisitType
from app.modules.visits.service import VisitService
from app.schemas.patient import PatientCreate
from app.scripts.seed_staff import (
    DEFAULT_HOSPITAL_ID,
    STAFF,
    ensure_default_hospital,
    ensure_departments,
    ensure_dev_environment,
    ensure_staff_member,
    ensure_stock_locations,
)
from app.services.audit import record_audit_log

SYNTHETIC_MARKER = "SYNTHETIC_PILOT_V1"
PATIENT_COUNT = 24
APPOINTMENT_COUNT = 16
VISIT_COUNT = 8
POLICY_COUNT = 18
AUTHORIZATION_COUNT = 4
CLAIM_COUNT = 6
INVOICE_COUNT = 8

FIRST_NAMES = (
    "Aysel",
    "Nigar",
    "Leyla",
    "Zahra",
    "Gunay",
    "Sabina",
    "Farid",
    "Murad",
    "Rashad",
    "Tural",
    "Kamran",
    "Orkhan",
)
LAST_NAMES = (
    "Aliyeva",
    "Mammadova",
    "Hasanova",
    "Ibrahimova",
    "Karimova",
    "Rahimova",
    "Aliyev",
    "Mammadov",
    "Hasanov",
    "Ibrahimov",
    "Karimov",
    "Rahimov",
)
REASONS = (
    "Routine cardiology consultation",
    "Blood pressure follow-up",
    "Intermittent chest discomfort",
    "Medication review",
    "Preventive health examination",
    "Shortness of breath assessment",
    "Post-treatment follow-up",
    "Diagnostic consultation",
)


@dataclass(frozen=True)
class SeedSummary:
    patients: int
    appointments: int
    visits: int
    providers: int
    policies: int
    authorizations: int
    claims: int
    invoices: int
    payments: int


@dataclass(frozen=True)
class WaitRefreshSummary:
    refreshed: int
    checked_in_minutes: int = 6
    triaged_minutes: int = 18


def synthetic_request() -> Request:
    return Request(
        {
            "type": "http",
            "http_version": "1.1",
            "method": "POST",
            "scheme": "http",
            "path": "/internal/dev/synthetic-pilot-seed",
            "raw_path": b"/internal/dev/synthetic-pilot-seed",
            "query_string": b"",
            "headers": [(b"user-agent", b"hospital-system-synthetic-pilot-seed/1")],
            "client": ("127.0.0.1", 0),
            "server": ("localhost", 80),
        }
    )


def _appointment_notes(index: int) -> str:
    return json.dumps(
        {"durationMinutes": 30, "seed": SYNTHETIC_MARKER, "index": index},
        sort_keys=True,
        separators=(",", ":"),
    )


def _staff_users(db: Session) -> dict[str, User]:
    emails = {
        "reception": "sofia.martinez@medicore.dev",
        "billing": "amara.johnson@medicore.dev",
        "insurance": "ethan.patel@medicore.dev",
        "doctor_card": "leila.karimova@medicore.dev",
        "doctor_er": "nathan.reed@medicore.dev",
        "nurse": "maya.thompson@medicore.dev",
    }
    users = {
        key: db.scalar(select(User).where(User.email == email))
        for key, email in emails.items()
    }
    missing = [key for key, user in users.items() if user is None]
    if missing:
        raise RuntimeError(f"Required development staff accounts are missing: {', '.join(missing)}")
    return {key: user for key, user in users.items() if user is not None}


def _ensure_prerequisites(db: Session) -> tuple[dict[str, object], dict[str, User]]:
    ensure_default_hospital(db)
    departments = ensure_departments(db)
    ensure_stock_locations(db, departments)
    for staff_seed in STAFF:
        ensure_staff_member(db, staff_seed, departments)
    db.flush()
    return departments, _staff_users(db)


def _ensure_providers(db: Session, actor: User, request: Request) -> list[InsuranceProvider]:
    service = InsuranceService(db)
    definitions = (
        ("SYN-AZN-001", "Synthetic Caspian Health Coverage"),
        ("SYN-AZN-002", "Synthetic Absheron Medical Plan"),
    )
    providers: list[InsuranceProvider] = []
    for payer_id, name in definitions:
        provider = db.scalar(select(InsuranceProvider).where(InsuranceProvider.payer_id == payer_id))
        if provider is None:
            provider = service.create_provider(
                InsuranceProviderCreate(
                    name=name,
                    payer_id=payer_id,
                    phone="+994 12 555 00 00",
                    email=f"{payer_id.lower()}@example.test",
                    address=f"{SYNTHETIC_MARKER}; Baku, Azerbaijan",
                ),
                actor.id,
                request,
            )
        providers.append(provider)
    return providers


def _ensure_patients(
    db: Session,
    *,
    actor: User,
    doctors: tuple[User, User],
    providers: list[InsuranceProvider],
    today: date,
    request: Request,
) -> list[Patient]:
    patients: list[Patient] = []
    for index in range(PATIENT_COUNT):
        sequence = index + 1
        mrn = f"SYN-PILOT-{sequence:03d}"
        patient = db.scalar(select(Patient).where(Patient.medical_record_number == mrn))
        if patient is None:
            provider = providers[index % len(providers)] if index < POLICY_COUNT else None
            patient = create_patient(
                db,
                PatientCreate(
                    medical_record_number=mrn,
                    first_name=FIRST_NAMES[index % len(FIRST_NAMES)],
                    last_name=LAST_NAMES[index % len(LAST_NAMES)],
                    date_of_birth=date(
                        today.year - (22 + index % 53),
                        1 + index % 12,
                        1 + index % 27,
                    ),
                    gender="female" if index % 2 == 0 else "male",
                    identity_number=f"SYN-ID-{sequence:04d}",
                    social_guarantee_number=f"SYN-SG-{sequence:04d}",
                    blood_group=("A+", "B+", "O+", "AB+")[index % 4],
                    preferred_language=("az", "ru", "en")[index % 3],
                    phone=f"+994 50 900 {sequence:02d} {sequence:02d}",
                    email=f"synthetic.patient.{sequence:03d}@example.com",
                    address_line1=f"Synthetic Street {sequence}",
                    city="Baku",
                    country="Azerbaijan",
                    emergency_contact_name=f"Synthetic Contact {sequence}",
                    emergency_contact_relationship="relative",
                    emergency_contact_phone=f"+994 51 800 {sequence:02d} {sequence:02d}",
                    insurance_provider_id=provider.id if provider else None,
                    primary_doctor_id=doctors[index % len(doctors)].id,
                    allergies="No known allergies" if index % 4 else "Synthetic penicillin allergy",
                    notes=f"{SYNTHETIC_MARKER}; generated patient {sequence}; not a real person.",
                ),
                hospital_id=DEFAULT_HOSPITAL_ID,
                created_by_id=actor.id,
            )
            record_audit_log(
                db,
                actor_id=actor.id,
                action="create_patient",
                entity_type="patient",
                entity_id=patient.id,
                request=request,
                details={"medical_record_number": mrn, "source": SYNTHETIC_MARKER},
            )
        elif SYNTHETIC_MARKER not in (patient.notes or ""):
            raise RuntimeError(f"MRN {mrn} exists but is not owned by {SYNTHETIC_MARKER}; refusing to modify it.")
        patients.append(patient)
    return patients


def _ensure_appointments(
    db: Session,
    *,
    patients: list[Patient],
    doctors: tuple[User, User],
    departments: dict[str, object],
    actor: User,
    today: date,
    request: Request,
) -> list[Appointment]:
    service = AppointmentService(db)
    appointments: list[Appointment] = []
    for index in range(APPOINTMENT_COUNT):
        notes = _appointment_notes(index + 1)
        appointment = db.scalar(select(Appointment).where(Appointment.notes == notes))
        if appointment is None:
            doctor = doctors[index % len(doctors)]
            department_code = "CARD" if index % 2 == 0 else "ER"
            appointment_day = today + timedelta(days=index - VISIT_COUNT)
            appointment = service.create_appointment(
                AppointmentCreate(
                    patient_id=patients[index].id,
                    doctor_id=doctor.id,
                    department_id=departments[department_code].id,
                    care_setting=(CareSetting.cardiology if department_code == "CARD" else CareSetting.emergency),
                    appointment_datetime=datetime.combine(
                        appointment_day,
                        time(hour=9 + index // 2, minute=0),
                        tzinfo=timezone.utc,
                    ),
                    status=(
                        AppointmentStatus.scheduled
                        if index >= VISIT_COUNT
                        else AppointmentStatus.confirmed
                    ),
                    notes=notes,
                ),
                actor.id,
                request,
            )
        appointments.append(appointment)
    return appointments


def _ensure_visits(
    db: Session,
    *,
    appointments: list[Appointment],
    nurse: User,
    actor: User,
    now: datetime,
    request: Request,
) -> list[Visit]:
    service = VisitService(db)
    statuses = (
        VisitStatus.completed,
        VisitStatus.completed,
        VisitStatus.ready_for_discharge,
        VisitStatus.with_provider,
        VisitStatus.triaged,
        VisitStatus.checked_in,
        VisitStatus.completed,
        VisitStatus.left_without_being_seen,
    )
    visits: list[Visit] = []
    for index, appointment in enumerate(appointments[:VISIT_COUNT]):
        sequence = index + 1
        marker = f"{SYNTHETIC_MARKER}; generated visit {sequence}."
        expected_mrn = f"SYN-PILOT-{sequence:03d}"
        visit = db.scalar(select(Visit).where(Visit.appointment_id == appointment.id))
        if visit is None:
            status = statuses[index]
            active_offset = {VisitStatus.triaged: 18, VisitStatus.checked_in: 6}.get(status)
            admitted_at = now - timedelta(minutes=active_offset) if active_offset is not None else appointment.appointment_datetime
            triaged_at = (
                now - timedelta(minutes=10)
                if status == VisitStatus.triaged
                else None
                if status == VisitStatus.checked_in
                else admitted_at + timedelta(minutes=8)
            )
            visit = service.create_visit(
                VisitCreate(
                    patient_id=appointment.patient_id,
                    appointment_id=appointment.id,
                    attending_doctor_id=appointment.doctor_id,
                    assigned_nurse_id=nurse.id,
                    department_id=appointment.department_id,
                    care_setting=CareSetting(appointment.care_setting),
                    visit_type=(VisitType.emergency if appointment.care_setting == "emergency" else VisitType.outpatient),
                    service_type=(VisitServiceType.follow_up if index % 3 == 1 else VisitServiceType.consultation),
                    reason_for_visit=REASONS[index % len(REASONS)],
                    status=status,
                    acuity=1 + index % 5,
                    admitted_at=admitted_at,
                    triaged_at=triaged_at,
                    seen_at=admitted_at + timedelta(minutes=25) if status not in {VisitStatus.checked_in, VisitStatus.triaged} else None,
                    discharged_at=admitted_at + timedelta(minutes=65) if status == VisitStatus.completed else None,
                    temperature_c=36.4 + (index % 4) * 0.2,
                    heart_rate=68 + index * 2,
                    systolic_bp=112 + index,
                    diastolic_bp=72 + index,
                    spo2=97 + index % 3,
                    respiratory_rate=15 + index % 4,
                    pain_score=index % 6,
                    notes=marker,
                ),
                actor.id,
                request,
            )
            appointment.status = "completed" if status == VisitStatus.completed else "checked_in"
            appointment.updated_by_id = actor.id
            db.add(appointment)
            db.flush()
        elif visit.notes != marker or appointment.notes != _appointment_notes(sequence) or visit.patient.medical_record_number != expected_mrn:
            raise RuntimeError(
                f"Visit for {expected_mrn} is not owned by deterministic {SYNTHETIC_MARKER} keys; refusing to modify it."
            )
        visits.append(visit)
    return visits


def refresh_synthetic_pilot_waits_in_session(
    db: Session,
    *,
    now: datetime | None = None,
) -> WaitRefreshSummary:
    """Refresh only marker-owned active pilot waits; never run from request paths."""
    refresh_now = now or datetime.now(timezone.utc)
    active_specs = (
        (5, VisitStatus.triaged.value, 18, 10),
        (6, VisitStatus.checked_in.value, 6, None),
    )
    candidates: list[tuple[Visit, int, int | None]] = []

    for sequence, expected_status, admitted_minutes, triaged_minutes in active_specs:
        marker = f"{SYNTHETIC_MARKER}; generated visit {sequence}."
        visit = db.scalar(select(Visit).where(Visit.notes == marker))
        if visit is None or visit.status != expected_status:
            # Missing, terminal, or otherwise transitioned records are not revived.
            continue

        expected_mrn = f"SYN-PILOT-{sequence:03d}"
        expected_appointment_notes = _appointment_notes(sequence)
        if (
            visit.patient is None
            or visit.patient.medical_record_number != expected_mrn
            or visit.appointment is None
            or visit.appointment.notes != expected_appointment_notes
            or visit.appointment.patient_id != visit.patient_id
        ):
            raise RuntimeError(
                f"Active visit for {expected_mrn} is not owned by deterministic {SYNTHETIC_MARKER} keys; "
                "refusing to refresh it."
            )

        candidates.append((visit, admitted_minutes, triaged_minutes))

    for visit, admitted_minutes, triaged_minutes in candidates:
        visit.admitted_at = refresh_now - timedelta(minutes=admitted_minutes)
        visit.triaged_at = (
            refresh_now - timedelta(minutes=triaged_minutes)
            if triaged_minutes is not None
            else None
        )
        visit.seen_at = None
        visit.discharged_at = None
        db.add(visit)

    db.flush()
    return WaitRefreshSummary(refreshed=len(candidates))


def _ensure_policies(
    db: Session,
    *,
    patients: list[Patient],
    providers: list[InsuranceProvider],
    actor: User,
    today: date,
    request: Request,
) -> list[PatientInsurancePolicy]:
    service = InsuranceService(db)
    policies: list[PatientInsurancePolicy] = []
    for index in range(POLICY_COUNT):
        sequence = index + 1
        policy_number = f"SYN-POL-{sequence:04d}"
        policy = db.scalar(select(PatientInsurancePolicy).where(PatientInsurancePolicy.policy_number == policy_number))
        if policy is None:
            expired = index in {15, 16}
            policy = service.create_policy(
                PatientInsurancePolicyCreate(
                    patient_id=patients[index].id,
                    provider_id=providers[index % len(providers)].id,
                    plan_name="Synthetic Pilot Standard" if index % 2 == 0 else "Synthetic Pilot Plus",
                    policy_number=policy_number,
                    group_number=f"SYN-GRP-{1 + index % 3}",
                    subscriber_name=f"{patients[index].first_name} {patients[index].last_name}",
                    subscriber_relationship="self",
                    coverage_start=today - timedelta(days=400),
                    coverage_end=today - timedelta(days=30) if expired else today + timedelta(days=330),
                    status=PolicyStatus.expired if expired else (PolicyStatus.pending_verification if index == 17 else PolicyStatus.active),
                ),
                actor.id,
                request,
            )
            if policy.status == PolicyStatus.active.value:
                policy.eligibility_status = "eligible"
                policy.eligibility_checked_at = datetime.now(timezone.utc)
                policy.eligibility_reference = f"SYN-ELG-{sequence:04d}"
                policy.eligibility_notes = f"{SYNTHETIC_MARKER}; simulated eligibility result."
                db.add(policy)
                db.flush()
        policies.append(policy)
    return policies


def _ensure_authorizations(
    db: Session,
    *,
    policies: list[PatientInsurancePolicy],
    appointments: list[Appointment],
    visits: list[Visit],
    actor: User,
    now: datetime,
    request: Request,
) -> list[InsuranceAuthorization]:
    service = InsuranceService(db)
    statuses = (AuthorizationStatus.approved, AuthorizationStatus.pending, AuthorizationStatus.denied, AuthorizationStatus.approved)
    authorizations: list[InsuranceAuthorization] = []
    for index in range(AUTHORIZATION_COUNT):
        number = f"SYN-AUTH-{index + 1:04d}"
        authorization = db.scalar(
            select(InsuranceAuthorization).where(InsuranceAuthorization.authorization_number == number)
        )
        if authorization is None:
            authorization = service.create_authorization(
                InsuranceAuthorizationCreate(
                    policy_id=policies[index].id,
                    patient_id=policies[index].patient_id,
                    appointment_id=appointments[index].id,
                    visit_id=visits[index].id,
                    authorization_number=number,
                    service_type="specialist_consultation",
                    status=statuses[index],
                    requested_at=now - timedelta(days=10 - index),
                    approved_at=now - timedelta(days=8 - index) if statuses[index] == AuthorizationStatus.approved else None,
                    expires_at=now + timedelta(days=30),
                    notes=f"{SYNTHETIC_MARKER}; generated authorization {index + 1}.",
                ),
                actor.id,
                request,
            )
        authorizations.append(authorization)
    return authorizations


def _ensure_claims(
    db: Session,
    *,
    policies: list[PatientInsurancePolicy],
    appointments: list[Appointment],
    visits: list[Visit],
    authorizations: list[InsuranceAuthorization],
    actor: User,
    request: Request,
) -> list[InsuranceClaim]:
    service = InsuranceService(db)
    targets = (
        ClaimStatus.pending,
        ClaimStatus.submitted,
        ClaimStatus.approved,
        ClaimStatus.partially_approved,
        ClaimStatus.denied,
        ClaimStatus.approved,
    )
    claims: list[InsuranceClaim] = []
    for index in range(CLAIM_COUNT):
        marker = f"{SYNTHETIC_MARKER}; generated claim {index + 1}."
        claim = db.scalar(select(InsuranceClaim).where(InsuranceClaim.notes == marker))
        if claim is None:
            claim = service.create_claim(
                InsuranceClaimCreate(
                    patient_id=policies[index].patient_id,
                    policy_id=policies[index].id,
                    provider_id=policies[index].provider_id,
                    appointment_id=appointments[index].id,
                    visit_id=visits[index].id,
                    authorization_id=authorizations[index].id if index < len(authorizations) else None,
                    service_date=visits[index].admitted_at.date(),
                    diagnosis_code=f"SYN-DX-{index + 1:02d}",
                    procedure_code=f"SYN-PROC-{index + 1:02d}",
                    billed_amount=Decimal("200.00") + Decimal(index * 25),
                    notes=marker,
                ),
                actor.id,
                request,
            )
            target = targets[index]
            if target != ClaimStatus.pending:
                claim = service.submit_claim(claim.id, actor.id, request)
            if target in {ClaimStatus.approved, ClaimStatus.partially_approved, ClaimStatus.denied}:
                billed = claim.billed_amount
                allowed = billed - Decimal("20.00") if target != ClaimStatus.denied else Decimal("0.00")
                payer_paid = allowed - Decimal("30.00") if target != ClaimStatus.denied else Decimal("0.00")
                claim = service.update_claim_status(
                    claim.id,
                    ClaimStatusUpdate(
                        status=target,
                        allowed_amount=allowed,
                        payer_paid_amount=payer_paid,
                        copay_amount=Decimal("30.00") if target != ClaimStatus.denied else Decimal("0.00"),
                        denial_reason="Synthetic plan exclusion" if target == ClaimStatus.denied else None,
                    ),
                    actor.id,
                    request,
                )
        claims.append(claim)
    return claims


def _ensure_invoices(
    db: Session,
    *,
    visits: list[Visit],
    claims: list[InsuranceClaim],
    actor: User,
    catalog_items: list[ServiceCatalogItem],
    tariff_plan: TariffPlan,
    today: date,
    request: Request,
) -> tuple[list[BillingInvoice], list[BillingPayment]]:
    service = BillingService(db)
    invoices: list[BillingInvoice] = []
    payments: list[BillingPayment] = []
    for index, visit in enumerate(visits[:INVOICE_COUNT]):
        marker = f"{SYNTHETIC_MARKER}; generated invoice {index + 1}."
        invoice = db.scalar(select(BillingInvoice).where(BillingInvoice.notes == marker))
        payment_reference = f"SYN-PAY-{index + 1:04d}"
        if invoice is None:
            insured = index < len(claims)
            invoice = service.create_invoice(
                BillingInvoiceCreate(
                    patient_id=visit.patient_id,
                    visit_id=visit.id,
                    appointment_id=visit.appointment_id,
                    insurance_claim_id=claims[index].id if insured else None,
                    issue_date=today,
                    due_date=today + timedelta(days=30),
                    notes=marker,
                    line_items=[
                        BillingLineItemCreate(
                            visit_id=visit.id,
                            service_date=visit.admitted_at.date(),
                            service_catalog_item_id=catalog_items[index].id,
                            tariff_plan_id=tariff_plan.id,
                            quantity=Decimal("1.00"),
                            insurance_responsibility_amount=Decimal("90.00") if insured else Decimal("0.00"),
                            patient_responsibility_amount=Decimal("30.00") if insured else Decimal("120.00"),
                        )
                    ],
                ),
                actor.id,
                request,
            )
            if index >= 2:
                invoice = service.issue_invoice(invoice.id, actor.id, request)
                if index in {4, 5, 6, 7}:
                    amount = invoice.balance_amount if index in {6, 7} else invoice.balance_amount / Decimal("2")
                    invoice = service.record_payment(
                        invoice.id,
                        BillingPaymentCreate(
                            amount=amount,
                            payment_method=(PaymentMethod.card if index % 2 == 0 else PaymentMethod.cash),
                            payment_reference=payment_reference,
                            notes=f"{SYNTHETIC_MARKER}; simulated patient payment.",
                        ),
                        actor.id,
                        request,
                    )
        payment = db.scalar(select(BillingPayment).where(BillingPayment.payment_reference == payment_reference))
        if payment is not None and invoice.status == "issued":
            # Repair derived totals/statuses from seed runs made before payment
            # relationship invalidation was enforced in BillingRepository.
            db.expire(invoice, ["payments"])
            invoice = service._recalculate_invoice(invoice, actor.id)
        if payment is not None:
            payments.append(payment)
        invoices.append(invoice)
    return invoices, payments


def _ensure_billing_tariffs(
    db: Session,
    *,
    actor: User,
    today: date,
    request: Request,
) -> tuple[list[ServiceCatalogItem], TariffPlan]:
    service = BillingService(db)
    plan = db.scalar(select(TariffPlan).where(TariffPlan.code == "SYN-PILOT-AZN"))
    if plan is None:
        plan = service.create_tariff_plan(
            TariffPlanCreate(code="SYN-PILOT-AZN", name="Synthetic Pilot AZN Tariff", currency="AZN"),
            actor.id,
            request,
        )
    if plan.state == "draft":
        plan = service.activate_tariff_plan(plan.id, actor.id, request)
    if plan.state != "active":
        raise RuntimeError("Synthetic pilot tariff plan exists but is not active")

    items: list[ServiceCatalogItem] = []
    effective_from = datetime.combine(today - timedelta(days=365), time.min, tzinfo=timezone.utc)
    for index in range(INVOICE_COUNT):
        code = f"SYN-SVC-{index + 1:02d}"
        item = db.scalar(select(ServiceCatalogItem).where(ServiceCatalogItem.code == code))
        if item is None:
            item = service.create_catalog_item(
                ServiceCatalogItemCreate(
                    code=code,
                    name=f"Synthetic consultation service {index + 1}",
                    description=f"{SYNTHETIC_MARKER}; deterministic fictional billing service.",
                    revenue_category="consultation",
                ),
                actor.id,
                request,
            )
        if not item.is_active:
            raise RuntimeError(f"Synthetic pilot catalog item {code} exists but is inactive")
        rate = db.scalar(
            select(TariffRate).where(
                TariffRate.tariff_plan_id == plan.id,
                TariffRate.catalog_item_id == item.id,
                TariffRate.version == 1,
            )
        )
        if rate is None:
            rate = service.create_tariff_rate(
                TariffRateCreate(
                    tariff_plan_id=plan.id,
                    catalog_item_id=item.id,
                    effective_from=effective_from,
                    unit_price=Decimal("120.00"),
                ),
                actor.id,
                request,
            )
            rate = service.publish_tariff_rate(rate.id, actor.id, request)
        if rate.state != "published" or rate.unit_price != Decimal("120.00"):
            raise RuntimeError(f"Synthetic pilot tariff rate for {code} is not the expected published rate")
        items.append(item)
    return items, plan


def seed_synthetic_pilot_in_session(
    db: Session,
    *,
    today: date | None = None,
    now: datetime | None = None,
) -> SeedSummary:
    seed_today = today or date.today()
    seed_now = now or datetime.now(timezone.utc)
    request = synthetic_request()
    departments, users = _ensure_prerequisites(db)
    providers = _ensure_providers(db, users["insurance"], request)
    doctors = (users["doctor_card"], users["doctor_er"])
    patients = _ensure_patients(
        db,
        actor=users["reception"],
        doctors=doctors,
        providers=providers,
        today=seed_today,
        request=request,
    )
    appointments = _ensure_appointments(
        db,
        patients=patients,
        doctors=doctors,
        departments=departments,
        actor=users["reception"],
        today=seed_today,
        request=request,
    )
    visits = _ensure_visits(
        db,
        appointments=appointments,
        nurse=users["nurse"],
        actor=users["reception"],
        now=seed_now,
        request=request,
    )
    policies = _ensure_policies(
        db,
        patients=patients,
        providers=providers,
        actor=users["insurance"],
        today=seed_today,
        request=request,
    )
    authorizations = _ensure_authorizations(
        db,
        policies=policies,
        appointments=appointments,
        visits=visits,
        actor=users["insurance"],
        now=seed_now,
        request=request,
    )
    claims = _ensure_claims(
        db,
        policies=policies,
        appointments=appointments,
        visits=visits,
        authorizations=authorizations,
        actor=users["insurance"],
        request=request,
    )
    catalog_items, tariff_plan = _ensure_billing_tariffs(
        db,
        actor=users["billing"],
        today=seed_today,
        request=request,
    )
    invoices, payments = _ensure_invoices(
        db,
        visits=visits,
        claims=claims,
        actor=users["billing"],
        catalog_items=catalog_items,
        tariff_plan=tariff_plan,
        today=seed_today,
        request=request,
    )
    db.flush()
    return SeedSummary(
        patients=len(patients),
        appointments=len(appointments),
        visits=len(visits),
        providers=len(providers),
        policies=len(policies),
        authorizations=len(authorizations),
        claims=len(claims),
        invoices=len(invoices),
        payments=len(payments),
    )


def seed_synthetic_pilot() -> SeedSummary:
    ensure_dev_environment("Synthetic pilot seed")
    with tenant_session(DEFAULT_HOSPITAL_ID) as db:
        try:
            summary = seed_synthetic_pilot_in_session(db)
            db.commit()
            return summary
        except IntegrityError as exc:
            db.rollback()
            raise RuntimeError("Synthetic pilot seed failed because of a database integrity conflict.") from exc
        except Exception:
            db.rollback()
            raise


def refresh_synthetic_pilot_waits() -> WaitRefreshSummary:
    ensure_dev_environment("Synthetic pilot wait refresh")
    with tenant_session(DEFAULT_HOSPITAL_ID) as db:
        try:
            summary = refresh_synthetic_pilot_waits_in_session(db)
            if summary.refreshed != 2:
                raise RuntimeError(
                    f"Expected two active {SYNTHETIC_MARKER} visits, refreshed {summary.refreshed}; "
                    "seed or inspect the synthetic pilot dataset first."
                )
            db.commit()
            return summary
        except Exception:
            db.rollback()
            raise


def main() -> None:
    parser = argparse.ArgumentParser(description="Seed or refresh the fictional synthetic pilot dataset.")
    parser.add_argument(
        "--refresh-active-waits",
        action="store_true",
        help="Refresh only the two marker-owned active synthetic waits to 6 and 18 minutes.",
    )
    args = parser.parse_args()
    if args.refresh_active_waits:
        refresh = refresh_synthetic_pilot_waits()
        print(f"Synthetic pilot waits refreshed ({SYNTHETIC_MARKER}).")
        print(f"- refreshed: {refresh.refreshed}")
        print(f"- checked-in wait: {refresh.checked_in_minutes} minutes")
        print(f"- triaged wait: {refresh.triaged_minutes} minutes")
        return

    summary = seed_synthetic_pilot()
    print(f"Synthetic pilot dataset ready ({SYNTHETIC_MARKER}).")
    for field, value in summary.__dict__.items():
        print(f"- {field}: {value}")
    print("All generated patient identities are fictional and use the reserved example.com domain.")


if __name__ == "__main__":
    main()
