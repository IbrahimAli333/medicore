from dataclasses import replace
from uuid import uuid4

from sqlalchemy import select

from app.db import base as _models  # noqa: F401
from app.models.enums import Permission, UserRole
from app.models.patient import Patient
from app.modules.imaging.models import ImagingOrder
from app.modules.laboratory.models import LabOrder
from app.modules.pharmacy.models import MedicationOrder
from app.modules.visits.models import Visit
from app.services.access_control import (
    AccessScope,
    PERMISSION_MODULES,
    module_allowed_in_scope,
    order_patient_predicate,
)


def _doctor_scope() -> AccessScope:
    return AccessScope(
        user_id=uuid4(),
        role=UserRole.doctor,
        staff_profile_id=uuid4(),
        department_id=uuid4(),
        care_setting="cardiology",
        assigned_modules=frozenset(),
        staff_active=True,
    )


def test_order_patient_predicate_compiles_with_joined_patient_and_visit() -> None:
    """Lab, imaging, and pharmacy worklists join patient/visit before scoping."""
    scope = _doctor_scope()

    for model in (LabOrder, ImagingOrder, MedicationOrder):
        statement = (
            select(model)
            .join(Patient, model.patient_id == Patient.id)
            .outerjoin(Visit, model.visit_id == Visit.id)
            .where(order_patient_predicate(model, scope))
        )

        compiled = str(statement.compile(compile_kwargs={"literal_binds": False}))
        assert "EXISTS" in compiled


def test_claim_submit_permission_maps_to_insurance_module() -> None:
    assert PERMISSION_MODULES[Permission.insurance_claim_submit] == "insurance"


def test_specialty_modules_require_matching_department_assignment() -> None:
    emergency_doctor = replace(
        _doctor_scope(),
        care_setting="emergency",
        assigned_modules=frozenset({"emergency", "surgery", "visits"}),
    )
    surgery_doctor = replace(emergency_doctor, care_setting="operating_room")
    cardiology_doctor = replace(emergency_doctor, care_setting="cardiology")

    assert module_allowed_in_scope(emergency_doctor, "emergency") is True
    assert module_allowed_in_scope(emergency_doctor, "surgery") is False
    assert module_allowed_in_scope(surgery_doctor, "surgery") is True
    assert module_allowed_in_scope(surgery_doctor, "emergency") is False
    assert module_allowed_in_scope(cardiology_doctor, "emergency") is False
    assert module_allowed_in_scope(cardiology_doctor, "surgery") is False


def test_legacy_adjacent_assignment_keeps_clinical_module_available() -> None:
    scope = replace(_doctor_scope(), assigned_modules=frozenset({"patients", "visits"}))

    assert module_allowed_in_scope(scope, "clinical") is True
    assert module_allowed_in_scope(scope, "billing") is False
