from typing import Optional
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request, status
from sqlalchemy.orm import Session

from app.api.deps import require_permissions
from app.db.session import get_db
from app.models.enums import Permission
from app.models.user import User
from app.modules.common.pagination import pagination_params
from app.modules.insurance.schemas import (
    AuthorizationStatus,
    ClaimStatus,
    ClaimStatusUpdate,
    EligibilityStatus,
    EligibilityVerificationRead,
    InsuranceAuditEventRead,
    InsuranceAuthorizationCreate,
    InsuranceAuthorizationRead,
    InsuranceAuthorizationUpdate,
    InsuranceClaimCreate,
    InsuranceClaimRead,
    InsuranceClaimUpdate,
    InsuranceDashboardRead,
    InsuranceProviderCreate,
    InsuranceProviderRead,
    InsuranceProviderUpdate,
    PatientInsurancePolicyCreate,
    PatientInsurancePolicyRead,
    PatientInsurancePolicyUpdate,
    PolicyStatus,
)
from app.modules.insurance.service import InsuranceService

router = APIRouter(prefix="/insurance", tags=["insurance"])


@router.get("/dashboard", response_model=InsuranceDashboardRead)
def insurance_dashboard(
    db: Session = Depends(get_db),
    _: User = Depends(require_permissions(Permission.insurance_view)),
) -> InsuranceDashboardRead:
    return InsuranceService(db).dashboard()


@router.get("/providers", response_model=list[InsuranceProviderRead])
def list_providers(
    pagination: tuple[int, int] = Depends(pagination_params),
    q: Optional[str] = Query(default=None, min_length=1),
    is_active: Optional[bool] = None,
    db: Session = Depends(get_db),
    _: User = Depends(require_permissions(Permission.insurance_view)),
) -> list[InsuranceProviderRead]:
    skip, limit = pagination
    return InsuranceService(db).list_providers(skip=skip, limit=limit, q=q, is_active=is_active)


@router.post("/providers", response_model=InsuranceProviderRead, status_code=status.HTTP_201_CREATED)
def create_provider(
    payload: InsuranceProviderCreate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.insurance_manage)),
):
    return InsuranceService(db).create_provider(payload, current_user.id, request)


@router.get("/providers/{provider_id}", response_model=InsuranceProviderRead)
def read_provider(
    provider_id: UUID,
    db: Session = Depends(get_db),
    _: User = Depends(require_permissions(Permission.insurance_view)),
):
    return InsuranceService(db).get_provider(provider_id)


@router.patch("/providers/{provider_id}", response_model=InsuranceProviderRead)
def update_provider(
    provider_id: UUID,
    payload: InsuranceProviderUpdate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.insurance_manage)),
):
    return InsuranceService(db).update_provider(provider_id, payload, current_user.id, request)


@router.delete("/providers/{provider_id}", response_model=InsuranceProviderRead)
def deactivate_provider(
    provider_id: UUID,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.insurance_manage)),
):
    return InsuranceService(db).deactivate_provider(provider_id, current_user.id, request)


@router.get("/policies", response_model=list[PatientInsurancePolicyRead])
def list_policies(
    pagination: tuple[int, int] = Depends(pagination_params),
    q: Optional[str] = Query(default=None, min_length=1),
    patient_id: Optional[UUID] = None,
    provider_id: Optional[UUID] = None,
    status_filter: Optional[PolicyStatus] = Query(default=None, alias="status"),
    eligibility_status: Optional[EligibilityStatus] = None,
    db: Session = Depends(get_db),
    _: User = Depends(require_permissions(Permission.insurance_view)),
):
    skip, limit = pagination
    return InsuranceService(db).list_policies(
        skip=skip,
        limit=limit,
        q=q,
        patient_id=patient_id,
        provider_id=provider_id,
        status_filter=status_filter.value if status_filter else None,
        eligibility_status=eligibility_status.value if eligibility_status else None,
    )


@router.post("/policies", response_model=PatientInsurancePolicyRead, status_code=status.HTTP_201_CREATED)
def create_policy(
    payload: PatientInsurancePolicyCreate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.insurance_manage)),
):
    return InsuranceService(db).create_policy(payload, current_user.id, request)


@router.get("/policies/{policy_id}", response_model=PatientInsurancePolicyRead)
def read_policy(
    policy_id: UUID,
    db: Session = Depends(get_db),
    _: User = Depends(require_permissions(Permission.insurance_view)),
):
    return InsuranceService(db).get_policy(policy_id)


@router.patch("/policies/{policy_id}", response_model=PatientInsurancePolicyRead)
def update_policy(
    policy_id: UUID,
    payload: PatientInsurancePolicyUpdate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.insurance_manage)),
):
    return InsuranceService(db).update_policy(policy_id, payload, current_user.id, request)


@router.post("/policies/{policy_id}/verify-eligibility", response_model=EligibilityVerificationRead)
def verify_policy_eligibility(
    policy_id: UUID,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.insurance_manage)),
):
    return InsuranceService(db).verify_eligibility(policy_id, current_user.id, request)


@router.get("/authorizations", response_model=list[InsuranceAuthorizationRead])
def list_authorizations(
    pagination: tuple[int, int] = Depends(pagination_params),
    q: Optional[str] = Query(default=None, min_length=1),
    patient_id: Optional[UUID] = None,
    policy_id: Optional[UUID] = None,
    status_filter: Optional[AuthorizationStatus] = Query(default=None, alias="status"),
    db: Session = Depends(get_db),
    _: User = Depends(require_permissions(Permission.insurance_view)),
):
    skip, limit = pagination
    return InsuranceService(db).list_authorizations(
        skip=skip,
        limit=limit,
        q=q,
        patient_id=patient_id,
        policy_id=policy_id,
        status_filter=status_filter.value if status_filter else None,
    )


@router.post("/authorizations", response_model=InsuranceAuthorizationRead, status_code=status.HTTP_201_CREATED)
def create_authorization(
    payload: InsuranceAuthorizationCreate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.insurance_manage)),
):
    return InsuranceService(db).create_authorization(payload, current_user.id, request)


@router.patch("/authorizations/{authorization_id}", response_model=InsuranceAuthorizationRead)
def update_authorization(
    authorization_id: UUID,
    payload: InsuranceAuthorizationUpdate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.insurance_manage)),
):
    return InsuranceService(db).update_authorization(authorization_id, payload, current_user.id, request)


@router.get("/claims", response_model=list[InsuranceClaimRead])
def list_claims(
    pagination: tuple[int, int] = Depends(pagination_params),
    q: Optional[str] = Query(default=None, min_length=1),
    patient_id: Optional[UUID] = None,
    provider_id: Optional[UUID] = None,
    status_filter: Optional[ClaimStatus] = Query(default=None, alias="status"),
    appointment_id: Optional[UUID] = None,
    visit_id: Optional[UUID] = None,
    db: Session = Depends(get_db),
    _: User = Depends(require_permissions(Permission.insurance_view)),
):
    skip, limit = pagination
    return InsuranceService(db).list_claims(
        skip=skip,
        limit=limit,
        q=q,
        patient_id=patient_id,
        provider_id=provider_id,
        status_filter=status_filter.value if status_filter else None,
        appointment_id=appointment_id,
        visit_id=visit_id,
    )


@router.post("/claims", response_model=InsuranceClaimRead, status_code=status.HTTP_201_CREATED)
def create_claim(
    payload: InsuranceClaimCreate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.insurance_manage)),
):
    return InsuranceService(db).create_claim(payload, current_user.id, request)


@router.get("/claims/{claim_id}", response_model=InsuranceClaimRead)
def read_claim(
    claim_id: UUID,
    db: Session = Depends(get_db),
    _: User = Depends(require_permissions(Permission.insurance_view)),
):
    return InsuranceService(db).get_claim(claim_id)


@router.patch("/claims/{claim_id}", response_model=InsuranceClaimRead)
def update_claim(
    claim_id: UUID,
    payload: InsuranceClaimUpdate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.insurance_manage)),
):
    return InsuranceService(db).update_claim(claim_id, payload, current_user.id, request)


@router.post("/claims/{claim_id}/submit", response_model=InsuranceClaimRead)
def submit_claim(
    claim_id: UUID,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.insurance_claim_submit)),
):
    return InsuranceService(db).submit_claim(claim_id, current_user.id, request)


@router.post("/claims/{claim_id}/status", response_model=InsuranceClaimRead)
def update_claim_status(
    claim_id: UUID,
    payload: ClaimStatusUpdate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.insurance_claim_submit)),
):
    return InsuranceService(db).update_claim_status(claim_id, payload, current_user.id, request)


@router.get("/audit-events", response_model=list[InsuranceAuditEventRead])
def list_audit_events(
    pagination: tuple[int, int] = Depends(pagination_params),
    entity_type: Optional[str] = None,
    entity_id: Optional[str] = None,
    patient_id: Optional[UUID] = None,
    claim_id: Optional[UUID] = None,
    policy_id: Optional[UUID] = None,
    db: Session = Depends(get_db),
    _: User = Depends(require_permissions(Permission.insurance_view)),
):
    skip, limit = pagination
    return InsuranceService(db).list_audit_events(
        skip=skip,
        limit=limit,
        entity_type=entity_type,
        entity_id=entity_id,
        patient_id=patient_id,
        claim_id=claim_id,
        policy_id=policy_id,
    )
