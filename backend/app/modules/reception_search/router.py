from __future__ import annotations

from datetime import date
from typing import Optional
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.deps import get_current_hospital, require_permissions
from app.db.session import get_db
from app.models.enums import Permission
from app.models.hospital import Hospital
from app.models.user import User
from app.modules.common.pagination import Page, PageParams, page_pagination_params
from app.modules.reception_search.schemas import ReceptionSearchRow
from app.modules.reception_search.service import ReceptionSearchService

router = APIRouter(prefix="/reception", tags=["reception"])


@router.get("/search", response_model=Page[ReceptionSearchRow])
def search_reception_records(
    pagination: PageParams = Depends(page_pagination_params),
    q: Optional[str] = Query(default=None, min_length=1, max_length=100),
    date_from: Optional[date] = None,
    date_to: Optional[date] = None,
    patient_id: Optional[UUID] = None,
    department_id: Optional[UUID] = None,
    doctor_id: Optional[UUID] = None,
    care_setting: Optional[str] = Query(default=None, min_length=1, max_length=50),
    visit_type: Optional[str] = Query(default=None, min_length=1, max_length=50),
    visit_status: Optional[str] = Query(default=None, min_length=1, max_length=50),
    admission_status: Optional[str] = Query(default=None, min_length=1, max_length=50),
    invoice_status: Optional[str] = Query(default=None, min_length=1, max_length=50),
    has_balance: Optional[bool] = None,
    insured: Optional[bool] = None,
    db: Session = Depends(get_db),
    current_hospital: Hospital = Depends(get_current_hospital),
    current_user: User = Depends(require_permissions(Permission.patients_view)),
) -> Page[ReceptionSearchRow]:
    return ReceptionSearchService(db).search(
        pagination=pagination,
        current_hospital=current_hospital,
        current_user=current_user,
        q=q,
        date_from=date_from,
        date_to=date_to,
        patient_id=patient_id,
        department_id=department_id,
        doctor_id=doctor_id,
        care_setting=care_setting,
        visit_type=visit_type,
        visit_status=visit_status,
        admission_status=admission_status,
        invoice_status=invoice_status,
        has_balance=has_balance,
        insured=insured,
    )
