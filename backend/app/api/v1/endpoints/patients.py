from uuid import UUID
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_hospital, require_permissions
from app.crud.patient import (
    PatientLifecycleError,
    archive_patient,
    count_patients,
    create_patient,
    get_patient,
    get_patient_by_mrn,
    get_patients,
    reactivate_patient,
    soft_delete_patient,
    update_patient,
)
from app.db.session import get_db
from app.models.enums import Permission
from app.models.hospital import Hospital
from app.models.patient import Patient
from app.models.user import User
from app.modules.common.pagination import Page, build_page, page_pagination_params, PageParams
from app.schemas.patient import PatientCreate, PatientIdentifiersReveal, PatientRead, PatientUpdate
from app.services.access_control import can_access_patient, deny_access, has_permission_in_scope
from app.services.audit import record_audit_log
from app.modules.notifications.events import record_patient_registered

router = APIRouter(prefix="/patients", tags=["patients"])


@router.get("", response_model=Page[PatientRead])
def list_patients(
    pagination: PageParams = Depends(page_pagination_params),
    q: Optional[str] = Query(default=None, min_length=1),
    status_filter: Optional[str] = Query(default=None, alias="status"),
    gender: Optional[str] = None,
    insured: Optional[bool] = None,
    include_archived: bool = Query(default=False),
    db: Session = Depends(get_db),
    current_hospital: Hospital = Depends(get_current_hospital),
    current_user: User = Depends(require_permissions(Permission.patients_view)),
) -> Page[PatientRead]:
    if include_archived and not has_permission_in_scope(db, current_user, Permission.patients_manage):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Insufficient permissions")

    patients = get_patients(
        db,
        skip=pagination.skip,
        limit=pagination.limit,
        q=q,
        status=status_filter,
        gender=gender,
        insured=insured,
        include_deleted=include_archived,
        hospital_id=current_hospital.id,
        current_user=current_user,
    )
    total = count_patients(
        db,
        q=q,
        status=status_filter,
        gender=gender,
        insured=insured,
        include_deleted=include_archived,
        hospital_id=current_hospital.id,
        current_user=current_user,
    )
    return build_page(patients, total=total, params=pagination)


@router.post("", response_model=PatientRead, status_code=status.HTTP_201_CREATED)
def create_patient_record(
    payload: PatientCreate,
    request: Request,
    db: Session = Depends(get_db),
    current_hospital: Hospital = Depends(get_current_hospital),
    current_user: User = Depends(require_permissions(Permission.patients_manage)),
) -> Patient:
    if payload.medical_record_number and get_patient_by_mrn(
        db,
        payload.medical_record_number,
        hospital_id=current_hospital.id,
    ):
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Medical record number already exists")

    patient = create_patient(db, payload, hospital_id=current_hospital.id, created_by_id=current_user.id)
    record_audit_log(
        db,
        actor_id=current_user.id,
        action="create_patient",
        entity_type="patient",
        entity_id=patient.id,
        request=request,
        details={"medical_record_number": patient.medical_record_number},
    )
    record_patient_registered(db, patient=patient, actor_id=current_user.id)
    return patient


@router.get("/{patient_id}", response_model=PatientRead)
def read_patient(
    patient_id: UUID,
    request: Request,
    db: Session = Depends(get_db),
    current_hospital: Hospital = Depends(get_current_hospital),
    current_user: User = Depends(require_permissions(Permission.patients_view)),
) -> Patient:
    patient = get_patient(db, patient_id, hospital_id=current_hospital.id)
    if not patient:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Patient not found")
    if not can_access_patient(db, current_user, patient):
        deny_access(
            db,
            current_user,
            request,
            reason="patient_scope_denied",
            entity_type="patient",
            entity_id=patient.id,
        )
    return patient


@router.get("/{patient_id}/identifiers", response_model=PatientIdentifiersReveal)
def reveal_patient_identifiers(
    patient_id: UUID,
    request: Request,
    db: Session = Depends(get_db),
    current_hospital: Hospital = Depends(get_current_hospital),
    current_user: User = Depends(require_permissions(Permission.patients_manage)),
) -> PatientIdentifiersReveal:
    """Return the unmasked national identifiers; every call is audited."""
    patient = get_patient(db, patient_id, hospital_id=current_hospital.id)
    if not patient:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Patient not found")
    if not can_access_patient(db, current_user, patient):
        deny_access(
            db,
            current_user,
            request,
            reason="patient_scope_denied",
            entity_type="patient",
            entity_id=patient.id,
        )
    record_audit_log(
        db,
        actor_id=current_user.id,
        action="reveal_patient_identifiers",
        entity_type="patient",
        entity_id=patient.id,
        request=request,
        # Field names only — identifier values must never enter audit payloads.
        details={"fields": ["identity_number", "social_guarantee_number"]},
    )
    return PatientIdentifiersReveal.model_validate(patient)


@router.patch("/{patient_id}", response_model=PatientRead)
def update_patient_record(
    patient_id: UUID,
    payload: PatientUpdate,
    request: Request,
    db: Session = Depends(get_db),
    current_hospital: Hospital = Depends(get_current_hospital),
    current_user: User = Depends(require_permissions(Permission.patients_manage)),
) -> Patient:
    patient = get_patient(db, patient_id, hospital_id=current_hospital.id)
    if not patient:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Patient not found")
    if not can_access_patient(db, current_user, patient):
        deny_access(
            db,
            current_user,
            request,
            reason="patient_scope_denied",
            entity_type="patient",
            entity_id=patient.id,
        )

    updated_patient = update_patient(db, patient, payload, updated_by_id=current_user.id)
    record_audit_log(
        db,
        actor_id=current_user.id,
        action="update_patient",
        entity_type="patient",
        entity_id=updated_patient.id,
        request=request,
    )
    return updated_patient


def _get_lifecycle_patient(
    db: Session,
    patient_id: UUID,
    *,
    current_hospital: Hospital,
    current_user: User,
    request: Request,
) -> Patient:
    patient = get_patient(db, patient_id, include_deleted=True, hospital_id=current_hospital.id)
    if not patient:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Patient not found")
    if not can_access_patient(db, current_user, patient):
        deny_access(
            db,
            current_user,
            request,
            reason="patient_scope_denied",
            entity_type="patient",
            entity_id=patient.id,
        )
    return patient


@router.post("/{patient_id}/archive", response_model=PatientRead)
def archive_patient_record(
    patient_id: UUID,
    request: Request,
    db: Session = Depends(get_db),
    current_hospital: Hospital = Depends(get_current_hospital),
    current_user: User = Depends(require_permissions(Permission.patients_manage)),
) -> Patient:
    patient = _get_lifecycle_patient(
        db,
        patient_id,
        current_hospital=current_hospital,
        current_user=current_user,
        request=request,
    )
    try:
        archived_patient = archive_patient(db, patient, archived_by_id=current_user.id)
    except PatientLifecycleError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc
    record_audit_log(
        db,
        actor_id=current_user.id,
        action="archive_patient",
        entity_type="patient",
        entity_id=archived_patient.id,
        request=request,
        details={"medical_record_number": archived_patient.medical_record_number},
    )
    return archived_patient


@router.post("/{patient_id}/reactivate", response_model=PatientRead)
def reactivate_patient_record(
    patient_id: UUID,
    request: Request,
    db: Session = Depends(get_db),
    current_hospital: Hospital = Depends(get_current_hospital),
    current_user: User = Depends(require_permissions(Permission.patients_manage)),
) -> Patient:
    patient = _get_lifecycle_patient(
        db,
        patient_id,
        current_hospital=current_hospital,
        current_user=current_user,
        request=request,
    )
    try:
        reactivated_patient = reactivate_patient(db, patient, reactivated_by_id=current_user.id)
    except PatientLifecycleError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc
    record_audit_log(
        db,
        actor_id=current_user.id,
        action="reactivate_patient",
        entity_type="patient",
        entity_id=reactivated_patient.id,
        request=request,
        details={"medical_record_number": reactivated_patient.medical_record_number},
    )
    return reactivated_patient


@router.delete("/{patient_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_patient_record(
    patient_id: UUID,
    request: Request,
    db: Session = Depends(get_db),
    current_hospital: Hospital = Depends(get_current_hospital),
    current_user: User = Depends(require_permissions(Permission.patients_manage)),
) -> Response:
    patient = _get_lifecycle_patient(
        db,
        patient_id,
        current_hospital=current_hospital,
        current_user=current_user,
        request=request,
    )

    try:
        deleted_patient = soft_delete_patient(db, patient, deleted_by_id=current_user.id)
    except PatientLifecycleError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc
    record_audit_log(
        db,
        actor_id=current_user.id,
        action="delete_patient",
        entity_type="patient",
        entity_id=deleted_patient.id,
        request=request,
        details={"medical_record_number": deleted_patient.medical_record_number},
    )
    return Response(status_code=status.HTTP_204_NO_CONTENT)
