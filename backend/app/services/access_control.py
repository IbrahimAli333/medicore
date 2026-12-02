from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Optional
from uuid import UUID

from fastapi import HTTPException, Request, status
from sqlalchemy import Select, and_, exists, or_, select
from sqlalchemy.orm import Session

from app.db.session import get_session_membership_active, get_session_membership_role, get_session_tenant
from app.models.enums import Permission, UserRole, role_has_permission
from app.models.hospital import UserHospitalMembership
from app.models.user import User
from app.services.access_registry import get_access_model_registry
from app.services.audit import record_durable_audit_log


MODULE_KEYS = {
    "patients",
    "appointments",
    "visits",
    "emergency",
    "surgery",
    "ai",
    "inpatient",
    "clinical",
    "departments",
    "staff",
    "billing",
    "insurance",
    "finance",
    "laboratory",
    "radiology",
    "pharmacy",
    "inventory",
    "notifications",
    "analytics",
    "audit_logs",
    "admin_settings",
}

PERMISSION_MODULES: dict[Permission, str] = {
    Permission.patients_view: "patients",
    Permission.patients_manage: "patients",
    Permission.appointments_view: "appointments",
    Permission.appointments_manage: "appointments",
    Permission.visits_view: "visits",
    Permission.visits_manage: "visits",
    Permission.emergency_view: "emergency",
    Permission.emergency_manage: "emergency",
    Permission.surgery_view: "surgery",
    Permission.surgery_manage: "surgery",
    Permission.ai_view: "ai",
    Permission.ai_use: "ai",
    Permission.ai_manage: "ai",
    Permission.inpatient_view: "inpatient",
    Permission.inpatient_manage: "inpatient",
    Permission.clinical_view: "clinical",
    Permission.clinical_manage: "clinical",
    Permission.clinical_sign: "clinical",
    Permission.departments_view: "departments",
    Permission.departments_manage: "departments",
    Permission.staff_view: "staff",
    Permission.staff_manage: "staff",
    Permission.billing_view: "billing",
    Permission.billing_manage: "billing",
    Permission.insurance_view: "insurance",
    Permission.insurance_manage: "insurance",
    Permission.insurance_claim_submit: "insurance",
    Permission.finance_view: "finance",
    Permission.finance_manage: "finance",
    Permission.laboratory_view: "laboratory",
    Permission.laboratory_manage: "laboratory",
    Permission.radiology_view: "radiology",
    Permission.radiology_manage: "radiology",
    Permission.pharmacy_view: "pharmacy",
    Permission.pharmacy_manage: "pharmacy",
    Permission.inventory_view: "inventory",
    Permission.inventory_manage: "inventory",
    Permission.notifications_view: "notifications",
    Permission.notifications_manage: "notifications",
    Permission.analytics_view: "analytics",
    Permission.analytics_manage: "analytics",
    Permission.audit_logs_view: "audit_logs",
    Permission.audit_logs_manage: "audit_logs",
    Permission.admin_settings_view: "admin_settings",
    Permission.admin_settings_manage: "admin_settings",
}

BROAD_PATIENT_ROLES = {
    UserRole.admin,
    UserRole.receptionist,
    UserRole.billing_officer,
    UserRole.insurance_officer,
}

BROAD_SCHEDULING_ROLES = {UserRole.admin, UserRole.receptionist}
ANCILLARY_LAB_ROLES = {UserRole.admin, UserRole.lab_technician}
ANCILLARY_RADIOLOGY_ROLES = {UserRole.admin, UserRole.radiology_technician, UserRole.radiologist}
ANCILLARY_PHARMACY_ROLES = {UserRole.admin, UserRole.pharmacist}
REVENUE_ROLES = {UserRole.admin, UserRole.finance_staff, UserRole.billing_officer, UserRole.insurance_officer}
LIMITED_CLINICAL_ROLES = {UserRole.finance_staff, UserRole.billing_officer, UserRole.insurance_officer}
LIMITED_CLINICAL_VISIBLE_STATUSES = {"signed", "amended", "active", "completed"}


@dataclass(frozen=True)
class AccessScope:
    user_id: UUID
    role: UserRole
    staff_profile_id: Optional[UUID]
    department_id: Optional[UUID]
    assigned_modules: frozenset[str]
    staff_active: bool
    care_setting: Optional[str] = None

    @property
    def has_explicit_module_assignments(self) -> bool:
        return bool(self.assigned_modules)


def get_effective_role(db: Session, user: User) -> UserRole:
    role = get_session_membership_role(db)
    if isinstance(role, UserRole):
        return role
    return user.role


def get_user_role_in_active_hospital(db: Session, user_id: UUID) -> Optional[UserRole]:
    hospital_id = get_session_tenant(db)
    if hospital_id is not None:
        return db.scalar(
            select(UserHospitalMembership.role).where(
                UserHospitalMembership.user_id == user_id,
                UserHospitalMembership.hospital_id == hospital_id,
                UserHospitalMembership.is_active.is_(True),
            )
        )
    user = db.get(User, user_id)
    return user.role if user and user.is_active else None


def get_active_staff_profile_for_user(
    db: Session,
    user_id: UUID,
    *,
    roles: Optional[set[UserRole] | frozenset[UserRole]] = None,
) -> Optional[Any]:
    user = db.get(User, user_id)
    if not user or not user.is_active:
        return None

    StaffProfile = get_access_model_registry().staff_profile
    hospital_id = get_session_tenant(db)
    statement = select(StaffProfile).where(
        StaffProfile.user_id == user_id,
        StaffProfile.is_active.is_(True),
        StaffProfile.status == "active",
    )
    if hospital_id is not None:
        statement = statement.join(
            UserHospitalMembership,
            and_(
                UserHospitalMembership.user_id == StaffProfile.user_id,
                UserHospitalMembership.hospital_id == StaffProfile.hospital_id,
            ),
        ).where(
            StaffProfile.hospital_id == hospital_id,
            UserHospitalMembership.is_active.is_(True),
        )
        if roles:
            statement = statement.where(UserHospitalMembership.role.in_(roles))
    elif roles and user.role not in roles:
        return None

    return db.scalar(statement.limit(1))


def require_active_staff_profile_for_user(
    db: Session,
    user_id: UUID,
    *,
    label: str = "Staff member",
    roles: Optional[set[UserRole] | frozenset[UserRole]] = None,
) -> Any:
    staff = get_active_staff_profile_for_user(db, user_id, roles=roles)
    if not staff:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"{label} not found")
    return staff


def get_active_staff_profile(
    db: Session,
    staff_profile_id: UUID,
    *,
    roles: Optional[set[UserRole] | frozenset[UserRole]] = None,
) -> Optional[Any]:
    StaffProfile = get_access_model_registry().staff_profile
    hospital_id = get_session_tenant(db)
    statement = select(StaffProfile).where(
        StaffProfile.id == staff_profile_id,
        StaffProfile.is_active.is_(True),
        StaffProfile.status == "active",
    )
    if hospital_id is not None:
        statement = statement.join(
            UserHospitalMembership,
            and_(
                UserHospitalMembership.user_id == StaffProfile.user_id,
                UserHospitalMembership.hospital_id == StaffProfile.hospital_id,
            ),
        ).where(
            StaffProfile.hospital_id == hospital_id,
            UserHospitalMembership.is_active.is_(True),
        )
        if roles:
            statement = statement.where(UserHospitalMembership.role.in_(roles))
    elif roles:
        statement = statement.join(User, User.id == StaffProfile.user_id).where(User.role.in_(roles), User.is_active.is_(True))

    return db.scalar(statement.limit(1))


def require_active_staff_profile(
    db: Session,
    staff_profile_id: UUID,
    *,
    label: str = "Staff profile",
    roles: Optional[set[UserRole] | frozenset[UserRole]] = None,
) -> Any:
    staff = get_active_staff_profile(db, staff_profile_id, roles=roles)
    if not staff:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"{label} not found")
    return staff


def is_effective_membership_active(db: Session) -> bool:
    is_active = get_session_membership_active(db)
    return is_active is not False


def get_access_scope(db: Session, user: User) -> AccessScope:
    staff: Optional[Any] = user.staff_profile
    role = get_effective_role(db, user)
    assigned_modules = frozenset(
        assignment.module_key
        for assignment in (staff.module_assignments if staff else [])
        if assignment.is_active
    )
    staff_active = role == UserRole.admin or bool(staff and staff.is_active and staff.status == "active")
    return AccessScope(
        user_id=user.id,
        role=role,
        staff_profile_id=staff.id if staff else None,
        department_id=staff.department_id if staff else None,
        care_setting=staff.care_setting if staff else None,
        assigned_modules=assigned_modules,
        staff_active=staff_active,
    )


CLINICAL_ASSIGNMENT_ALIASES = frozenset(
    {
        "patients",
        "visits",
        "billing",
        "insurance",
        "finance",
        "laboratory",
        "radiology",
        "pharmacy",
    }
)

SPECIALTY_MODULE_CARE_SETTINGS = {
    "emergency": "emergency",
    "surgery": "operating_room",
}


def module_allowed_in_scope(scope: AccessScope, module_key: str) -> bool:
    """Apply explicit module and specialty-department scope to a role grant."""
    required_care_setting = SPECIALTY_MODULE_CARE_SETTINGS.get(module_key)
    if required_care_setting and scope.care_setting != required_care_setting:
        return False
    if not scope.has_explicit_module_assignments:
        return True

    assigned = module_key in scope.assigned_modules
    if module_key == "clinical" and not assigned:
        # Existing staff assignments predate the standalone clinical module.
        # Keep the role grant scoped to staff who already have an adjacent
        # clinical/revenue module instead of treating the omission as a deny.
        assigned = bool(scope.assigned_modules & CLINICAL_ASSIGNMENT_ALIASES)
    if not assigned:
        return False

    return True


def log_denied_access(
    db: Session,
    user: Optional[User],
    request: Optional[Request],
    *,
    reason: str,
    entity_type: str = "access_control",
    entity_id: Optional[str | UUID] = None,
    details: Optional[dict[str, object]] = None,
) -> None:
    hospital_id = get_session_tenant(db)
    try:
        record_durable_audit_log(
            actor_id=user.id if user else None,
            hospital_id=hospital_id,
            action="access_denied",
            entity_type=entity_type,
            entity_id=entity_id,
            request=request,
            details={"reason": reason, **(details or {})},
        )
    except Exception:
        return


def deny_access(
    db: Session,
    user: Optional[User],
    request: Optional[Request],
    *,
    reason: str,
    entity_type: str = "access_control",
    entity_id: Optional[str | UUID] = None,
    details: Optional[dict[str, object]] = None,
) -> None:
    log_denied_access(db, user, request, reason=reason, entity_type=entity_type, entity_id=entity_id, details=details)
    raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Insufficient permissions")


def has_permission_in_scope(db: Session, user: User, permission: Permission) -> bool:
    role = get_effective_role(db, user)
    if not is_effective_membership_active(db):
        return False
    if role == UserRole.admin:
        return role_has_permission(role, permission)
    if not role_has_permission(role, permission):
        return False
    scope = get_access_scope(db, user)
    if not scope.staff_active:
        return False
    module_key = PERMISSION_MODULES.get(permission)
    if module_key and not module_allowed_in_scope(scope, module_key):
        return False
    return True


def clinical_patient_predicate(scope: AccessScope):
    models = get_access_model_registry()
    Patient = models.patient
    Appointment = models.appointment
    Visit = models.visit
    EDEncounter = models.ed_encounter
    SurgicalCase = models.surgical_case
    InpatientAdmission = models.inpatient_admission
    InpatientCareTeamAssignment = models.inpatient_care_team_assignment
    StaffPatientAssignment = models.staff_patient_assignment
    predicates = [
        Patient.primary_doctor_id == scope.user_id,
        exists()
        .where(StaffPatientAssignment.patient_id == Patient.id)
        .where(StaffPatientAssignment.staff_profile_id == scope.staff_profile_id)
        .where(StaffPatientAssignment.is_active.is_(True)),
        exists()
        .where(Visit.patient_id == Patient.id)
        .where(or_(Visit.attending_doctor_id == scope.user_id, Visit.assigned_nurse_id == scope.user_id)),
        exists().where(Appointment.patient_id == Patient.id).where(Appointment.doctor_id == scope.user_id),
        exists()
        .where(EDEncounter.patient_id == Patient.id)
        .where(
            or_(
                EDEncounter.assigned_provider_id == scope.user_id,
                EDEncounter.primary_nurse_id == scope.user_id,
                EDEncounter.triage_nurse_id == scope.user_id,
            )
        ),
        exists()
        .where(SurgicalCase.patient_id == Patient.id)
        .where(
            or_(
                SurgicalCase.surgeon_id == scope.user_id,
                SurgicalCase.assistant_surgeon_id == scope.user_id,
                SurgicalCase.anesthesiologist_id == scope.user_id,
                SurgicalCase.scrub_nurse_id == scope.user_id,
                SurgicalCase.circulating_nurse_id == scope.user_id,
                SurgicalCase.or_technician_id == scope.user_id,
            )
        ),
        exists()
        .where(InpatientAdmission.patient_id == Patient.id)
        .where(
            or_(
                InpatientAdmission.attending_physician_id == scope.user_id,
                InpatientAdmission.primary_nurse_id == scope.user_id,
            )
        ),
        exists()
        .where(InpatientAdmission.patient_id == Patient.id)
        .where(InpatientCareTeamAssignment.admission_id == InpatientAdmission.id)
        .where(InpatientCareTeamAssignment.is_active.is_(True))
        .where(
            or_(
                InpatientCareTeamAssignment.staff_profile_id == scope.staff_profile_id,
                InpatientCareTeamAssignment.user_id == scope.user_id,
            )
        ),
    ]
    if scope.department_id:
        predicates.extend(
            [
                exists().where(Visit.patient_id == Patient.id).where(Visit.department_id == scope.department_id),
                exists().where(Appointment.patient_id == Patient.id).where(Appointment.department_id == scope.department_id),
                exists().where(EDEncounter.patient_id == Patient.id).where(EDEncounter.department_id == scope.department_id),
                exists().where(SurgicalCase.patient_id == Patient.id).where(SurgicalCase.department_id == scope.department_id),
                exists().where(InpatientAdmission.patient_id == Patient.id).where(InpatientAdmission.department_id == scope.department_id),
            ]
        )
    return or_(*predicates)


def patient_access_predicate(scope: AccessScope):
    models = get_access_model_registry()
    Patient = models.patient
    LabOrder = models.lab_order
    ImagingOrder = models.imaging_order
    MedicationOrder = models.medication_order
    if scope.role in BROAD_PATIENT_ROLES:
        return None
    if scope.role in {UserRole.doctor, UserRole.nurse}:
        return clinical_patient_predicate(scope)
    if scope.role == UserRole.lab_technician:
        return exists().where(LabOrder.patient_id == Patient.id)
    if scope.role in {UserRole.radiology_technician, UserRole.radiologist}:
        return exists().where(ImagingOrder.patient_id == Patient.id)
    if scope.role == UserRole.pharmacist:
        return exists().where(MedicationOrder.patient_id == Patient.id)
    return Patient.id.is_(None)


def filter_patient_statement(statement: Select, db: Session, user: User) -> Select:
    scope = get_access_scope(db, user)
    predicate = patient_access_predicate(scope)
    if predicate is not None:
        statement = statement.where(predicate)
    return statement


def can_access_patient(db: Session, user: User, patient: Any) -> bool:
    Patient = get_access_model_registry().patient
    if get_access_scope(db, user).role in BROAD_PATIENT_ROLES:
        return True
    statement = filter_patient_statement(select(Patient.id).where(Patient.id == patient.id), db, user)
    return db.scalar(statement) is not None


def appointment_access_predicate(scope: AccessScope):
    models = get_access_model_registry()
    Appointment = models.appointment
    StaffPatientAssignment = models.staff_patient_assignment
    if scope.role in BROAD_SCHEDULING_ROLES:
        return None
    if scope.role in {UserRole.doctor, UserRole.nurse}:
        predicates = [
            Appointment.doctor_id == scope.user_id,
            exists()
            .where(StaffPatientAssignment.patient_id == Appointment.patient_id)
            .where(StaffPatientAssignment.staff_profile_id == scope.staff_profile_id)
            .where(StaffPatientAssignment.is_active.is_(True)),
        ]
        if scope.department_id:
            predicates.append(Appointment.department_id == scope.department_id)
        return or_(*predicates)
    return Appointment.id.is_(None)


def filter_appointment_statement(statement: Select, db: Session, user: User) -> Select:
    predicate = appointment_access_predicate(get_access_scope(db, user))
    if predicate is not None:
        statement = statement.where(predicate)
    return statement


def can_access_appointment(db: Session, user: User, appointment: Any) -> bool:
    Appointment = get_access_model_registry().appointment
    statement = filter_appointment_statement(select(Appointment.id).where(Appointment.id == appointment.id), db, user)
    return db.scalar(statement) is not None


def visit_access_predicate(scope: AccessScope):
    models = get_access_model_registry()
    Visit = models.visit
    LabOrder = models.lab_order
    ImagingOrder = models.imaging_order
    MedicationOrder = models.medication_order
    StaffPatientAssignment = models.staff_patient_assignment
    if scope.role in BROAD_SCHEDULING_ROLES:
        return None
    if scope.role in {UserRole.doctor, UserRole.nurse}:
        predicates = [
            Visit.attending_doctor_id == scope.user_id,
            Visit.assigned_nurse_id == scope.user_id,
            exists()
            .where(StaffPatientAssignment.patient_id == Visit.patient_id)
            .where(StaffPatientAssignment.staff_profile_id == scope.staff_profile_id)
            .where(StaffPatientAssignment.is_active.is_(True)),
        ]
        if scope.department_id:
            predicates.append(Visit.department_id == scope.department_id)
        return or_(*predicates)
    if scope.role == UserRole.lab_technician:
        return exists().where(LabOrder.visit_id == Visit.id)
    if scope.role in {UserRole.radiology_technician, UserRole.radiologist}:
        return exists().where(ImagingOrder.visit_id == Visit.id)
    if scope.role == UserRole.pharmacist:
        return exists().where(MedicationOrder.visit_id == Visit.id)
    return Visit.id.is_(None)


def filter_visit_statement(statement: Select, db: Session, user: User) -> Select:
    predicate = visit_access_predicate(get_access_scope(db, user))
    if predicate is not None:
        statement = statement.where(predicate)
    return statement


def can_access_visit(db: Session, user: User, visit: Any) -> bool:
    Visit = get_access_model_registry().visit
    statement = filter_visit_statement(select(Visit.id).where(Visit.id == visit.id), db, user)
    return db.scalar(statement) is not None


def ed_encounter_access_predicate(scope: AccessScope):
    models = get_access_model_registry()
    EDEncounter = models.ed_encounter
    LabOrder = models.lab_order
    ImagingOrder = models.imaging_order
    MedicationOrder = models.medication_order
    StaffPatientAssignment = models.staff_patient_assignment
    if scope.role == UserRole.admin:
        return None
    if scope.role == UserRole.receptionist:
        if scope.has_explicit_module_assignments and "emergency" in scope.assigned_modules:
            return None
        return EDEncounter.id.is_(None)
    if scope.role in {UserRole.doctor, UserRole.nurse}:
        predicates = [
            EDEncounter.assigned_provider_id == scope.user_id,
            EDEncounter.primary_nurse_id == scope.user_id,
            EDEncounter.triage_nurse_id == scope.user_id,
            exists()
            .where(StaffPatientAssignment.patient_id == EDEncounter.patient_id)
            .where(StaffPatientAssignment.staff_profile_id == scope.staff_profile_id)
            .where(StaffPatientAssignment.is_active.is_(True)),
        ]
        if scope.department_id:
            predicates.append(EDEncounter.department_id == scope.department_id)
        return or_(*predicates)
    if scope.role == UserRole.department_manager:
        if scope.department_id:
            return EDEncounter.department_id == scope.department_id
        return EDEncounter.id.is_(None)
    if scope.role == UserRole.lab_technician:
        return exists().where(LabOrder.patient_id == EDEncounter.patient_id)
    if scope.role in {UserRole.radiology_technician, UserRole.radiologist}:
        return exists().where(ImagingOrder.patient_id == EDEncounter.patient_id)
    if scope.role == UserRole.pharmacist:
        return exists().where(MedicationOrder.patient_id == EDEncounter.patient_id)
    return EDEncounter.id.is_(None)


def filter_ed_encounter_statement(statement: Select, db: Session, user: User) -> Select:
    predicate = ed_encounter_access_predicate(get_access_scope(db, user))
    if predicate is not None:
        statement = statement.where(predicate)
    return statement


def can_access_ed_encounter(db: Session, user: User, encounter: Any) -> bool:
    EDEncounter = get_access_model_registry().ed_encounter
    statement = filter_ed_encounter_statement(select(EDEncounter.id).where(EDEncounter.id == encounter.id), db, user)
    return db.scalar(statement) is not None


def surgical_case_access_predicate(scope: AccessScope):
    models = get_access_model_registry()
    SurgicalCase = models.surgical_case
    StaffPatientAssignment = models.staff_patient_assignment
    if scope.role == UserRole.admin:
        return None
    if scope.role in {UserRole.doctor, UserRole.nurse}:
        predicates = [
            SurgicalCase.surgeon_id == scope.user_id,
            SurgicalCase.assistant_surgeon_id == scope.user_id,
            SurgicalCase.anesthesiologist_id == scope.user_id,
            SurgicalCase.scrub_nurse_id == scope.user_id,
            SurgicalCase.circulating_nurse_id == scope.user_id,
            SurgicalCase.or_technician_id == scope.user_id,
            exists()
            .where(StaffPatientAssignment.patient_id == SurgicalCase.patient_id)
            .where(StaffPatientAssignment.staff_profile_id == scope.staff_profile_id)
            .where(StaffPatientAssignment.is_active.is_(True)),
        ]
        if scope.department_id:
            predicates.append(SurgicalCase.department_id == scope.department_id)
        return or_(*predicates)
    if scope.role == UserRole.department_manager:
        if scope.department_id:
            return SurgicalCase.department_id == scope.department_id
        return SurgicalCase.id.is_(None)
    return SurgicalCase.id.is_(None)


def filter_surgical_case_statement(statement: Select, db: Session, user: User) -> Select:
    predicate = surgical_case_access_predicate(get_access_scope(db, user))
    if predicate is not None:
        statement = statement.where(predicate)
    return statement


def can_access_surgical_case(db: Session, user: User, case: Any) -> bool:
    SurgicalCase = get_access_model_registry().surgical_case
    statement = filter_surgical_case_statement(select(SurgicalCase.id).where(SurgicalCase.id == case.id), db, user)
    return db.scalar(statement) is not None


def order_patient_predicate(model, scope: AccessScope):
    models = get_access_model_registry()
    Patient = models.patient
    Visit = models.visit
    EDEncounter = models.ed_encounter
    SurgicalCase = models.surgical_case
    StaffPatientAssignment = models.staff_patient_assignment

    def scoped_exists(table, *criteria):
        return select(1).select_from(table).where(*criteria).correlate(model).exists()

    if scope.role in {UserRole.doctor, UserRole.nurse}:
        predicates = [
            model.department_id == scope.department_id if scope.department_id else None,
            scoped_exists(
                StaffPatientAssignment,
                StaffPatientAssignment.patient_id == model.patient_id,
                StaffPatientAssignment.staff_profile_id == scope.staff_profile_id,
                StaffPatientAssignment.is_active.is_(True),
            ),
            scoped_exists(
                Patient,
                Patient.id == model.patient_id,
                Patient.primary_doctor_id == scope.user_id,
            ),
            scoped_exists(
                Visit,
                Visit.id == model.visit_id,
                or_(Visit.attending_doctor_id == scope.user_id, Visit.assigned_nurse_id == scope.user_id),
            ),
            scoped_exists(
                EDEncounter,
                EDEncounter.patient_id == model.patient_id,
                or_(
                    EDEncounter.assigned_provider_id == scope.user_id,
                    EDEncounter.primary_nurse_id == scope.user_id,
                    EDEncounter.triage_nurse_id == scope.user_id,
                ),
            ),
            scoped_exists(
                SurgicalCase,
                SurgicalCase.patient_id == model.patient_id,
                or_(
                    SurgicalCase.surgeon_id == scope.user_id,
                    SurgicalCase.assistant_surgeon_id == scope.user_id,
                    SurgicalCase.anesthesiologist_id == scope.user_id,
                    SurgicalCase.scrub_nurse_id == scope.user_id,
                    SurgicalCase.circulating_nurse_id == scope.user_id,
                    SurgicalCase.or_technician_id == scope.user_id,
                ),
            ),
        ]
        return or_(*[predicate for predicate in predicates if predicate is not None])
    return None


def filter_lab_order_statement(statement: Select, db: Session, user: User) -> Select:
    LabOrder = get_access_model_registry().lab_order
    scope = get_access_scope(db, user)
    if scope.role in ANCILLARY_LAB_ROLES:
        return statement
    predicate = order_patient_predicate(LabOrder, scope)
    return statement.where(predicate if predicate is not None else LabOrder.id.is_(None))


def filter_imaging_order_statement(statement: Select, db: Session, user: User) -> Select:
    ImagingOrder = get_access_model_registry().imaging_order
    scope = get_access_scope(db, user)
    if scope.role in ANCILLARY_RADIOLOGY_ROLES:
        return statement
    predicate = order_patient_predicate(ImagingOrder, scope)
    return statement.where(predicate if predicate is not None else ImagingOrder.id.is_(None))


def filter_pharmacy_order_statement(statement: Select, db: Session, user: User) -> Select:
    MedicationOrder = get_access_model_registry().medication_order
    scope = get_access_scope(db, user)
    if scope.role in ANCILLARY_PHARMACY_ROLES:
        return statement
    predicate = order_patient_predicate(MedicationOrder, scope)
    return statement.where(predicate if predicate is not None else MedicationOrder.id.is_(None))


def can_access_lab_order(db: Session, user: User, order: Any) -> bool:
    LabOrder = get_access_model_registry().lab_order
    return db.scalar(filter_lab_order_statement(select(LabOrder.id).where(LabOrder.id == order.id), db, user)) is not None


def can_access_imaging_order(db: Session, user: User, order: Any) -> bool:
    ImagingOrder = get_access_model_registry().imaging_order
    return db.scalar(filter_imaging_order_statement(select(ImagingOrder.id).where(ImagingOrder.id == order.id), db, user)) is not None


def can_access_pharmacy_order(db: Session, user: User, order: Any) -> bool:
    MedicationOrder = get_access_model_registry().medication_order
    statement = filter_pharmacy_order_statement(select(MedicationOrder.id).where(MedicationOrder.id == order.id), db, user)
    return db.scalar(statement) is not None


def inpatient_admission_access_predicate(scope: AccessScope):
    models = get_access_model_registry()
    Patient = models.patient
    InpatientAdmission = models.inpatient_admission
    InpatientCareTeamAssignment = models.inpatient_care_team_assignment
    LabOrder = models.lab_order
    ImagingOrder = models.imaging_order
    MedicationOrder = models.medication_order
    if scope.role in {UserRole.admin, UserRole.receptionist}:
        return None
    if scope.role in {UserRole.doctor, UserRole.nurse}:
        predicates = [
            InpatientAdmission.attending_physician_id == scope.user_id,
            InpatientAdmission.primary_nurse_id == scope.user_id,
            exists()
            .where(InpatientCareTeamAssignment.admission_id == InpatientAdmission.id)
            .where(InpatientCareTeamAssignment.is_active.is_(True))
            .where(
                or_(
                    InpatientCareTeamAssignment.staff_profile_id == scope.staff_profile_id,
                    InpatientCareTeamAssignment.user_id == scope.user_id,
                )
            ),
            # Correlate only the admission: callers such as reception search join
            # Patient into the outer statement, and auto-correlation would then
            # strip every FROM clause from this subquery.
            exists()
            .where(Patient.id == InpatientAdmission.patient_id)
            .where(Patient.primary_doctor_id == scope.user_id)
            .correlate(InpatientAdmission),
        ]
        if scope.department_id:
            predicates.append(InpatientAdmission.department_id == scope.department_id)
        return or_(*predicates)
    if scope.role == UserRole.department_manager:
        if scope.department_id:
            return InpatientAdmission.department_id == scope.department_id
        return InpatientAdmission.id.is_(None)
    if scope.role == UserRole.pharmacist:
        return exists().where(MedicationOrder.admission_id == InpatientAdmission.id)
    if scope.role == UserRole.lab_technician:
        return exists().where(LabOrder.patient_id == InpatientAdmission.patient_id)
    if scope.role in {UserRole.radiology_technician, UserRole.radiologist}:
        return exists().where(ImagingOrder.patient_id == InpatientAdmission.patient_id)
    return InpatientAdmission.id.is_(None)


def filter_inpatient_admission_statement(statement: Select, db: Session, user: User) -> Select:
    predicate = inpatient_admission_access_predicate(get_access_scope(db, user))
    if predicate is not None:
        statement = statement.where(predicate)
    return statement


def can_access_inpatient_admission(db: Session, user: User, admission: Any) -> bool:
    InpatientAdmission = get_access_model_registry().inpatient_admission
    statement = filter_inpatient_admission_statement(
        select(InpatientAdmission.id).where(InpatientAdmission.id == admission.id),
        db,
        user,
    )
    return db.scalar(statement) is not None


def clinical_record_access_predicate(model, scope: AccessScope):
    models = get_access_model_registry()
    Patient = models.patient
    Visit = models.visit
    InpatientAdmission = models.inpatient_admission
    LabOrder = models.lab_order
    ImagingOrder = models.imaging_order
    MedicationOrder = models.medication_order
    if scope.role == UserRole.admin:
        return None
    if scope.role in LIMITED_CLINICAL_ROLES:
        return and_(
            model.status.in_(LIMITED_CLINICAL_VISIBLE_STATUSES),
            limited_clinical_patient_predicate(model.patient_id, scope),
        )
    if scope.role in {UserRole.doctor, UserRole.nurse, UserRole.department_manager}:
        predicates = [
            exists()
            .where(Patient.id == model.patient_id)
            .where(clinical_patient_predicate(scope)),
        ]
        if hasattr(model, "admission_id"):
            predicates.append(
                exists()
                .where(InpatientAdmission.id == model.admission_id)
                .where(inpatient_admission_access_predicate(scope))
            )
        if hasattr(model, "visit_id"):
            predicates.append(
                exists()
                .where(Visit.id == model.visit_id)
                .where(visit_access_predicate(scope))
            )
        return or_(*predicates)
    if scope.role == UserRole.lab_technician:
        return exists().where(LabOrder.patient_id == model.patient_id)
    if scope.role in {UserRole.radiology_technician, UserRole.radiologist}:
        return exists().where(ImagingOrder.patient_id == model.patient_id)
    if scope.role == UserRole.pharmacist:
        return exists().where(MedicationOrder.patient_id == model.patient_id)
    return model.id.is_(None)


def limited_clinical_patient_predicate(patient_id_column, scope: AccessScope):
    models = get_access_model_registry()
    BillingInvoice = models.billing_invoice
    InsuranceAuthorization = models.insurance_authorization
    InsuranceClaim = models.insurance_claim
    PatientInsurancePolicy = models.patient_insurance_policy

    predicates = []
    if scope.role in {UserRole.finance_staff, UserRole.billing_officer}:
        predicates.append(exists().where(BillingInvoice.patient_id == patient_id_column))
    if scope.role in {UserRole.billing_officer, UserRole.insurance_officer}:
        predicates.extend(
            [
                exists().where(InsuranceClaim.patient_id == patient_id_column),
                exists().where(InsuranceAuthorization.patient_id == patient_id_column),
                exists().where(PatientInsurancePolicy.patient_id == patient_id_column),
            ]
        )
    return or_(*predicates) if predicates else patient_id_column.is_(None)


def can_access_limited_clinical_patient(db: Session, user: User, patient_id: UUID) -> bool:
    Patient = get_access_model_registry().patient
    scope = get_access_scope(db, user)
    if scope.role not in LIMITED_CLINICAL_ROLES:
        return False
    statement = select(Patient.id).where(
        Patient.id == patient_id,
        limited_clinical_patient_predicate(Patient.id, scope),
    )
    return db.scalar(statement) is not None


def filter_clinical_note_statement(statement: Select, db: Session, user: User) -> Select:
    ClinicalNote = get_access_model_registry().clinical_note
    predicate = clinical_record_access_predicate(ClinicalNote, get_access_scope(db, user))
    if predicate is not None:
        statement = statement.where(predicate)
    return statement


def filter_clinical_order_statement(statement: Select, db: Session, user: User) -> Select:
    ClinicalOrder = get_access_model_registry().clinical_order
    predicate = clinical_record_access_predicate(ClinicalOrder, get_access_scope(db, user))
    if predicate is not None:
        statement = statement.where(predicate)
    return statement


def filter_clinical_care_plan_statement(statement: Select, db: Session, user: User, model: Any | None = None) -> Select:
    if model is None:
        model = get_access_model_registry().clinical_care_plan
    predicate = clinical_record_access_predicate(model, get_access_scope(db, user))
    if predicate is not None:
        statement = statement.where(predicate)
    return statement
