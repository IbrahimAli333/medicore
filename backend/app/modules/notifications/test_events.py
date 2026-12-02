from types import SimpleNamespace
from uuid import uuid4

import pytest

from app.modules.notifications import events


def test_visit_check_in_fallback_does_not_render_raw_uuid(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    emitted: list[dict[str, object]] = []

    class FakeNotificationService:
        def __init__(self, _db) -> None:
            pass

        def safe_emit_activity(self, **kwargs) -> None:
            emitted.append(kwargs)

        def safe_emit_notification(self, **kwargs) -> None:
            emitted.append(kwargs)

    monkeypatch.setattr(events, "NotificationService", FakeNotificationService)
    visit_id = uuid4()
    visit = SimpleNamespace(
        id=visit_id,
        patient_id=uuid4(),
        department_id=uuid4(),
        attending_doctor_id=uuid4(),
        status="checked_in",
    )

    events.record_patient_check_in(object(), visit=visit, actor_id=uuid4())

    assert len(emitted) == 2
    rendered_text = " ".join(
        str(value)
        for payload in emitted
        for field in ("description_i18n", "message_i18n")
        for value in (payload.get(field) or {}).values()
    )
    assert str(visit_id) not in rendered_text
    assert "Encounter checked in." in rendered_text


def test_claim_update_renders_status_value_not_enum_name(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from app.modules.insurance.schemas import ClaimStatus

    emitted: list[dict[str, object]] = []

    class FakeNotificationService:
        def __init__(self, _db) -> None:
            pass

        def safe_emit_activity(self, **kwargs) -> None:
            emitted.append(kwargs)

        def safe_emit_notification(self, **kwargs) -> None:
            emitted.append(kwargs)

    monkeypatch.setattr(events, "NotificationService", FakeNotificationService)
    claim = SimpleNamespace(
        id=uuid4(),
        patient_id=uuid4(),
        claim_number="CLM-TEST-1",
        status=ClaimStatus.approved,
    )

    events.record_claim_update(object(), claim=claim, actor_id=uuid4(), action="status_updated")

    rendered_text = " ".join(
        str(value)
        for payload in emitted
        for field in ("description_i18n", "message_i18n")
        for value in (payload.get(field) or {}).values()
    )
    assert "ClaimStatus" not in rendered_text
    assert "Claim CLM-TEST-1 status is approved." in rendered_text
    assert all(payload["metadata_json"]["status"] == "approved" for payload in emitted)
    assert all(type(payload["metadata_json"]["status"]) is str for payload in emitted)


def _capture_emitted(monkeypatch: pytest.MonkeyPatch) -> list[dict[str, object]]:
    emitted: list[dict[str, object]] = []

    class FakeNotificationService:
        def __init__(self, _db) -> None:
            pass

        def safe_emit_activity(self, **kwargs) -> None:
            emitted.append(kwargs)

        def safe_emit_notification(self, **kwargs) -> None:
            emitted.append(kwargs)

    monkeypatch.setattr(events, "NotificationService", FakeNotificationService)
    return emitted


def _rendered(emitted: list[dict[str, object]], locale: str) -> str:
    return " ".join(
        str((payload.get(field) or {}).get(locale, ""))
        for payload in emitted
        for field in ("title_i18n", "description_i18n", "message_i18n")
    )


def test_claim_update_renders_status_in_each_language(monkeypatch: pytest.MonkeyPatch) -> None:
    from app.modules.insurance.schemas import ClaimStatus

    emitted = _capture_emitted(monkeypatch)
    claim = SimpleNamespace(
        id=uuid4(),
        patient_id=uuid4(),
        claim_number="CLM-TEST-2",
        status=ClaimStatus.approved,
    )

    events.record_claim_update(object(), claim=claim, actor_id=uuid4(), action="status_updated")

    az_text = _rendered(emitted, "az")
    assert "CLM-TEST-2 sorğusunun statusu: təsdiqlənib." in az_text
    assert "Sorğu yeniləndi" in az_text
    assert "approved" not in az_text
    ru_text = _rendered(emitted, "ru")
    assert "одобрено" in ru_text
    assert "approved" not in ru_text


def test_invoice_update_uses_azerbaijani_status_and_letters(monkeypatch: pytest.MonkeyPatch) -> None:
    emitted = _capture_emitted(monkeypatch)
    invoice = SimpleNamespace(
        id=uuid4(),
        patient_id=uuid4(),
        invoice_number="INV-TEST-1",
        status="partially_paid",
    )

    events.record_billing_update(object(), invoice=invoice, actor_id=uuid4(), action="payment_recorded")

    az_text = _rendered(emitted, "az")
    assert "INV-TEST-1 fakturasının statusu: qismən ödənib." in az_text
    assert "partially_paid" not in az_text
    assert "Invoice INV-TEST-1 status is partially paid." in _rendered(emitted, "en")


def test_unknown_status_falls_back_to_raw_value(monkeypatch: pytest.MonkeyPatch) -> None:
    emitted = _capture_emitted(monkeypatch)
    appointment = SimpleNamespace(
        id=uuid4(),
        patient_id=uuid4(),
        department_id=uuid4(),
        doctor_id=uuid4(),
        status="rescheduled_by_phone",
    )

    events.record_appointment_change(object(), appointment=appointment, actor_id=uuid4(), action="updated")

    assert "Görüşün statusu: rescheduled_by_phone." in _rendered(emitted, "az")
