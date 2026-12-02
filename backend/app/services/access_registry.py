from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
from typing import Any


@dataclass(frozen=True)
class AccessModelRegistry:
    patient: type[Any]
    billing_invoice: type[Any]
    insurance_authorization: type[Any]
    insurance_claim: type[Any]
    patient_insurance_policy: type[Any]
    appointment: type[Any]
    visit: type[Any]
    ed_encounter: type[Any]
    surgical_case: type[Any]
    inpatient_admission: type[Any]
    inpatient_care_team_assignment: type[Any]
    lab_order: type[Any]
    imaging_order: type[Any]
    medication_order: type[Any]
    clinical_note: type[Any]
    clinical_order: type[Any]
    clinical_care_plan: type[Any]
    staff_profile: type[Any]
    staff_patient_assignment: type[Any]


@lru_cache(maxsize=1)
def get_access_model_registry() -> AccessModelRegistry:
    from app.models.patient import Patient
    from app.modules.appointments.models import Appointment
    from app.modules.billing.models import BillingInvoice
    from app.modules.clinical.models import ClinicalCarePlan, ClinicalNote, ClinicalOrder
    from app.modules.emergency.models import EDEncounter
    from app.modules.imaging.models import ImagingOrder
    from app.modules.inpatient.models import InpatientAdmission, InpatientCareTeamAssignment
    from app.modules.insurance.models import InsuranceAuthorization, InsuranceClaim, PatientInsurancePolicy
    from app.modules.laboratory.models import LabOrder
    from app.modules.pharmacy.models import MedicationOrder
    from app.modules.staff.models import StaffPatientAssignment, StaffProfile
    from app.modules.surgery.models import SurgicalCase
    from app.modules.visits.models import Visit

    return AccessModelRegistry(
        patient=Patient,
        billing_invoice=BillingInvoice,
        insurance_authorization=InsuranceAuthorization,
        insurance_claim=InsuranceClaim,
        patient_insurance_policy=PatientInsurancePolicy,
        appointment=Appointment,
        visit=Visit,
        ed_encounter=EDEncounter,
        surgical_case=SurgicalCase,
        inpatient_admission=InpatientAdmission,
        inpatient_care_team_assignment=InpatientCareTeamAssignment,
        lab_order=LabOrder,
        imaging_order=ImagingOrder,
        medication_order=MedicationOrder,
        clinical_note=ClinicalNote,
        clinical_order=ClinicalOrder,
        clinical_care_plan=ClinicalCarePlan,
        staff_profile=StaffProfile,
        staff_patient_assignment=StaffPatientAssignment,
    )
