from datetime import datetime, timezone
from types import SimpleNamespace
from uuid import uuid4

import pytest
from fastapi import HTTPException, status

from app.models.enums import CareSetting, UserRole
from app.models.patient import Patient
from app.models.user import User
from app.modules.appointments.models import Appointment
from app.modules.visits.schemas import VisitCreate
from app.modules.visits.service import VisitService, validate_visit_status_transition


@pytest.mark.parametrize(
    ("current_status", "next_status"),
    [
        ("scheduled", "checked_in"),
        ("checked_in", "with_provider"),
        ("triaged", "with_provider"),
        ("with_provider", "ready_for_discharge"),
        ("ready_for_discharge", "completed"),
        ("ready_for_discharge", "with_provider"),
        ("completed", "completed"),
    ],
)
def test_visit_status_transition_allows_outpatient_path(current_status: str, next_status: str) -> None:
    validate_visit_status_transition(current_status, next_status)


@pytest.mark.parametrize(
    ("current_status", "next_status"),
    [
        ("scheduled", "completed"),
        ("checked_in", "completed"),
        ("completed", "with_provider"),
        ("cancelled", "checked_in"),
        ("left_without_being_seen", "with_provider"),
    ],
)
def test_visit_status_transition_rejects_broken_jumps(current_status: str, next_status: str) -> None:
    with pytest.raises(HTTPException) as exc_info:
        validate_visit_status_transition(current_status, next_status)

    assert exc_info.value.status_code == status.HTTP_409_CONFLICT


def test_create_visit_rejects_duplicate_appointment(monkeypatch: pytest.MonkeyPatch) -> None:
    patient_id = uuid4()
    appointment_id = uuid4()
    actor_id = uuid4()

    class FakeSession:
        def get(self, model, object_id):
            objects = {
                (Patient, patient_id): SimpleNamespace(id=patient_id),
                (User, actor_id): SimpleNamespace(id=actor_id),
                (Appointment, appointment_id): SimpleNamespace(id=appointment_id, patient_id=patient_id),
            }
            return objects.get((model, object_id))

    service = VisitService(FakeSession())
    service.repository = SimpleNamespace(
        get_by_appointment=lambda checked_appointment_id: (
            SimpleNamespace(id=uuid4()) if checked_appointment_id == appointment_id else None
        ),
    )
    payload = VisitCreate(
        patient_id=patient_id,
        appointment_id=appointment_id,
        attending_doctor_id=uuid4(),
        reason_for_visit="Annual follow-up",
        status="checked_in",
        admitted_at=datetime.now(timezone.utc),
    )
    monkeypatch.setattr("app.modules.visits.service.can_access_patient", lambda *args, **kwargs: True)

    with pytest.raises(HTTPException) as exc_info:
        service.create_visit(payload, actor_id=actor_id, request=SimpleNamespace())

    assert exc_info.value.status_code == status.HTTP_409_CONFLICT
    assert "already exists" in exc_info.value.detail


def test_create_visit_uses_appointment_doctor_and_department(monkeypatch: pytest.MonkeyPatch) -> None:
    patient_id = uuid4()
    appointment_id = uuid4()
    actor_id = uuid4()
    appointment_doctor_id = uuid4()
    submitted_doctor_id = uuid4()
    department_id = uuid4()
    captured_payload = None

    class FakeSession:
        info = {}

        def get(self, model, object_id):
            objects = {
                (Patient, patient_id): SimpleNamespace(id=patient_id),
                (User, actor_id): SimpleNamespace(id=actor_id),
                (User, appointment_doctor_id): SimpleNamespace(
                    id=appointment_doctor_id,
                    role=UserRole.doctor,
                    is_active=True,
                ),
                (Appointment, appointment_id): SimpleNamespace(
                    id=appointment_id,
                    patient_id=patient_id,
                    doctor_id=appointment_doctor_id,
                    department_id=department_id,
                    care_setting="ambulator",
                    status="scheduled",
                    updated_by_id=None,
                ),
            }
            return objects.get((model, object_id))

        def add(self, _obj):
            return None

        def flush(self):
            return None

    class FakeRepository:
        def get_by_appointment(self, _appointment_id):
            return None

        def create(self, payload, _actor_id):
            nonlocal captured_payload
            captured_payload = payload
            return SimpleNamespace(
                id=uuid4(),
                patient_id=payload.patient_id,
                appointment_id=payload.appointment_id,
                attending_doctor_id=payload.attending_doctor_id,
                department_id=payload.department_id,
                status=payload.status,
            )

    service = VisitService(FakeSession())
    service.repository = FakeRepository()
    payload = VisitCreate(
        patient_id=patient_id,
        appointment_id=appointment_id,
        attending_doctor_id=submitted_doctor_id,
        department_id=None,
        reason_for_visit="Annual follow-up",
        status="checked_in",
        admitted_at=datetime.now(timezone.utc),
    )
    monkeypatch.setattr("app.modules.visits.service.can_access_patient", lambda *args, **kwargs: True)
    monkeypatch.setattr("app.modules.visits.service.record_audit_log", lambda *args, **kwargs: None)
    monkeypatch.setattr("app.modules.visits.service.record_patient_check_in", lambda *args, **kwargs: None)
    monkeypatch.setattr(VisitService, "_validate_doctor", lambda *args, **kwargs: None)
    monkeypatch.setattr(VisitService, "_validate_department", lambda *args, **kwargs: None)

    service.create_visit(payload, actor_id=actor_id, request=SimpleNamespace())

    assert captured_payload is not None
    assert captured_payload.attending_doctor_id == appointment_doctor_id
    assert captured_payload.department_id == department_id
    assert captured_payload.care_setting == CareSetting.ambulator


def test_create_walk_in_visit_persists_triage_without_provider(monkeypatch: pytest.MonkeyPatch) -> None:
    patient_id = uuid4()
    actor_id = uuid4()
    captured_payload = None

    class FakeSession:
        info = {}

        def get(self, model, object_id):
            objects = {
                (Patient, patient_id): SimpleNamespace(id=patient_id),
                (User, actor_id): SimpleNamespace(id=actor_id),
            }
            return objects.get((model, object_id))

    class FakeRepository:
        def create(self, payload, _actor_id):
            nonlocal captured_payload
            captured_payload = payload
            return SimpleNamespace(
                id=uuid4(),
                patient_id=payload.patient_id,
                appointment_id=None,
                attending_doctor_id=payload.attending_doctor_id,
                assigned_nurse_id=payload.assigned_nurse_id,
                department_id=payload.department_id,
                status=payload.status,
            )

    service = VisitService(FakeSession())
    service.repository = FakeRepository()
    payload = VisitCreate(
        patient_id=patient_id,
        reason_for_visit="Walk-in cough and fever",
        status="checked_in",
        service_type="consultation",
        acuity=3,
        temperature_c=38.2,
        heart_rate=104,
    )
    monkeypatch.setattr("app.modules.visits.service.can_access_patient", lambda *args, **kwargs: True)
    monkeypatch.setattr("app.modules.visits.service.record_audit_log", lambda *args, **kwargs: None)
    monkeypatch.setattr("app.modules.visits.service.record_patient_check_in", lambda *args, **kwargs: None)

    visit = service.create_visit(payload, actor_id=actor_id, request=SimpleNamespace())

    assert visit.attending_doctor_id is None
    assert captured_payload is not None
    assert captured_payload.service_type == "consultation"
    assert captured_payload.acuity == 3
    assert captured_payload.temperature_c == 38.2
    assert captured_payload.heart_rate == 104
    assert captured_payload.vitals_captured_at is not None


@pytest.mark.parametrize(
    "doctor",
    [
        SimpleNamespace(id=uuid4(), role=UserRole.nurse, is_active=True),
        SimpleNamespace(id=uuid4(), role=UserRole.doctor, is_active=False),
        None,
    ],
)
def test_validate_doctor_rejects_invalid_or_inactive_users(doctor) -> None:
    doctor_id = uuid4()

    class FakeSession:
        info = {}

        def get(self, model, object_id):
            if model is User and object_id == doctor_id:
                return doctor
            return None

    service = VisitService(FakeSession())

    with pytest.raises(HTTPException) as exc_info:
        service._validate_doctor(doctor_id)

    assert exc_info.value.status_code == status.HTTP_404_NOT_FOUND
