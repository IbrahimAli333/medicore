from datetime import date, datetime, timezone
from types import SimpleNamespace
from uuid import UUID, uuid4

import pytest
from fastapi.testclient import TestClient

from app.api import deps as deps_module
from app.api.v1.endpoints import patients as patients_endpoint
from app.db.session import get_db
from app.main import app
from app.models.enums import UserRole
from app.models.hospital import Hospital
from app.models.user import User
from app.modules.staff.models import StaffProfile
from app.services import access_control


class DummySession:
    info: dict[str, object]

    def __init__(self) -> None:
        self.info = {}

    def add(self, _obj) -> None:
        return None

    def flush(self) -> None:
        return None

    def refresh(self, _obj) -> None:
        return None

    def rollback(self) -> None:
        return None


def _test_hospital() -> Hospital:
    return Hospital(
        id=uuid4(),
        name="Test Hospital",
        short_name="Test",
        timezone="UTC",
        country="US",
        is_active=True,
    )


def _test_user(role: UserRole, hospital_id: UUID) -> User:
    now = datetime.now(timezone.utc)
    user = User(
        id=uuid4(),
        email=f"{role.value}-{uuid4()}@example.com",
        hashed_password="hashed",
        full_name=f"{role.value} user",
        role=role,
        is_active=True,
        created_at=now,
        updated_at=now,
    )
    if role != UserRole.admin:
        user.staff_profile = StaffProfile(
            id=uuid4(),
            hospital_id=hospital_id,
            user_id=user.id,
            employee_id=f"EMP-{uuid4()}",
            status="active",
            is_active=True,
            created_at=now,
            updated_at=now,
        )
    return user


def _patient(*, hospital_id: UUID, status: str = "active", is_deleted: bool = False) -> SimpleNamespace:
    now = datetime.now(timezone.utc)
    return SimpleNamespace(
        id=uuid4(),
        hospital_id=hospital_id,
        medical_record_number=f"MRN-{uuid4()}",
        first_name="Ada",
        middle_name=None,
        last_name="Lovelace",
        date_of_birth=date(1980, 1, 1),
        gender="female",
        identity_number=None,
        organization=None,
        social_guarantee_number=None,
        archive_number=None,
        file_number=None,
        blood_group=None,
        workplace=None,
        priority_reason=None,
        preferred_language=None,
        phone=None,
        email=None,
        address=None,
        address_line1=None,
        address_line2=None,
        city=None,
        state=None,
        postal_code=None,
        country=None,
        emergency_contact_name=None,
        emergency_contact_relationship=None,
        emergency_contact_phone=None,
        insurance_provider_name=None,
        insurance_policy_number=None,
        insurance_provider_id=None,
        primary_doctor_id=None,
        allergies=None,
        notes=None,
        status=status,
        is_deleted=is_deleted,
        created_by_id=None,
        updated_by_id=None,
        deleted_by_id=uuid4() if is_deleted else None,
        deleted_at=now if is_deleted else None,
        created_at=now,
        updated_at=now,
    )


@pytest.fixture
def patient_route_overrides(monkeypatch: pytest.MonkeyPatch):
    session = DummySession()
    hospital = _test_hospital()
    app.dependency_overrides[get_db] = lambda: session
    app.dependency_overrides[deps_module.get_current_hospital] = lambda: hospital
    monkeypatch.setattr(access_control, "record_durable_audit_log", lambda *args, **kwargs: None)
    monkeypatch.setattr(patients_endpoint, "record_audit_log", lambda *args, **kwargs: None)
    monkeypatch.setattr(patients_endpoint, "can_access_patient", lambda *args, **kwargs: True)
    yield session, hospital
    app.dependency_overrides.clear()


def test_patient_archive_endpoint_sets_patient_inactive_and_deleted(
    patient_route_overrides,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _session, hospital = patient_route_overrides
    admin = _test_user(UserRole.admin, hospital.id)
    patient = _patient(hospital_id=hospital.id)
    app.dependency_overrides[deps_module.get_current_user] = lambda: admin
    monkeypatch.setattr(patients_endpoint, "get_patient", lambda *args, **kwargs: patient)

    response = TestClient(app).post(f"/api/v1/patients/{patient.id}/archive")

    assert response.status_code == 200
    assert response.json()["status"] == "inactive"
    assert response.json()["is_deleted"] is True
    assert patient.deleted_by_id == admin.id


def test_patient_reactivate_endpoint_restores_inactive_patient(
    patient_route_overrides,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _session, hospital = patient_route_overrides
    admin = _test_user(UserRole.admin, hospital.id)
    patient = _patient(hospital_id=hospital.id, status="inactive", is_deleted=True)
    app.dependency_overrides[deps_module.get_current_user] = lambda: admin
    monkeypatch.setattr(patients_endpoint, "get_patient", lambda *args, **kwargs: patient)

    response = TestClient(app).post(f"/api/v1/patients/{patient.id}/reactivate")

    assert response.status_code == 200
    assert response.json()["status"] == "active"
    assert response.json()["is_deleted"] is False
    assert patient.deleted_at is None
    assert patient.deleted_by_id is None
    assert patient.updated_by_id == admin.id


def test_patient_archive_endpoint_rejects_invalid_transition(
    patient_route_overrides,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _session, hospital = patient_route_overrides
    admin = _test_user(UserRole.admin, hospital.id)
    patient = _patient(hospital_id=hospital.id, status="inactive", is_deleted=True)
    app.dependency_overrides[deps_module.get_current_user] = lambda: admin
    monkeypatch.setattr(patients_endpoint, "get_patient", lambda *args, **kwargs: patient)

    response = TestClient(app).post(f"/api/v1/patients/{patient.id}/archive")

    assert response.status_code == 409
    assert response.json()["detail"] == "Patient is already archived"


def test_patient_lifecycle_routes_require_patient_manage(patient_route_overrides) -> None:
    _session, hospital = patient_route_overrides
    billing_user = _test_user(UserRole.billing_officer, hospital.id)
    patient = _patient(hospital_id=hospital.id)
    app.dependency_overrides[deps_module.get_current_user] = lambda: billing_user

    client = TestClient(app)
    archive_response = client.post(f"/api/v1/patients/{patient.id}/archive")
    include_archived_response = client.get("/api/v1/patients?include_archived=true")

    assert archive_response.status_code == 403
    assert include_archived_response.status_code == 403


def test_patient_update_endpoint_accepts_manual_intake_fields(
    patient_route_overrides,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _session, hospital = patient_route_overrides
    admin = _test_user(UserRole.admin, hospital.id)
    patient = _patient(hospital_id=hospital.id)
    app.dependency_overrides[deps_module.get_current_user] = lambda: admin
    monkeypatch.setattr(patients_endpoint, "get_patient", lambda *args, **kwargs: patient)

    response = TestClient(app).patch(
        f"/api/v1/patients/{patient.id}",
        json={
            "identity_number": "FAKE-ID-1001",
            "organization": "Fake Community Clinic",
            "social_guarantee_number": "FAKE-SGN-42",
            "archive_number": "ARCH-FAKE-7",
            "file_number": "FILE-FAKE-8",
            "blood_group": "O+",
            "workplace": "Example Workshop",
            "priority_reason": "Manual intake review",
            "preferred_language": "English",
        },
    )

    assert response.status_code == 200
    body = response.json()
    # National identifiers are masked in every standard read payload.
    assert body["identity_number"] == "••••1001"
    assert body["organization"] == "Fake Community Clinic"
    assert body["social_guarantee_number"] == "••••N-42"
    assert body["archive_number"] == "ARCH-FAKE-7"
    assert body["file_number"] == "FILE-FAKE-8"
    assert body["blood_group"] == "O+"
    assert body["workplace"] == "Example Workshop"
    assert body["priority_reason"] == "Manual intake review"
    assert body["preferred_language"] == "English"


def test_patient_update_ignores_masked_identifier_echo(
    patient_route_overrides,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _session, hospital = patient_route_overrides
    admin = _test_user(UserRole.admin, hospital.id)
    patient = _patient(hospital_id=hospital.id)
    patient.identity_number = "FAKE-ID-1001"
    patient.social_guarantee_number = "FAKE-SGN-42"
    app.dependency_overrides[deps_module.get_current_user] = lambda: admin
    monkeypatch.setattr(patients_endpoint, "get_patient", lambda *args, **kwargs: patient)

    response = TestClient(app).patch(
        f"/api/v1/patients/{patient.id}",
        json={
            "identity_number": "••••1001",
            "social_guarantee_number": "••••N-42",
            "workplace": "Updated Workshop",
        },
    )

    assert response.status_code == 200
    # The masked display echo must not overwrite the stored plaintext.
    assert patient.identity_number == "FAKE-ID-1001"
    assert patient.social_guarantee_number == "FAKE-SGN-42"
    assert patient.workplace == "Updated Workshop"


def test_patient_create_rejects_masked_identifier_values(patient_route_overrides) -> None:
    _session, hospital = patient_route_overrides
    admin = _test_user(UserRole.admin, hospital.id)
    app.dependency_overrides[deps_module.get_current_user] = lambda: admin

    response = TestClient(app).post(
        "/api/v1/patients",
        json={
            "first_name": "Ada",
            "last_name": "Lovelace",
            "date_of_birth": "1980-01-01",
            "identity_number": "••••1001",
        },
    )

    assert response.status_code == 422


def test_reveal_identifiers_returns_plaintext_and_audits(
    patient_route_overrides,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _session, hospital = patient_route_overrides
    admin = _test_user(UserRole.admin, hospital.id)
    patient = _patient(hospital_id=hospital.id)
    patient.identity_number = "FAKE-ID-1001"
    patient.social_guarantee_number = "FAKE-SGN-42"
    app.dependency_overrides[deps_module.get_current_user] = lambda: admin
    monkeypatch.setattr(patients_endpoint, "get_patient", lambda *args, **kwargs: patient)
    audit_calls: list[dict] = []
    monkeypatch.setattr(
        patients_endpoint,
        "record_audit_log",
        lambda *args, **kwargs: audit_calls.append(kwargs),
    )

    response = TestClient(app).get(f"/api/v1/patients/{patient.id}/identifiers")

    assert response.status_code == 200
    body = response.json()
    assert body["identity_number"] == "FAKE-ID-1001"
    assert body["social_guarantee_number"] == "FAKE-SGN-42"
    assert len(audit_calls) == 1
    assert audit_calls[0]["action"] == "reveal_patient_identifiers"
    details = audit_calls[0]["details"]
    # Field names only — never identifier values.
    assert details == {"fields": ["identity_number", "social_guarantee_number"]}


def test_reveal_identifiers_requires_patients_manage(
    patient_route_overrides,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _session, hospital = patient_route_overrides
    billing_user = _test_user(UserRole.billing_officer, hospital.id)
    patient = _patient(hospital_id=hospital.id)
    app.dependency_overrides[deps_module.get_current_user] = lambda: billing_user
    monkeypatch.setattr(patients_endpoint, "get_patient", lambda *args, **kwargs: patient)

    response = TestClient(app).get(f"/api/v1/patients/{patient.id}/identifiers")

    assert response.status_code == 403
