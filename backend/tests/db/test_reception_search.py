from __future__ import annotations

import os
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import date, datetime, timezone
from pathlib import Path
from uuid import UUID, uuid4

import pytest
from alembic import command
from alembic.config import Config
from fastapi import Depends
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import Session, sessionmaker

import app.db.base  # noqa: F401 - register SQLAlchemy models for DB tests.
from app.api import deps as deps_module
from app.db.session import get_db
from app.main import app
from app.models.audit_log import AuditLog
from app.models.enums import CareSetting, UserRole
from app.models.hospital import Hospital, UserHospitalMembership
from app.models.patient import Patient
from app.models.user import User
from app.modules.billing.models import BillingInvoice
from app.modules.departments.models import Department
from app.modules.inpatient.models import InpatientAdmission
from app.modules.insurance.models import (
    InsuranceAuthorization,
    InsuranceClaim,
    InsuranceProvider,
    PatientInsurancePolicy,
)
from app.modules.staff.models import StaffProfile
from app.modules.visits.models import Visit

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
def db_session_factory(db_engine):
    return sessionmaker(autocommit=False, autoflush=False, bind=db_engine)


@contextmanager
def _route_overrides(session_factory, user_id: UUID):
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
        yield
    finally:
        app.dependency_overrides.clear()


@dataclass(frozen=True)
class SearchFixture:
    hospital_id: UUID
    other_hospital_id: UUID
    receptionist_id: UUID
    admin_id: UUID
    multi_user_id: UUID
    patient_id: UUID
    visit_id: UUID
    admission_id: UUID
    invoice_id: UUID
    claim_id: UUID
    department_id: UUID
    doctor_id: UUID
    invoice_number: str
    mrn: str


@pytest.fixture()
def search_fixture(db_session_factory) -> SearchFixture:
    suffix = uuid4().hex[:10]
    now = datetime(2026, 1, 15, 10, 30, tzinfo=timezone.utc)
    other_now = datetime(2026, 1, 16, 9, 0, tzinfo=timezone.utc)

    hospital_id = uuid4()
    other_hospital_id = uuid4()
    receptionist_id = uuid4()
    admin_id = uuid4()
    multi_user_id = uuid4()
    doctor_id = uuid4()
    patient_id = uuid4()
    other_patient_id = uuid4()
    department_id = uuid4()
    visit_id = uuid4()
    admission_id = uuid4()
    provider_id = uuid4()
    policy_id = uuid4()
    authorization_id = uuid4()
    claim_id = uuid4()
    invoice_id = uuid4()
    invoice_number = f"INV-RGS-{suffix}"
    mrn = f"MRN-RGS-{suffix}"

    with db_session_factory() as session:
        session.add_all(
            [
                Hospital(
                    id=hospital_id,
                    name=f"Reception Search Hospital {suffix}",
                    short_name=f"RGS{suffix[:6]}",
                    timezone="UTC",
                    country="US",
                ),
                Hospital(
                    id=other_hospital_id,
                    name=f"Reception Other Hospital {suffix}",
                    short_name=f"RGO{suffix[:6]}",
                    timezone="UTC",
                    country="US",
                ),
            ]
        )
        session.add_all(
            [
                User(
                    id=receptionist_id,
                    email=f"reception-{suffix}@example.com",
                    hashed_password="hashed",
                    full_name="Reception Search User",
                    role=UserRole.receptionist,
                    is_active=True,
                ),
                User(
                    id=admin_id,
                    email=f"admin-{suffix}@example.com",
                    hashed_password="hashed",
                    full_name="Reception Search Admin",
                    role=UserRole.admin,
                    is_active=True,
                ),
                User(
                    id=multi_user_id,
                    email=f"multi-{suffix}@example.com",
                    hashed_password="hashed",
                    full_name="Reception Multi User",
                    role=UserRole.receptionist,
                    is_active=True,
                ),
                User(
                    id=doctor_id,
                    email=f"doctor-{suffix}@example.com",
                    hashed_password="hashed",
                    full_name="Dr Search",
                    role=UserRole.doctor,
                    is_active=True,
                ),
            ]
        )
        session.add_all(
            [
                UserHospitalMembership(
                    user_id=receptionist_id,
                    hospital_id=hospital_id,
                    role=UserRole.receptionist,
                    is_active=True,
                    is_default=True,
                ),
                UserHospitalMembership(
                    user_id=admin_id,
                    hospital_id=hospital_id,
                    role=UserRole.admin,
                    is_active=True,
                    is_default=True,
                ),
                UserHospitalMembership(
                    user_id=multi_user_id,
                    hospital_id=hospital_id,
                    role=UserRole.receptionist,
                    is_active=True,
                    is_default=True,
                ),
                UserHospitalMembership(
                    user_id=multi_user_id,
                    hospital_id=other_hospital_id,
                    role=UserRole.receptionist,
                    is_active=True,
                    is_default=False,
                ),
                UserHospitalMembership(
                    user_id=doctor_id,
                    hospital_id=hospital_id,
                    role=UserRole.doctor,
                    is_active=True,
                    is_default=True,
                ),
            ]
        )
        session.add(
            Department(
                id=department_id,
                hospital_id=hospital_id,
                name="Reception Search Clinic",
                code=f"RGS{suffix[:6]}",
                care_setting=CareSetting.ambulator.value,
            )
        )
        session.add_all(
            [
                StaffProfile(
                    hospital_id=hospital_id,
                    user_id=receptionist_id,
                    employee_id=f"REC-{suffix}",
                    status="active",
                    is_active=True,
                ),
                StaffProfile(
                    hospital_id=hospital_id,
                    user_id=multi_user_id,
                    employee_id=f"MUL-{suffix}",
                    status="active",
                    is_active=True,
                ),
                StaffProfile(
                    hospital_id=hospital_id,
                    user_id=doctor_id,
                    employee_id=f"DOC-{suffix}",
                    department_id=department_id,
                    status="active",
                    is_active=True,
                ),
            ]
        )
        session.add_all(
            [
                Patient(
                    id=patient_id,
                    hospital_id=hospital_id,
                    medical_record_number=mrn,
                    first_name="Shared",
                    last_name="Reception",
                    date_of_birth=date(1981, 2, 3),
                    gender="female",
                    status="active",
                    is_deleted=False,
                    created_at=now,
                ),
                Patient(
                    id=other_patient_id,
                    hospital_id=other_hospital_id,
                    medical_record_number=f"MRN-RGS-OTHER-{suffix}",
                    first_name="Shared",
                    last_name="Other",
                    date_of_birth=date(1984, 4, 5),
                    gender="male",
                    status="active",
                    is_deleted=False,
                    created_at=other_now,
                ),
            ]
        )
        session.add(
            Visit(
                id=visit_id,
                hospital_id=hospital_id,
                patient_id=patient_id,
                attending_doctor_id=doctor_id,
                department_id=department_id,
                care_setting=CareSetting.ambulator.value,
                visit_type="outpatient",
                service_type="consultation",
                reason_for_visit="Global search cough follow-up",
                status="checked_in",
                admitted_at=now,
                created_at=now,
            )
        )
        session.add(
            InpatientAdmission(
                id=admission_id,
                hospital_id=hospital_id,
                admission_number=f"ADM-RGS-{suffix}",
                patient_id=patient_id,
                visit_id=visit_id,
                department_id=department_id,
                attending_physician_id=doctor_id,
                admission_reason="Observation for reception search",
                admission_source="ambulator",
                status="admitted",
                is_icu=False,
                isolation_required=False,
                admitted_at=now,
                created_at=now,
            )
        )
        session.add(
            InsuranceProvider(
                id=provider_id,
                hospital_id=hospital_id,
                name=f"RGS Payer {suffix}",
                is_active=True,
            )
        )
        session.add(
            PatientInsurancePolicy(
                id=policy_id,
                hospital_id=hospital_id,
                patient_id=patient_id,
                provider_id=provider_id,
                plan_name="Search Plan",
                policy_number=f"POL-RGS-{suffix}",
                coverage_start=date(2026, 1, 1),
                is_primary=True,
                status="active",
                eligibility_status="eligible",
            )
        )
        session.add(
            InsuranceAuthorization(
                id=authorization_id,
                hospital_id=hospital_id,
                policy_id=policy_id,
                patient_id=patient_id,
                visit_id=visit_id,
                authorization_number=f"AUTH-RGS-{suffix}",
                service_type="consultation",
                status="approved",
            )
        )
        session.add(
            InsuranceClaim(
                id=claim_id,
                hospital_id=hospital_id,
                claim_number=f"CLM-RGS-{suffix}",
                patient_id=patient_id,
                policy_id=policy_id,
                provider_id=provider_id,
                visit_id=visit_id,
                authorization_id=authorization_id,
                status="approved",
                service_date=date(2026, 1, 15),
                billed_amount=250,
                allowed_amount=200,
                payer_paid_amount=120,
                patient_responsibility_amount=80,
            )
        )
        session.add(
            BillingInvoice(
                id=invoice_id,
                hospital_id=hospital_id,
                invoice_number=invoice_number,
                patient_id=patient_id,
                visit_id=visit_id,
                insurance_claim_id=claim_id,
                status="issued",
                issue_date=date(2026, 1, 15),
                subtotal_amount=250,
                paid_amount=100,
                refunded_amount=0,
                balance_amount=150,
                created_at=now,
            )
        )
        session.commit()

    return SearchFixture(
        hospital_id=hospital_id,
        other_hospital_id=other_hospital_id,
        receptionist_id=receptionist_id,
        admin_id=admin_id,
        multi_user_id=multi_user_id,
        patient_id=patient_id,
        visit_id=visit_id,
        admission_id=admission_id,
        invoice_id=invoice_id,
        claim_id=claim_id,
        department_id=department_id,
        doctor_id=doctor_id,
        invoice_number=invoice_number,
        mrn=mrn,
    )


def _client_get(session_factory, user_id: UUID, path: str, hospital_id: UUID):
    with _route_overrides(session_factory, user_id):
        return TestClient(app).get(path, headers={"X-Hospital-Id": str(hospital_id)})


def test_reception_search_requires_authentication() -> None:
    response = TestClient(app).get("/api/v1/reception/search")

    assert response.status_code == 401


def test_reception_search_requires_hospital_context_for_multi_hospital_user(
    db_session_factory,
    search_fixture,
) -> None:
    with _route_overrides(db_session_factory, search_fixture.multi_user_id):
        response = TestClient(app).get("/api/v1/reception/search")

    assert response.status_code == 400
    assert "X-Hospital-Id" in response.json()["detail"]


def test_reception_search_tenant_scopes_and_paginates(db_session_factory, search_fixture) -> None:
    response = _client_get(
        db_session_factory,
        search_fixture.receptionist_id,
        "/api/v1/reception/search?q=Shared&page=1&page_size=1",
        search_fixture.hospital_id,
    )

    assert response.status_code == 200
    payload = response.json()
    assert payload["page"] == 1
    assert payload["page_size"] == 1
    assert payload["total"] >= 3
    assert payload["has_next"] is True
    assert len(payload["items"]) == 1
    assert payload["items"][0]["patient_mrn"] == search_fixture.mrn


def test_reception_search_scopes_clinical_roles_without_query_errors(db_session_factory, search_fixture) -> None:
    # Doctors and nurses get correlated EXISTS predicates; the admission source
    # joins Patient, which used to strip the subquery's FROM clause (HTTP 500).
    response = _client_get(
        db_session_factory,
        search_fixture.doctor_id,
        "/api/v1/reception/search?page=1&page_size=50",
        search_fixture.hospital_id,
    )

    assert response.status_code == 200, response.text
    items = response.json()["items"]
    by_kind = {item["record_kind"]: item for item in items}
    assert by_kind["inpatient_admission"]["record_id"] == str(search_fixture.admission_id)
    assert by_kind["visit"]["record_id"] == str(search_fixture.visit_id)


def test_reception_search_filters_by_q_date_and_status(db_session_factory, search_fixture) -> None:
    response = _client_get(
        db_session_factory,
        search_fixture.receptionist_id,
        "/api/v1/reception/search"
        "?q=Global%20search%20cough"
        "&date_from=2026-01-15"
        "&date_to=2026-01-15"
        "&visit_status=checked_in",
        search_fixture.hospital_id,
    )

    assert response.status_code == 200
    items = response.json()["items"]
    assert [item["record_kind"] for item in items] == ["visit"]
    assert items[0]["visit_id"] == str(search_fixture.visit_id)

    admission_response = _client_get(
        db_session_factory,
        search_fixture.receptionist_id,
        "/api/v1/reception/search?admission_status=admitted",
        search_fixture.hospital_id,
    )
    assert admission_response.status_code == 200
    assert any(item["admission_id"] == str(search_fixture.admission_id) for item in admission_response.json()["items"])


def test_reception_search_hides_billing_without_billing_permission(db_session_factory, search_fixture) -> None:
    response = _client_get(
        db_session_factory,
        search_fixture.receptionist_id,
        f"/api/v1/reception/search?q={search_fixture.mrn}",
        search_fixture.hospital_id,
    )

    assert response.status_code == 200
    items = response.json()["items"]
    assert items
    assert "invoice" not in {item["record_kind"] for item in items}
    assert all(item["billing_summary"] is None for item in items)


def test_reception_search_returns_billing_for_authorized_user(db_session_factory, search_fixture) -> None:
    response = _client_get(
        db_session_factory,
        search_fixture.admin_id,
        f"/api/v1/reception/search?q={search_fixture.invoice_number}&invoice_status=issued&has_balance=true",
        search_fixture.hospital_id,
    )

    assert response.status_code == 200
    items = response.json()["items"]
    assert len(items) == 1
    item = items[0]
    assert item["record_kind"] == "invoice"
    assert item["invoice_id"] == str(search_fixture.invoice_id)
    assert item["billing_summary"]["balance_amount"] == "150.00"
    assert item["insurance_summary"]["claim_id"] == str(search_fixture.claim_id)


def test_reception_search_success_does_not_write_audit(db_session_factory, search_fixture) -> None:
    with db_session_factory() as session:
        before = session.scalar(select(func.count(AuditLog.id))) or 0

    response = _client_get(
        db_session_factory,
        search_fixture.receptionist_id,
        f"/api/v1/reception/search?q={search_fixture.mrn}",
        search_fixture.hospital_id,
    )

    assert response.status_code == 200
    with db_session_factory() as session:
        after = session.scalar(select(func.count(AuditLog.id))) or 0

    assert after == before
