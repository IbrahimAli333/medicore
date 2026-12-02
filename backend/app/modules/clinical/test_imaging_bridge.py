from __future__ import annotations

from datetime import datetime, timezone
from types import SimpleNamespace
from uuid import UUID, uuid4

import pytest
from fastapi import HTTPException, status
from pydantic import ValidationError

from app.models.enums import UserRole
from app.models.patient import Patient
from app.models.user import User
from app.modules.clinical import service as clinical_service_module
from app.modules.clinical.models import ClinicalOrder
from app.modules.clinical.schemas import ClinicalOrderCreate, ClinicalOrderType
from app.modules.clinical.service import ClinicalService
from app.modules.departments.models import Department
from app.modules.imaging.models import ImagingOrder
from app.modules.imaging.service import ImagingService
from app.modules.visits.models import Visit


class FakeDb:
    def __init__(self, objects: dict[tuple[type[object], UUID], object]) -> None:
        self.objects = objects
        self.added: list[object] = []
        self.commits = 0
        self.flushes = 0
        self.refreshed: list[object] = []
        self.info: dict[str, object] = {}

    def get(self, model: type[object], object_id: UUID):
        return self.objects.get((model, object_id))

    def add(self, obj: object) -> None:
        self.added.append(obj)

    def flush(self) -> None:
        self.flushes += 1
        now = datetime.now(timezone.utc)
        for obj in self.added:
            if getattr(obj, "id", None) is None:
                setattr(obj, "id", uuid4())
            for field in ("created_at", "updated_at", "ordered_at"):
                if hasattr(obj, field) and getattr(obj, field, None) is None:
                    setattr(obj, field, now)

    def commit(self) -> None:
        self.commits += 1

    def refresh(self, obj: object) -> None:
        self.refreshed.append(obj)


def _clinical_service(
    monkeypatch: pytest.MonkeyPatch,
    *,
    current_user_id: UUID,
    attending_doctor_id: UUID | None,
    with_visit: bool = True,
) -> tuple[ClinicalService, User, UUID, UUID | None]:
    patient_id = uuid4()
    visit_id = uuid4() if with_visit else None
    department_id = uuid4()
    current_user = User(
        id=current_user_id,
        email=f"doctor-{current_user_id}@example.com",
        full_name="Ordering Doctor",
        role=UserRole.doctor,
        is_active=True,
    )
    patient = SimpleNamespace(id=patient_id, is_deleted=False)
    visit = SimpleNamespace(
        id=visit_id,
        patient_id=patient_id,
        attending_doctor_id=attending_doctor_id,
        department_id=department_id,
    )
    department = SimpleNamespace(id=department_id)
    objects: dict[tuple[type[object], UUID], object] = {
        (Patient, patient_id): patient,
        (User, current_user_id): current_user,
        (Department, department_id): department,
    }
    if visit_id:
        objects[(Visit, visit_id)] = visit
    if attending_doctor_id:
        objects[(User, attending_doctor_id)] = User(
            id=attending_doctor_id,
            email=f"attending-{attending_doctor_id}@example.com",
            full_name="Attending Doctor",
            role=UserRole.doctor,
            is_active=True,
        )
    db = FakeDb(objects)
    service = ClinicalService(db)  # type: ignore[arg-type]
    service.repository.get_order = lambda _order_id: None  # type: ignore[method-assign]

    monkeypatch.setattr(ClinicalService, "_generate_order_number", lambda _self: "CO-TEST")
    monkeypatch.setattr(ImagingService, "_generate_order_number", lambda _self: "IMG-TEST")
    monkeypatch.setattr(ClinicalService, "_ensure_patient_scope", lambda *args, **kwargs: None)
    monkeypatch.setattr(ClinicalService, "_validate_department", lambda *args, **kwargs: None)
    monkeypatch.setattr(ClinicalService, "_validate_user", lambda *args, **kwargs: None)
    monkeypatch.setattr(ClinicalService, "_validate_staff_profile", lambda *args, **kwargs: None)
    monkeypatch.setattr(ImagingService, "_validate_user", lambda *args, **kwargs: None)
    monkeypatch.setattr(ImagingService, "_validate_department", lambda *args, **kwargs: None)
    monkeypatch.setattr(
        ImagingService,
        "_validate_modality",
        lambda _self, _code: SimpleNamespace(id=uuid4(), code="CT", name="CT"),
    )
    monkeypatch.setattr(ImagingService, "record_order_created_audit", lambda *args, **kwargs: None)
    monkeypatch.setattr(ClinicalService, "_audit", lambda *args, **kwargs: None)
    monkeypatch.setattr(clinical_service_module, "record_clinical_new_order", lambda *args, **kwargs: None)

    return service, current_user, patient_id, visit_id


def _imaging_payload(patient_id: UUID, visit_id: UUID | None = None) -> ClinicalOrderCreate:
    return ClinicalOrderCreate(
        patient_id=patient_id,
        visit_id=visit_id,
        order_type=ClinicalOrderType.imaging,
        title="CT head",
        imaging_order={
            "modality": "CT",
            "priority": "urgent",
            "body_part": "Head",
            "study_description": "CT head without contrast",
            "clinical_indication": "Acute head trauma",
        },
    )


def test_creating_imaging_clinical_order_creates_and_links_imaging_order(monkeypatch: pytest.MonkeyPatch) -> None:
    current_user_id = uuid4()
    attending_doctor_id = uuid4()
    service, current_user, patient_id, visit_id = _clinical_service(
        monkeypatch,
        current_user_id=current_user_id,
        attending_doctor_id=attending_doctor_id,
    )

    created = service.create_order(_imaging_payload(patient_id, visit_id), current_user, request=None)  # type: ignore[arg-type]

    imaging_order = next(obj for obj in service.db.added if isinstance(obj, ImagingOrder))  # type: ignore[attr-defined]
    clinical_order = next(obj for obj in service.db.added if isinstance(obj, ClinicalOrder))  # type: ignore[attr-defined]
    assert created.linked_imaging_order_id == imaging_order.id
    assert clinical_order.linked_imaging_order_id == imaging_order.id
    assert imaging_order.patient_id == patient_id
    assert imaging_order.visit_id == visit_id
    assert imaging_order.ordering_provider_id == attending_doctor_id
    assert imaging_order.modality_code == "CT"
    assert imaging_order.body_part == "Head"
    assert imaging_order.study_description == "CT head without contrast"
    assert imaging_order.clinical_indication == "Acute head trauma"
    assert service.db.commits == 1  # type: ignore[attr-defined]


def test_imaging_clinical_order_requires_typed_imaging_details() -> None:
    with pytest.raises(ValidationError, match="Imaging orders require imaging_order details"):
        ClinicalOrderCreate(
            patient_id=uuid4(),
            order_type=ClinicalOrderType.imaging,
            title="Generic imaging order",
        )

    with pytest.raises(ValidationError):
        ClinicalOrderCreate(
            patient_id=uuid4(),
            order_type=ClinicalOrderType.imaging,
            title="CT head",
            imaging_order={
                "modality": "CT",
                "priority": "urgent",
                "study_description": "CT head without contrast",
                "clinical_indication": "Acute head trauma",
            },
        )


def test_imaging_ordering_provider_falls_back_to_current_user_without_visit_attending(monkeypatch: pytest.MonkeyPatch) -> None:
    current_user_id = uuid4()
    service, current_user, patient_id, visit_id = _clinical_service(
        monkeypatch,
        current_user_id=current_user_id,
        attending_doctor_id=None,
    )

    service.create_order(_imaging_payload(patient_id, visit_id), current_user, request=None)  # type: ignore[arg-type]

    imaging_order = next(obj for obj in service.db.added if isinstance(obj, ImagingOrder))  # type: ignore[attr-defined]
    assert imaging_order.ordering_provider_id == current_user_id


def test_imaging_validation_failure_does_not_add_or_commit_clinical_order(monkeypatch: pytest.MonkeyPatch) -> None:
    current_user_id = uuid4()
    service, current_user, patient_id, visit_id = _clinical_service(
        monkeypatch,
        current_user_id=current_user_id,
        attending_doctor_id=None,
    )

    def missing_modality(*_args, **_kwargs):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Imaging modality not found")

    monkeypatch.setattr(ImagingService, "_validate_modality", missing_modality)

    with pytest.raises(HTTPException) as exc:
        service.create_order(_imaging_payload(patient_id, visit_id), current_user, request=None)  # type: ignore[arg-type]

    assert exc.value.status_code == status.HTTP_404_NOT_FOUND
    assert service.db.added == []  # type: ignore[attr-defined]
    assert service.db.commits == 0  # type: ignore[attr-defined]
