from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import Optional
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

import app.db.base  # noqa: F401 - register SQLAlchemy models before script execution.
from app.core.config import settings
from app.core.security import get_password_hash
from app.db.session import tenant_session
from app.models.enums import CareSetting, UserRole
from app.models.hospital import Hospital, UserHospitalMembership
from app.models.user import User
from app.modules.departments.models import Department
from app.modules.inventory.models import InventoryStockLocation
from app.modules.staff.models import StaffModuleAssignment, StaffProfile

TEMPORARY_PASSWORD = "Staff123!"
DEV_ENVIRONMENTS = {"local", "dev", "development", "test", "testing"}
DEFAULT_HOSPITAL_ID = UUID("00000000-0000-0000-0000-000000000001")


@dataclass(frozen=True)
class DepartmentSeed:
    code: str
    name: str
    description: str
    care_setting: CareSetting


@dataclass(frozen=True)
class StaffSeed:
    full_name: str
    email: str
    role: UserRole
    employee_id: str
    department_code: str
    specialization: str
    phone: str
    emergency_contact: str
    hire_date: date


DEPARTMENTS: tuple[DepartmentSeed, ...] = (
    DepartmentSeed("CARD", "Cardiology", "Diagnosis and treatment of cardiovascular disease.", CareSetting.cardiology),
    DepartmentSeed("ER", "Emergency Department", "24/7 urgent care, triage, and trauma response.", CareSetting.emergency),
    DepartmentSeed("OR", "Surgery / Operating Room", "OR scheduling, perioperative care, PACU, and surgical supplies.", CareSetting.operating_room),
    DepartmentSeed("RECP", "Patient Reception", "Front desk registration, intake, and scheduling.", CareSetting.ambulator),
    DepartmentSeed("FIN", "Finance", "Financial operations, reporting, and controls.", CareSetting.billing),
    DepartmentSeed("BILL", "Billing", "Claims, invoices, and patient billing operations.", CareSetting.billing),
    DepartmentSeed("INS", "Insurance Coordination", "Payer coordination, eligibility, and policy support.", CareSetting.billing),
    DepartmentSeed("LAB", "Laboratory", "Clinical pathology, specimens, and diagnostic testing.", CareSetting.laboratory),
    DepartmentSeed("RAD", "Radiology", "Diagnostic imaging operations and reporting support.", CareSetting.radiology),
    DepartmentSeed("PHARM", "Pharmacy", "Medication dispensing, reconciliation, and pharmacy review.", CareSetting.pharmacy),
    DepartmentSeed("INV", "Inventory & Supply Chain", "Medical supplies, purchasing, and stock control.", CareSetting.administration),
    DepartmentSeed("HR", "Human Resources", "Staff onboarding, employment records, and workforce support.", CareSetting.administration),
)

STAFF: tuple[StaffSeed, ...] = (
    StaffSeed(
        full_name="Dr. Leila Karimova",
        email="leila.karimova@medicore.dev",
        role=UserRole.doctor,
        employee_id="EMP-CARD-1001",
        department_code="CARD",
        specialization="Interventional Cardiology",
        phone="+1-555-0101",
        emergency_contact="Tahir Karimov, +1-555-9101",
        hire_date=date(2018, 8, 20),
    ),
    StaffSeed(
        full_name="Dr. Nathan Reed",
        email="nathan.reed@medicore.dev",
        role=UserRole.doctor,
        employee_id="EMP-ER-1002",
        department_code="ER",
        specialization="Emergency Medicine",
        phone="+1-555-0100",
        emergency_contact="Evelyn Reed, +1-555-9100",
        hire_date=date(2017, 4, 12),
    ),
    StaffSeed(
        full_name="Maya Thompson",
        email="maya.thompson@medicore.dev",
        role=UserRole.nurse,
        employee_id="EMP-ER-2001",
        department_code="ER",
        specialization="Emergency Nursing",
        phone="+1-555-0102",
        emergency_contact="Grace Thompson, +1-555-9102",
        hire_date=date(2020, 3, 9),
    ),
    StaffSeed(
        full_name="Dr. Sara Kim",
        email="sara.kim@medicore.dev",
        role=UserRole.doctor,
        employee_id="EMP-OR-13001",
        department_code="OR",
        specialization="General Surgeon",
        phone="+1-555-0114",
        emergency_contact="Min Kim, +1-555-9114",
        hire_date=date(2016, 9, 2),
    ),
    StaffSeed(
        full_name="Dr. Omar Huseynov",
        email="omar.huseynov@medicore.dev",
        role=UserRole.doctor,
        employee_id="EMP-OR-13002",
        department_code="OR",
        specialization="Anesthesiology",
        phone="+1-555-0115",
        emergency_contact="Aysel Huseynova, +1-555-9115",
        hire_date=date(2018, 2, 19),
    ),
    StaffSeed(
        full_name="Leyla Abbasova",
        email="leyla.abbasova@medicore.dev",
        role=UserRole.nurse,
        employee_id="EMP-OR-23001",
        department_code="OR",
        specialization="Operating Room Nurse",
        phone="+1-555-0116",
        emergency_contact="Samir Abbasov, +1-555-9116",
        hire_date=date(2019, 8, 5),
    ),
    StaffSeed(
        full_name="Sofia Martinez",
        email="sofia.martinez@medicore.dev",
        role=UserRole.receptionist,
        employee_id="EMP-RECP-3001",
        department_code="RECP",
        specialization="Patient Registration",
        phone="+1-555-0103",
        emergency_contact="Carlos Martinez, +1-555-9103",
        hire_date=date(2021, 6, 14),
    ),
    StaffSeed(
        full_name="Daniel Brooks",
        email="daniel.brooks@medicore.dev",
        role=UserRole.finance_staff,
        employee_id="EMP-FIN-4001",
        department_code="FIN",
        specialization="Healthcare Financial Operations",
        phone="+1-555-0104",
        emergency_contact="Nora Brooks, +1-555-9104",
        hire_date=date(2019, 11, 4),
    ),
    StaffSeed(
        full_name="Amara Johnson",
        email="amara.johnson@medicore.dev",
        role=UserRole.billing_officer,
        employee_id="EMP-BILL-5001",
        department_code="BILL",
        specialization="Revenue Cycle Billing",
        phone="+1-555-0105",
        emergency_contact="Miles Johnson, +1-555-9105",
        hire_date=date(2022, 2, 7),
    ),
    StaffSeed(
        full_name="Ethan Patel",
        email="ethan.patel@medicore.dev",
        role=UserRole.insurance_officer,
        employee_id="EMP-INS-6001",
        department_code="INS",
        specialization="Insurance Eligibility and Claims Coordination",
        phone="+1-555-0106",
        emergency_contact="Rina Patel, +1-555-9106",
        hire_date=date(2021, 9, 13),
    ),
    StaffSeed(
        full_name="Nadia Ali",
        email="nadia.ali@medicore.dev",
        role=UserRole.lab_technician,
        employee_id="EMP-LAB-7001",
        department_code="LAB",
        specialization="Clinical Laboratory Science",
        phone="+1-555-0107",
        emergency_contact="Omar Ali, +1-555-9107",
        hire_date=date(2020, 12, 1),
    ),
    StaffSeed(
        full_name="Victor Chen",
        email="victor.chen@medicore.dev",
        role=UserRole.radiology_technician,
        employee_id="EMP-RAD-8001",
        department_code="RAD",
        specialization="Diagnostic Radiography",
        phone="+1-555-0108",
        emergency_contact="Mei Chen, +1-555-9108",
        hire_date=date(2019, 5, 28),
    ),
    StaffSeed(
        full_name="Dr. Anar Mammadov",
        email="anar.mammadov@medicore.dev",
        role=UserRole.radiologist,
        employee_id="EMP-RAD-8101",
        department_code="RAD",
        specialization="Diagnostic Radiology",
        phone="+1-555-0112",
        emergency_contact="Leyla Mammadova, +1-555-9112",
        hire_date=date(2016, 4, 11),
    ),
    StaffSeed(
        full_name="Hannah Williams",
        email="hannah.williams@medicore.dev",
        role=UserRole.pharmacist,
        employee_id="EMP-PHARM-9001",
        department_code="PHARM",
        specialization="Clinical Pharmacy",
        phone="+1-555-0109",
        emergency_contact="Peter Williams, +1-555-9109",
        hire_date=date(2017, 10, 16),
    ),
    StaffSeed(
        full_name="Marcus Reed",
        email="marcus.reed@medicore.dev",
        role=UserRole.inventory_manager,
        employee_id="EMP-INV-10001",
        department_code="INV",
        specialization="Medical Inventory Management",
        phone="+1-555-0110",
        emergency_contact="Elena Reed, +1-555-9110",
        hire_date=date(2022, 7, 25),
    ),
    StaffSeed(
        full_name="Olivia Bennett",
        email="olivia.bennett@medicore.dev",
        role=UserRole.hr_staff,
        employee_id="EMP-HR-11001",
        department_code="HR",
        specialization="Healthcare Human Resources",
        phone="+1-555-0111",
        emergency_contact="James Bennett, +1-555-9111",
        hire_date=date(2020, 1, 6),
    ),
    StaffSeed(
        full_name="Aylin Rahimli",
        email="aylin.rahimli@medicore.dev",
        role=UserRole.department_manager,
        employee_id="EMP-CARD-12001",
        department_code="CARD",
        specialization="Department Operations Manager",
        phone="+1-555-0113",
        emergency_contact="Rashad Rahimli, +1-555-9113",
        hire_date=date(2021, 5, 17),
    ),
)

ROLE_MODULE_ASSIGNMENTS: dict[UserRole, tuple[str, ...]] = {
    UserRole.admin: tuple(),
    UserRole.doctor: (
        "patients",
        "appointments",
        "visits",
        "clinical",
        "surgery",
        "departments",
        "laboratory",
        "radiology",
        "pharmacy",
        "inventory",
        "ai",
        "notifications",
        "analytics",
    ),
    UserRole.nurse: (
        "patients",
        "appointments",
        "visits",
        "clinical",
        "surgery",
        "departments",
        "laboratory",
        "radiology",
        "pharmacy",
        "inventory",
        "ai",
        "notifications",
        "analytics",
    ),
    UserRole.receptionist: (
        "patients",
        "appointments",
        "visits",
        "departments",
        "insurance",
        "notifications",
        "analytics",
    ),
    UserRole.finance_staff: ("billing", "insurance", "finance", "clinical", "ai", "notifications", "analytics"),
    UserRole.billing_officer: ("patients", "billing", "insurance", "finance", "clinical", "ai", "notifications", "analytics"),
    UserRole.insurance_officer: ("patients", "billing", "insurance", "clinical", "ai", "notifications", "analytics"),
    UserRole.lab_technician: ("patients", "visits", "clinical", "laboratory", "inventory", "notifications", "analytics"),
    UserRole.radiology_technician: ("patients", "visits", "clinical", "radiology", "inventory", "notifications", "analytics"),
    UserRole.radiologist: ("patients", "visits", "clinical", "radiology", "inventory", "notifications", "analytics"),
    UserRole.pharmacist: ("patients", "visits", "clinical", "pharmacy", "inventory", "notifications", "analytics"),
    UserRole.inventory_manager: ("pharmacy", "inventory", "ai", "notifications", "analytics"),
    UserRole.hr_staff: ("departments", "staff", "notifications", "analytics"),
    UserRole.department_manager: ("patients", "appointments", "visits", "surgery", "departments", "staff", "inventory", "ai", "notifications", "analytics"),
}


def ensure_dev_environment(seed_name: str = "Staff seed") -> None:
    environment = settings.ENVIRONMENT.lower()
    if environment not in DEV_ENVIRONMENTS:
        raise RuntimeError(
            f"{seed_name} is dev-only. Set ENVIRONMENT to one of "
            f"{sorted(DEV_ENVIRONMENTS)} to run it. Current ENVIRONMENT={settings.ENVIRONMENT!r}."
        )


def get_department_by_code(db: Session, code: str) -> Optional[Department]:
    return db.scalar(select(Department).where(Department.code == code.upper()))


def get_user_by_email(db: Session, email: str) -> Optional[User]:
    return db.scalar(select(User).where(User.email == email.lower()))


def get_staff_by_employee_id(db: Session, employee_id: str) -> Optional[StaffProfile]:
    return db.scalar(select(StaffProfile).where(StaffProfile.employee_id == employee_id))


def ensure_default_hospital(db: Session) -> Hospital:
    hospital = db.get(Hospital, DEFAULT_HOSPITAL_ID)
    if hospital is None:
        hospital = Hospital(
            id=DEFAULT_HOSPITAL_ID,
            name="Default Hospital",
            short_name="Default",
            timezone="UTC",
            country="US",
            is_active=True,
        )
        db.add(hospital)
        db.flush()
    return hospital


def ensure_user_hospital_membership(db: Session, user: User) -> None:
    membership = db.scalar(
        select(UserHospitalMembership).where(
            UserHospitalMembership.user_id == user.id,
            UserHospitalMembership.hospital_id == DEFAULT_HOSPITAL_ID,
        )
    )
    if membership is None:
        db.add(
            UserHospitalMembership(
                user_id=user.id,
                hospital_id=DEFAULT_HOSPITAL_ID,
                role=user.role,
                is_active=user.is_active,
                is_default=True,
            )
        )
    else:
        membership.role = user.role
        membership.is_active = user.is_active
        membership.is_default = True


def ensure_departments(db: Session) -> dict[str, Department]:
    departments: dict[str, Department] = {}
    for seed in DEPARTMENTS:
        code = seed.code.upper()
        department = get_department_by_code(db, code)
        if department is None:
            department = Department(
                code=code,
                name=seed.name,
                care_setting=seed.care_setting.value,
                description=seed.description,
                is_active=True,
                is_deleted=False,
            )
            db.add(department)
        else:
            department.name = seed.name
            department.care_setting = seed.care_setting.value
            department.description = seed.description
            department.is_active = True
            department.is_deleted = False
            department.deleted_at = None
            department.deleted_by_id = None
        departments[code] = department

    db.flush()
    return departments


def location_type_for(care_setting: str) -> str:
    return {
        CareSetting.pharmacy.value: "pharmacy",
        CareSetting.laboratory.value: "lab_stock",
        CareSetting.radiology.value: "radiology_stock",
        CareSetting.emergency.value: "emergency_stock",
        CareSetting.operating_room.value: "operating_room",
        CareSetting.icu.value: "ward_stock",
        CareSetting.ward.value: "ward_stock",
    }.get(care_setting, "department_depot")


def ensure_stock_locations(db: Session, departments: dict[str, Department]) -> None:
    central_locations = (
        ("CENTRAL-WH", "Central Warehouse", None, CareSetting.administration.value, "central_warehouse"),
        ("CENTRAL-PHARM", "Central Pharmacy", None, CareSetting.pharmacy.value, "pharmacy"),
    )
    for code, name, department_id, care_setting, location_type in central_locations:
        location = db.scalar(select(InventoryStockLocation).where(InventoryStockLocation.code == code))
        if location is None:
            db.add(
                InventoryStockLocation(
                    code=code,
                    name=name,
                    department_id=department_id,
                    care_setting=care_setting,
                    location_type=location_type,
                    is_active=True,
                )
            )
        else:
            location.name = name
            location.department_id = department_id
            location.care_setting = care_setting
            location.location_type = location_type
            location.is_active = True

    for code, department in departments.items():
        location_code = f"{code}-DEPO"
        location = db.scalar(select(InventoryStockLocation).where(InventoryStockLocation.code == location_code))
        if location is None:
            db.add(
                InventoryStockLocation(
                    code=location_code,
                    name=f"{department.name} Depo",
                    department_id=department.id,
                    care_setting=department.care_setting,
                    location_type=location_type_for(department.care_setting),
                    is_active=True,
                    notes="Department stock depot.",
                )
            )
        else:
            location.name = f"{department.name} Depo"
            location.department_id = department.id
            location.care_setting = department.care_setting
            location.location_type = location_type_for(department.care_setting)
            location.is_active = True


def ensure_staff_member(db: Session, seed: StaffSeed, departments: dict[str, Department]) -> tuple[str, User, StaffProfile]:
    email = seed.email.lower()
    user = get_user_by_email(db, email)
    staff_by_employee_id = get_staff_by_employee_id(db, seed.employee_id)
    action = "updated"

    if user is None and staff_by_employee_id is not None:
        # Keep dev seed reruns stable when a test-login email domain changes.
        user = staff_by_employee_id.user

    if user is None:
        user = User(
            email=email,
            hashed_password=get_password_hash(TEMPORARY_PASSWORD),
            full_name=seed.full_name,
            role=seed.role,
            is_active=True,
        )
        db.add(user)
        db.flush()
        action = "created"
    else:
        user.email = email
        user.full_name = seed.full_name
        user.role = seed.role
        user.is_active = True
    ensure_user_hospital_membership(db, user)

    staff = user.staff_profile

    if staff_by_employee_id and staff_by_employee_id.user_id != user.id:
        raise RuntimeError(
            f"Employee ID {seed.employee_id} already belongs to another user. "
            "Resolve the conflict before rerunning the seed."
        )

    if staff is None:
        staff = staff_by_employee_id

    department = departments[seed.department_code.upper()]

    if staff is None:
        staff = StaffProfile(
            user_id=user.id,
            employee_id=seed.employee_id,
            department_id=department.id,
            care_setting=department.care_setting,
            title=seed.specialization,
            specialization=seed.specialization,
            phone=seed.phone,
            emergency_contact=seed.emergency_contact,
            hire_date=seed.hire_date,
            status="active",
            is_active=True,
        )
        db.add(staff)
    else:
        staff.employee_id = seed.employee_id
        staff.department_id = department.id
        staff.care_setting = department.care_setting
        staff.title = seed.specialization
        staff.specialization = seed.specialization
        staff.phone = seed.phone
        staff.emergency_contact = seed.emergency_contact
        staff.hire_date = seed.hire_date
        staff.status = "active"
        staff.is_active = True

    db.flush()
    ensure_module_assignments(db, staff, seed.role)
    return action, user, staff


def ensure_module_assignments(db: Session, staff: StaffProfile, role: UserRole) -> None:
    module_keys = list(ROLE_MODULE_ASSIGNMENTS.get(role, tuple()))
    department = db.get(Department, staff.department_id) if staff.department_id else None
    if (
        department
        and department.care_setting == CareSetting.emergency.value
        and role in {UserRole.doctor, UserRole.nurse, UserRole.receptionist, UserRole.department_manager}
        and "emergency" not in module_keys
    ):
        module_keys.append("emergency")
    if (
        department
        and department.care_setting == CareSetting.operating_room.value
        and role in {UserRole.doctor, UserRole.nurse, UserRole.department_manager}
        and "surgery" not in module_keys
    ):
        module_keys.append("surgery")
    if not module_keys:
        return
    existing = {
        assignment.module_key: assignment
        for assignment in db.scalars(
            select(StaffModuleAssignment).where(StaffModuleAssignment.staff_profile_id == staff.id)
        )
    }
    for module_key in module_keys:
        assignment = existing.get(module_key)
        if assignment is None:
            db.add(StaffModuleAssignment(staff_profile_id=staff.id, module_key=module_key, is_active=True))
        else:
            assignment.is_active = True


def seed_staff() -> list[tuple[str, str, str]]:
    ensure_dev_environment()
    results: list[tuple[str, str, str]] = []

    with tenant_session(DEFAULT_HOSPITAL_ID) as db:
        try:
            ensure_default_hospital(db)
            departments = ensure_departments(db)
            ensure_stock_locations(db, departments)
            for seed in STAFF:
                action, user, staff = ensure_staff_member(db, seed, departments)
                results.append((action, user.email, staff.employee_id))
            db.commit()
        except IntegrityError as exc:
            db.rollback()
            raise RuntimeError("Seed failed because of a database integrity conflict.") from exc
        except Exception:
            db.rollback()
            raise

    return results


def main() -> None:
    results = seed_staff()
    print(f"Seeded {len(DEPARTMENTS)} departments and {len(results)} staff accounts.")
    print(f"Temporary password for newly created staff accounts: {TEMPORARY_PASSWORD}")
    for action, email, employee_id in results:
        print(f"- {action}: {email} ({employee_id})")


if __name__ == "__main__":
    main()
