from __future__ import annotations

from datetime import date
from typing import Optional
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy.orm import Session

from app.api.deps import require_permissions
from app.db.session import get_db
from app.models.enums import Permission
from app.models.user import User
from app.modules.analytics.schemas import (
    AnalyticsCommandCenterRead,
    AnalyticsDepartmentRead,
    AnalyticsTimePreset,
)
from app.modules.analytics.service import AnalyticsService

router = APIRouter(prefix="/analytics", tags=["analytics"])


@router.get("/departments", response_model=list[AnalyticsDepartmentRead])
def analytics_departments(
    db: Session = Depends(get_db),
    _: User = Depends(require_permissions(Permission.analytics_view)),
) -> list[AnalyticsDepartmentRead]:
    return AnalyticsService(db).list_departments()


@router.get("/command-center", response_model=AnalyticsCommandCenterRead)
def command_center(
    request: Request,
    preset: AnalyticsTimePreset = AnalyticsTimePreset.today,
    start_date: Optional[date] = Query(default=None),
    end_date: Optional[date] = Query(default=None),
    department_id: Optional[UUID] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.analytics_view)),
) -> AnalyticsCommandCenterRead:
    return AnalyticsService(db).command_center(
        current_user=current_user,
        request=request,
        preset=preset,
        start_date=start_date,
        end_date=end_date,
        department_id=department_id,
    )

