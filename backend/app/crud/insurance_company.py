from typing import Optional
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.insurance_company import InsuranceCompany
from app.schemas.insurance_company import InsuranceCompanyCreate, InsuranceCompanyUpdate


def get_insurance_company(db: Session, company_id: UUID) -> Optional[InsuranceCompany]:
    return db.scalar(select(InsuranceCompany).where(InsuranceCompany.id == company_id))


def get_insurance_company_by_name(db: Session, name: str) -> Optional[InsuranceCompany]:
    return db.scalar(select(InsuranceCompany).where(InsuranceCompany.name == name))


def get_insurance_companies(db: Session, skip: int = 0, limit: int = 100) -> list[InsuranceCompany]:
    return list(db.scalars(select(InsuranceCompany).offset(skip).limit(limit)).all())


def create_insurance_company(db: Session, obj_in: InsuranceCompanyCreate) -> InsuranceCompany:
    company = InsuranceCompany(**obj_in.model_dump())
    db.add(company)
    db.flush()
    db.refresh(company)
    return company


def update_insurance_company(
    db: Session,
    company: InsuranceCompany,
    obj_in: InsuranceCompanyUpdate,
) -> InsuranceCompany:
    for field, value in obj_in.model_dump(exclude_unset=True).items():
        setattr(company, field, value)
    db.add(company)
    db.flush()
    db.refresh(company)
    return company
