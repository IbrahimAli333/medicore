from pathlib import Path
from types import SimpleNamespace
from uuid import uuid4

import pytest
from pydantic import ValidationError
from sqlalchemy import select

from app.models.enums import UserRole
from app.models.user import User
from app.modules.clinical import service as clinical_service_module
from app.modules.clinical.models import ClinicalNote
from app.modules.clinical.schemas import (
    ClinicalNoteCreate,
    ClinicalNoteType,
    ClinicalOrderAction,
    ClinicalOrderCreate,
    ClinicalOrderType,
    DischargeDisposition,
    DischargeSummaryCreate,
)
from app.modules.clinical.service import ClinicalService
from app.services.access_control import AccessScope, clinical_record_access_predicate


def test_soap_note_requires_structured_content() -> None:
    with pytest.raises(ValidationError):
        ClinicalNoteCreate(
            patient_id=uuid4(),
            note_type=ClinicalNoteType.soap,
            title="SOAP",
        )

    note = ClinicalNoteCreate(
        patient_id=uuid4(),
        note_type=ClinicalNoteType.soap,
        title="SOAP",
        assessment="Improving",
    )

    assert note.assessment == "Improving"


def test_non_soap_note_requires_documentation_content() -> None:
    with pytest.raises(ValidationError):
        ClinicalNoteCreate(
            patient_id=uuid4(),
            note_type=ClinicalNoteType.progress,
            title="Progress",
        )

    note = ClinicalNoteCreate(
        patient_id=uuid4(),
        note_type=ClinicalNoteType.progress,
        title="Progress",
        body="Rounded with patient.",
    )

    assert note.body == "Rounded with patient."


def test_order_and_discharge_payloads_capture_core_workflow_fields() -> None:
    patient_id = uuid4()
    order = ClinicalOrderCreate(
        patient_id=patient_id,
        order_type=ClinicalOrderType.consultation,
        title="Cardiology consult",
        clinical_indication="Chest pain evaluation",
    )
    cancel = ClinicalOrderAction(cancel_reason="Duplicate order")
    discharge = DischargeSummaryCreate(
        patient_id=patient_id,
        disposition=DischargeDisposition.home,
        summary="Stable for discharge.",
        discharge_instructions="Return for chest pain or dyspnea.",
        follow_up_plan="Primary care within 7 days.",
    )

    assert order.order_type == ClinicalOrderType.consultation
    assert cancel.cancel_reason == "Duplicate order"
    assert discharge.disposition == DischargeDisposition.home


def test_limited_clinical_reader_requires_revenue_or_insurance_patient_link(monkeypatch: pytest.MonkeyPatch) -> None:
    patient = SimpleNamespace(id=uuid4())
    user = User(
        id=uuid4(),
        email="finance@example.com",
        full_name="Finance User",
        role=UserRole.finance_staff,
        is_active=True,
    )
    service = ClinicalService(SimpleNamespace(info={}))

    monkeypatch.setattr(
        clinical_service_module,
        "can_access_limited_clinical_patient",
        lambda _db, _user, _patient_id: False,
    )
    assert service._can_read_patient_context(patient, user) is False

    monkeypatch.setattr(
        clinical_service_module,
        "can_access_limited_clinical_patient",
        lambda _db, _user, _patient_id: True,
    )
    assert service._can_read_patient_context(patient, user) is True


def test_limited_clinical_record_predicate_requires_revenue_link() -> None:
    scope = AccessScope(
        user_id=uuid4(),
        role=UserRole.finance_staff,
        staff_profile_id=None,
        department_id=None,
        assigned_modules=frozenset(),
        staff_active=True,
    )

    statement = select(ClinicalNote.id).where(clinical_record_access_predicate(ClinicalNote, scope))
    sql = str(statement.compile(compile_kwargs={"literal_binds": True}))

    assert "billing_invoices" in sql
    assert "clinical_notes.status" in sql


def test_clinical_audit_events_requires_manage_permission() -> None:
    source = Path(__file__).with_name("router.py").read_text()
    audit_events_dependency = source.split("def audit_events", 1)[1].split(") -> list[ClinicalAuditEventRead]", 1)[0]

    assert "Permission.clinical_manage" in audit_events_dependency
    assert "Permission.clinical_view" not in audit_events_dependency
