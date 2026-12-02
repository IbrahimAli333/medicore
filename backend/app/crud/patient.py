from datetime import datetime, timezone
from secrets import token_hex
from typing import Optional
from uuid import UUID

from sqlalchemy import Select, func, or_, select
from sqlalchemy.orm import Session

from app.core.field_crypto import is_masked_value
from app.models.enums import UserRole
from app.models.patient import Patient
from app.models.user import User
from app.schemas.patient import PatientCreate, PatientUpdate
from app.services.access_control import filter_patient_statement, require_active_staff_profile_for_user


class PatientLifecycleError(ValueError):
    pass


def get_patient(
    db: Session,
    patient_id: UUID,
    include_deleted: bool = False,
    *,
    hospital_id: Optional[UUID] = None,
) -> Optional[Patient]:
    statement = select(Patient).where(Patient.id == patient_id)
    if hospital_id:
        statement = statement.where(Patient.hospital_id == hospital_id)
    if not include_deleted:
        statement = statement.where(Patient.is_deleted.is_(False))
    return db.scalar(statement)


def get_patient_by_mrn(
    db: Session,
    medical_record_number: str,
    *,
    hospital_id: Optional[UUID] = None,
) -> Optional[Patient]:
    statement = select(Patient).where(Patient.medical_record_number == medical_record_number)
    if hospital_id:
        statement = statement.where(Patient.hospital_id == hospital_id)
    return db.scalar(statement)


def _patient_list_statement(
    db: Session,
    *,
    q: Optional[str] = None,
    status: Optional[str] = None,
    gender: Optional[str] = None,
    insured: Optional[bool] = None,
    include_deleted: bool = False,
    hospital_id: Optional[UUID] = None,
    current_user: Optional[User] = None,
) -> Select[tuple[Patient]]:
    statement = select(Patient)
    if hospital_id:
        statement = statement.where(Patient.hospital_id == hospital_id)
    if not include_deleted:
        statement = statement.where(Patient.is_deleted.is_(False))
    if status:
        statement = statement.where(Patient.status == status)
    if gender:
        statement = statement.where(Patient.gender == gender)
    if insured is not None:
        if insured:
            statement = statement.where(
                or_(
                    Patient.insurance_provider_id.is_not(None),
                    Patient.insurance_provider_name.is_not(None),
                    Patient.insurance_policy_number.is_not(None),
                )
            )
        else:
            statement = statement.where(
                Patient.insurance_provider_id.is_(None),
                Patient.insurance_provider_name.is_(None),
                Patient.insurance_policy_number.is_(None),
            )
    if q:
        search = f"%{q.strip()}%"
        statement = statement.where(
            or_(
                Patient.medical_record_number.ilike(search),
                Patient.first_name.ilike(search),
                Patient.middle_name.ilike(search),
                Patient.last_name.ilike(search),
                Patient.phone.ilike(search),
                Patient.email.ilike(search),
            )
        )
    if current_user is not None:
        statement = filter_patient_statement(statement, db, current_user)
    return statement


def count_patients(
    db: Session,
    *,
    q: Optional[str] = None,
    status: Optional[str] = None,
    gender: Optional[str] = None,
    insured: Optional[bool] = None,
    include_deleted: bool = False,
    hospital_id: Optional[UUID] = None,
    current_user: Optional[User] = None,
) -> int:
    statement = _patient_list_statement(
        db,
        q=q,
        status=status,
        gender=gender,
        insured=insured,
        include_deleted=include_deleted,
        hospital_id=hospital_id,
        current_user=current_user,
    ).subquery()
    return int(db.scalar(select(func.count()).select_from(statement)) or 0)


def get_patients(
    db: Session,
    skip: int = 0,
    limit: int = 100,
    *,
    q: Optional[str] = None,
    status: Optional[str] = None,
    gender: Optional[str] = None,
    insured: Optional[bool] = None,
    include_deleted: bool = False,
    hospital_id: Optional[UUID] = None,
    current_user: Optional[User] = None,
) -> list[Patient]:
    statement = _patient_list_statement(
        db,
        q=q,
        status=status,
        gender=gender,
        insured=insured,
        include_deleted=include_deleted,
        hospital_id=hospital_id,
        current_user=current_user,
    )
    statement = statement.order_by(Patient.created_at.desc()).offset(skip).limit(limit)
    return list(db.scalars(statement).all())


def generate_mrn(db: Session, *, hospital_id: Optional[UUID] = None) -> str:
    today = datetime.now(timezone.utc).strftime("%Y%m%d")
    for _ in range(20):
        mrn = f"MRN-{today}-{token_hex(3).upper()}"
        if not get_patient_by_mrn(db, mrn, hospital_id=hospital_id):
            return mrn
    raise RuntimeError("Unable to generate unique medical record number")


def _validate_primary_doctor(db: Session, doctor_id: Optional[UUID]) -> None:
    if doctor_id is None:
        return
    require_active_staff_profile_for_user(
        db,
        doctor_id,
        label="Primary doctor",
        roles={UserRole.doctor},
    )


def _validate_insurance_provider(db: Session, provider_id: Optional[UUID], *, hospital_id: UUID) -> Optional[str]:
    """Check the payer belongs to this hospital and is active; return its name."""
    if provider_id is None:
        return None
    from fastapi import HTTPException, status as http_status

    from app.modules.insurance.models import InsuranceProvider

    provider = db.scalar(
        select(InsuranceProvider).where(
            InsuranceProvider.id == provider_id,
            InsuranceProvider.hospital_id == hospital_id,
        )
    )
    if provider is None or not provider.is_active:
        raise HTTPException(
            status_code=http_status.HTTP_404_NOT_FOUND,
            detail="Insurance provider not found",
        )
    return provider.name


def create_patient(
    db: Session,
    obj_in: PatientCreate,
    *,
    hospital_id: UUID,
    created_by_id: Optional[UUID] = None,
) -> Patient:
    create_data = obj_in.model_dump()
    _validate_primary_doctor(db, create_data.get("primary_doctor_id"))
    provider_name = _validate_insurance_provider(db, create_data.get("insurance_provider_id"), hospital_id=hospital_id)
    if provider_name is not None:
        # Keep the legacy display mirror in step with the structured payer link.
        create_data["insurance_provider_name"] = provider_name
    create_data["hospital_id"] = hospital_id
    create_data["medical_record_number"] = create_data.get("medical_record_number") or generate_mrn(
        db,
        hospital_id=hospital_id,
    )
    patient = Patient(**create_data, created_by_id=created_by_id, updated_by_id=created_by_id)
    db.add(patient)
    db.flush()
    db.refresh(patient)
    return patient


def update_patient(db: Session, patient: Patient, obj_in: PatientUpdate, updated_by_id: Optional[UUID] = None) -> Patient:
    if "primary_doctor_id" in obj_in.model_fields_set:
        _validate_primary_doctor(db, obj_in.primary_doctor_id)
    updates = obj_in.model_dump(exclude_unset=True)
    if "insurance_provider_id" in obj_in.model_fields_set:
        provider_name = _validate_insurance_provider(db, obj_in.insurance_provider_id, hospital_id=patient.hospital_id)
        if provider_name is not None:
            updates["insurance_provider_name"] = provider_name
    for field, value in updates.items():
        if field in {"identity_number", "social_guarantee_number"} and is_masked_value(value):
            # Clients that echo the masked display form back are treated as
            # "unchanged" so a save never overwrites the real identifier.
            continue
        setattr(patient, field, value)
    patient.updated_by_id = updated_by_id
    db.add(patient)
    db.flush()
    db.refresh(patient)
    return patient


def soft_delete_patient(db: Session, patient: Patient, deleted_by_id: Optional[UUID] = None) -> Patient:
    return archive_patient(db, patient, archived_by_id=deleted_by_id)


def archive_patient(db: Session, patient: Patient, archived_by_id: Optional[UUID] = None) -> Patient:
    if patient.status == "inactive" and patient.is_deleted:
        raise PatientLifecycleError("Patient is already archived")
    if patient.status != "active" or patient.is_deleted:
        raise PatientLifecycleError("Only active patients can be archived")

    patient.status = "inactive"
    patient.is_deleted = True
    patient.deleted_at = datetime.now(timezone.utc)
    patient.deleted_by_id = archived_by_id
    patient.updated_by_id = archived_by_id
    db.add(patient)
    db.flush()
    db.refresh(patient)
    return patient


def reactivate_patient(db: Session, patient: Patient, reactivated_by_id: Optional[UUID] = None) -> Patient:
    if patient.status == "active" and not patient.is_deleted:
        raise PatientLifecycleError("Patient is already active")
    if patient.status != "inactive":
        raise PatientLifecycleError("Only inactive patients can be reactivated")

    patient.status = "active"
    patient.is_deleted = False
    patient.deleted_at = None
    patient.deleted_by_id = None
    patient.updated_by_id = reactivated_by_id
    db.add(patient)
    db.flush()
    db.refresh(patient)
    return patient
