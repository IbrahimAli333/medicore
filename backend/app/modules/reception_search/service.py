from __future__ import annotations

from datetime import date
from typing import Optional
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.models.enums import Permission
from app.models.hospital import Hospital
from app.models.user import User
from app.modules.common.pagination import Page, PageParams, build_page
from app.modules.reception_search.repository import ReceptionSearchFilters, ReceptionSearchRepository
from app.modules.reception_search.schemas import ReceptionSearchRow
from app.services.access_control import has_permission_in_scope


class ReceptionSearchService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.repository = ReceptionSearchRepository(db)

    def search(
        self,
        *,
        pagination: PageParams,
        current_hospital: Hospital,
        current_user: User,
        q: Optional[str] = None,
        date_from: Optional[date] = None,
        date_to: Optional[date] = None,
        patient_id: Optional[UUID] = None,
        department_id: Optional[UUID] = None,
        doctor_id: Optional[UUID] = None,
        care_setting: Optional[str] = None,
        visit_type: Optional[str] = None,
        visit_status: Optional[str] = None,
        admission_status: Optional[str] = None,
        invoice_status: Optional[str] = None,
        has_balance: Optional[bool] = None,
        insured: Optional[bool] = None,
    ) -> Page[ReceptionSearchRow]:
        include_billing = has_permission_in_scope(self.db, current_user, Permission.billing_view) or has_permission_in_scope(
            self.db,
            current_user,
            Permission.finance_view,
        )
        include_insurance = has_permission_in_scope(self.db, current_user, Permission.insurance_view)

        if (invoice_status is not None or has_balance is not None) and not include_billing:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Billing filters require billing or finance permission",
            )

        filters = ReceptionSearchFilters(
            hospital_id=current_hospital.id,
            current_user=current_user,
            include_billing=include_billing,
            include_insurance=include_insurance,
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
        rows, total = self.repository.search(filters=filters, skip=pagination.skip, limit=pagination.limit)
        return build_page(rows, total=total, params=pagination)
