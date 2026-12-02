from enum import Enum


class UserRole(str, Enum):
    admin = "admin"
    doctor = "doctor"
    nurse = "nurse"
    receptionist = "receptionist"
    finance_staff = "finance_staff"
    billing_officer = "billing_officer"
    insurance_officer = "insurance_officer"
    lab_technician = "lab_technician"
    radiology_technician = "radiology_technician"
    radiologist = "radiologist"
    pharmacist = "pharmacist"
    inventory_manager = "inventory_manager"
    hr_staff = "hr_staff"
    department_manager = "department_manager"


class CareSetting(str, Enum):
    ambulator = "ambulator"
    stasionar = "stasionar"
    emergency = "emergency"
    operating_room = "operating_room"
    icu = "icu"
    ward = "ward"
    pharmacy = "pharmacy"
    laboratory = "laboratory"
    radiology = "radiology"
    dentistry = "dentistry"
    traumatology = "traumatology"
    cardiology = "cardiology"
    billing = "billing"
    administration = "administration"


class Permission(str, Enum):
    patients_view = "patients.view"
    patients_manage = "patients.manage"
    appointments_view = "appointments.view"
    appointments_manage = "appointments.manage"
    visits_view = "visits.view"
    visits_manage = "visits.manage"
    emergency_view = "emergency.view"
    emergency_manage = "emergency.manage"
    surgery_view = "surgery.view"
    surgery_manage = "surgery.manage"
    ai_view = "ai.view"
    ai_use = "ai.use"
    ai_manage = "ai.manage"
    inpatient_view = "inpatient.view"
    inpatient_manage = "inpatient.manage"
    clinical_view = "clinical.view"
    clinical_manage = "clinical.manage"
    clinical_sign = "clinical.sign"
    departments_view = "departments.view"
    departments_manage = "departments.manage"
    staff_view = "staff.view"
    staff_manage = "staff.manage"
    billing_view = "billing.view"
    billing_manage = "billing.manage"
    insurance_view = "insurance.view"
    insurance_manage = "insurance.manage"
    insurance_claim_submit = "insurance.claim_submit"
    finance_view = "finance.view"
    finance_manage = "finance.manage"
    laboratory_view = "laboratory.view"
    laboratory_manage = "laboratory.manage"
    radiology_view = "radiology.view"
    radiology_manage = "radiology.manage"
    pharmacy_view = "pharmacy.view"
    pharmacy_manage = "pharmacy.manage"
    inventory_view = "inventory.view"
    inventory_manage = "inventory.manage"
    notifications_view = "notifications.view"
    notifications_manage = "notifications.manage"
    analytics_view = "analytics.view"
    analytics_manage = "analytics.manage"
    audit_logs_view = "audit_logs.view"
    audit_logs_manage = "audit_logs.manage"
    admin_settings_view = "admin_settings.view"
    admin_settings_manage = "admin_settings.manage"


ALL_PERMISSIONS: frozenset[Permission] = frozenset(Permission)

ROLE_PERMISSIONS: dict[UserRole, frozenset[Permission]] = {
    UserRole.admin: ALL_PERMISSIONS,
    UserRole.doctor: frozenset(
        {
            Permission.patients_view,
            Permission.patients_manage,
            Permission.appointments_view,
            Permission.appointments_manage,
            Permission.visits_view,
            Permission.visits_manage,
            Permission.emergency_view,
            Permission.emergency_manage,
            Permission.surgery_view,
            Permission.surgery_manage,
            Permission.ai_view,
            Permission.ai_use,
            Permission.inpatient_view,
            Permission.inpatient_manage,
            Permission.clinical_view,
            Permission.clinical_manage,
            Permission.clinical_sign,
            Permission.departments_view,
            Permission.staff_view,
            Permission.laboratory_view,
            Permission.radiology_view,
            Permission.pharmacy_view,
            Permission.inventory_view,
            Permission.notifications_view,
            Permission.analytics_view,
        }
    ),
    UserRole.nurse: frozenset(
        {
            Permission.patients_view,
            Permission.patients_manage,
            Permission.appointments_view,
            Permission.appointments_manage,
            Permission.visits_view,
            Permission.visits_manage,
            Permission.emergency_view,
            Permission.emergency_manage,
            Permission.surgery_view,
            Permission.surgery_manage,
            Permission.ai_view,
            Permission.ai_use,
            Permission.inpatient_view,
            Permission.inpatient_manage,
            Permission.clinical_view,
            Permission.clinical_manage,
            Permission.clinical_sign,
            Permission.departments_view,
            Permission.staff_view,
            Permission.laboratory_view,
            Permission.radiology_view,
            Permission.pharmacy_view,
            Permission.inventory_view,
            Permission.notifications_view,
            Permission.analytics_view,
        }
    ),
    UserRole.receptionist: frozenset(
        {
            Permission.patients_view,
            Permission.patients_manage,
            Permission.appointments_view,
            Permission.appointments_manage,
            Permission.visits_view,
            Permission.visits_manage,
            Permission.emergency_view,
            Permission.emergency_manage,
            Permission.inpatient_view,
            Permission.inpatient_manage,
            Permission.departments_view,
            Permission.insurance_view,
            Permission.notifications_view,
            Permission.analytics_view,
        }
    ),
    UserRole.finance_staff: frozenset(
        {
            Permission.billing_view,
            Permission.billing_manage,
            Permission.insurance_view,
            Permission.insurance_manage,
            Permission.finance_view,
            Permission.finance_manage,
            Permission.clinical_view,
            Permission.ai_view,
            Permission.ai_use,
            Permission.notifications_view,
            Permission.analytics_view,
        }
    ),
    UserRole.billing_officer: frozenset(
        {
            Permission.patients_view,
            Permission.billing_view,
            Permission.billing_manage,
            Permission.insurance_view,
            Permission.insurance_claim_submit,
            Permission.finance_view,
            Permission.clinical_view,
            Permission.ai_view,
            Permission.ai_use,
            Permission.notifications_view,
            Permission.analytics_view,
        }
    ),
    UserRole.insurance_officer: frozenset(
        {
            Permission.patients_view,
            Permission.billing_view,
            Permission.insurance_view,
            Permission.insurance_manage,
            Permission.insurance_claim_submit,
            Permission.clinical_view,
            Permission.ai_view,
            Permission.ai_use,
            Permission.notifications_view,
            Permission.analytics_view,
        }
    ),
    UserRole.lab_technician: frozenset(
        {
            Permission.patients_view,
            Permission.visits_view,
            Permission.emergency_view,
            Permission.inpatient_view,
            Permission.clinical_view,
            Permission.laboratory_view,
            Permission.laboratory_manage,
            Permission.inventory_view,
            Permission.notifications_view,
            Permission.analytics_view,
        }
    ),
    UserRole.radiology_technician: frozenset(
        {
            Permission.patients_view,
            Permission.visits_view,
            Permission.emergency_view,
            Permission.inpatient_view,
            Permission.clinical_view,
            Permission.radiology_view,
            Permission.radiology_manage,
            Permission.inventory_view,
            Permission.notifications_view,
            Permission.analytics_view,
        }
    ),
    UserRole.radiologist: frozenset(
        {
            Permission.patients_view,
            Permission.visits_view,
            Permission.emergency_view,
            Permission.inpatient_view,
            Permission.clinical_view,
            Permission.radiology_view,
            Permission.radiology_manage,
            Permission.inventory_view,
            Permission.notifications_view,
            Permission.analytics_view,
        }
    ),
    UserRole.pharmacist: frozenset(
        {
            Permission.patients_view,
            Permission.visits_view,
            Permission.emergency_view,
            Permission.inpatient_view,
            Permission.clinical_view,
            Permission.pharmacy_view,
            Permission.pharmacy_manage,
            Permission.inventory_view,
            Permission.inventory_manage,
            Permission.notifications_view,
            Permission.analytics_view,
        }
    ),
    UserRole.inventory_manager: frozenset(
        {
            Permission.pharmacy_view,
            Permission.inventory_view,
            Permission.inventory_manage,
            Permission.ai_view,
            Permission.ai_use,
            Permission.notifications_view,
            Permission.analytics_view,
        }
    ),
    UserRole.hr_staff: frozenset(
        {
            Permission.departments_view,
            Permission.staff_view,
            Permission.staff_manage,
            Permission.notifications_view,
            Permission.analytics_view,
        }
    ),
    UserRole.department_manager: frozenset(
        {
            Permission.patients_view,
            Permission.appointments_view,
            Permission.visits_view,
            Permission.emergency_view,
            Permission.emergency_manage,
            Permission.surgery_view,
            Permission.surgery_manage,
            Permission.inpatient_view,
            Permission.inpatient_manage,
            Permission.clinical_view,
            Permission.departments_view,
            Permission.staff_view,
            Permission.inventory_view,
            Permission.inventory_manage,
            Permission.ai_view,
            Permission.ai_use,
            Permission.notifications_view,
            Permission.analytics_view,
        }
    ),
}


def get_role_permissions(role: UserRole) -> frozenset[Permission]:
    return ROLE_PERMISSIONS.get(role, frozenset())


def role_has_permission(role: UserRole, permission: Permission) -> bool:
    return permission in get_role_permissions(role)
