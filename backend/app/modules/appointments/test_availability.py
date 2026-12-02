from __future__ import annotations

from datetime import date, datetime, timezone, timedelta
from types import SimpleNamespace
from uuid import uuid4

import pytest
from fastapi import HTTPException, status

from app.modules.appointments.repository import AppointmentRepository
from app.modules.appointments.schemas import AppointmentCreate, AppointmentUpdate
from app.modules.appointments.service import AppointmentService, appointment_duration_minutes


def test_appointment_duration_minutes_reads_notes_metadata() -> None:
    assert appointment_duration_minutes('{"durationMinutes": 45, "reason": "Follow-up"}') == 45
    assert appointment_duration_minutes("Follow-up") == 30
    assert appointment_duration_minutes('{"durationMinutes": 999}') == 30


def test_available_slots_marks_existing_provider_appointment_as_booked(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    doctor_id = uuid4()
    appointment_tz = timezone(timedelta(hours=4))

    class FakeRepository:
        def list_provider_appointments_between(self, **kwargs):
            assert kwargs["doctor_id"] == doctor_id
            return [
                SimpleNamespace(
                    appointment_datetime=datetime(2030, 1, 2, 9, 0, tzinfo=appointment_tz),
                    notes='{"durationMinutes": 60}',
                )
            ]

    service = AppointmentService(SimpleNamespace())
    service.repository = FakeRepository()
    monkeypatch.setattr(AppointmentService, "_validate_doctor", lambda *args, **kwargs: None)

    slots = service.available_slots(
        doctor_id=doctor_id,
        department_id=None,
        appointment_date=date(2030, 1, 2),
        duration_minutes=30,
        timezone_offset_minutes=-240,
    )

    by_hour_minute = {(slot.start.hour, slot.start.minute): slot for slot in slots}
    assert by_hour_minute[(8, 0)].available is True
    assert by_hour_minute[(9, 0)].available is False
    assert by_hour_minute[(9, 0)].unavailable_reason == "booked"
    assert by_hour_minute[(9, 30)].available is False
    assert by_hour_minute[(10, 0)].available is True
    assert by_hour_minute[(8, 0)].start.utcoffset() == timedelta(hours=4)


class _WriteTrackingDb:
    def __init__(self) -> None:
        self.committed = False
        self.flushed = False
        self.deleted = False

    def add(self, _obj) -> None:
        return None

    def delete(self, _obj) -> None:
        self.deleted = True

    def flush(self) -> None:
        self.flushed = True

    def refresh(self, _obj) -> None:
        return None

    def commit(self) -> None:
        self.committed = True


def test_appointment_repository_writes_flush_without_committing() -> None:
    db = _WriteTrackingDb()
    repository = AppointmentRepository(db)
    payload = AppointmentCreate(
        patient_id=uuid4(),
        doctor_id=uuid4(),
        appointment_datetime=datetime(2030, 1, 2, 9, 0, tzinfo=timezone.utc),
    )

    appointment = repository.create(payload, actor_id=uuid4())
    repository.update(appointment, AppointmentUpdate(status="confirmed"), actor_id=uuid4())
    repository.delete(appointment)

    assert db.flushed is True
    assert db.deleted is True
    assert db.committed is False


def test_provider_availability_rejects_overlapping_create() -> None:
    doctor_id = uuid4()
    existing_id = uuid4()
    starts_at = datetime(2030, 1, 2, 9, 30, tzinfo=timezone.utc)

    class FakeRepository:
        def list_provider_appointments_between(self, **kwargs):
            assert kwargs["doctor_id"] == doctor_id
            return [
                SimpleNamespace(
                    id=existing_id,
                    appointment_datetime=datetime(2030, 1, 2, 9, 0, tzinfo=timezone.utc),
                    notes='{"durationMinutes": 60}',
                )
            ]

    service = AppointmentService(SimpleNamespace())
    service.repository = FakeRepository()

    with pytest.raises(HTTPException) as exc:
        service._ensure_provider_available(
            doctor_id=doctor_id,
            appointment_datetime=starts_at,
            notes='{"durationMinutes": 30}',
            status_value="scheduled",
        )

    assert exc.value.status_code == status.HTTP_409_CONFLICT


def test_provider_availability_ignores_self_and_cancelled_status() -> None:
    doctor_id = uuid4()
    existing_id = uuid4()

    class FakeRepository:
        calls = 0

        def list_provider_appointments_between(self, **kwargs):
            self.calls += 1
            return [
                SimpleNamespace(
                    id=existing_id,
                    appointment_datetime=datetime(2030, 1, 2, 9, 0, tzinfo=timezone.utc),
                    notes='{"durationMinutes": 60}',
                )
            ]

    repository = FakeRepository()
    service = AppointmentService(SimpleNamespace())
    service.repository = repository

    service._ensure_provider_available(
        doctor_id=doctor_id,
        appointment_datetime=datetime(2030, 1, 2, 9, 30, tzinfo=timezone.utc),
        notes='{"durationMinutes": 30}',
        status_value="scheduled",
        appointment_id=existing_id,
    )
    service._ensure_provider_available(
        doctor_id=doctor_id,
        appointment_datetime=datetime(2030, 1, 2, 9, 30, tzinfo=timezone.utc),
        notes='{"durationMinutes": 30}',
        status_value="cancelled",
    )

    assert repository.calls == 1
