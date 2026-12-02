from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from app.api.deps import require_permissions
from app.crud.insurance_company import (
    create_insurance_company,
    get_insurance_companies,
    get_insurance_company,
    get_insurance_company_by_name,
    update_insurance_company,
)
from app.db.session import get_db
from app.models.enums import Permission
from app.models.insurance_company import InsuranceCompany
from app.models.user import User
from app.schemas.insurance_company import InsuranceCompanyCreate, InsuranceCompanyRead, InsuranceCompanyUpdate
from app.services.audit import record_audit_log

# DEPRECATED: superseded by /insurance/providers (single payer source of
# truth). Kept temporarily for compatibility; do not add new consumers.
router = APIRouter(prefix="/insurance-companies", tags=["insurance-companies"], deprecated=True)


@router.get("", response_model=list[InsuranceCompanyRead])
def list_insurance_companies(
    skip: int = 0,
    limit: int = 100,
    db: Session = Depends(get_db),
    _: User = Depends(require_permissions(Permission.insurance_view)),
) -> list[InsuranceCompany]:
    return get_insurance_companies(db, skip=skip, limit=limit)


@router.post("", response_model=InsuranceCompanyRead, status_code=status.HTTP_201_CREATED)
def create_company(
    payload: InsuranceCompanyCreate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.insurance_manage)),
) -> InsuranceCompany:
    if get_insurance_company_by_name(db, payload.name):
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Insurance company already exists")

    company = create_insurance_company(db, payload)
    record_audit_log(
        db,
        actor_id=current_user.id,
        action="create_insurance_company",
        entity_type="insurance_company",
        entity_id=company.id,
        request=request,
        details={"name": company.name},
    )
    return company


@router.get("/{company_id}", response_model=InsuranceCompanyRead)
def read_company(
    company_id: UUID,
    db: Session = Depends(get_db),
    _: User = Depends(require_permissions(Permission.insurance_view)),
) -> InsuranceCompany:
    company = get_insurance_company(db, company_id)
    if not company:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Insurance company not found")
    return company


@router.patch("/{company_id}", response_model=InsuranceCompanyRead)
def update_company(
    company_id: UUID,
    payload: InsuranceCompanyUpdate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.insurance_manage)),
) -> InsuranceCompany:
    company = get_insurance_company(db, company_id)
    if not company:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Insurance company not found")

    updated_company = update_insurance_company(db, company, payload)
    record_audit_log(
        db,
        actor_id=current_user.id,
        action="update_insurance_company",
        entity_type="insurance_company",
        entity_id=updated_company.id,
        request=request,
    )
    return updated_company
