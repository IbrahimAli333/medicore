from __future__ import annotations

import asyncio
import json
from datetime import datetime, timezone
from typing import Optional
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request, status
from fastapi.responses import StreamingResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_current_hospital, require_permissions
from app.db.session import get_db, system_session, tenant_session
from app.models.enums import Permission
from app.models.hospital import Hospital, UserHospitalMembership
from app.models.user import User
from app.modules.common.pagination import pagination_params
from app.modules.notifications.schemas import (
    ActivityEventCreate,
    ActivityEventRead,
    NotificationBulkUpdate,
    NotificationCreate,
    NotificationPriority,
    NotificationRead,
    NotificationUnreadCount,
)
from app.modules.notifications.service import NotificationService

router = APIRouter(prefix="/notifications", tags=["notifications"])


@router.get("", response_model=list[NotificationRead])
def list_notifications(
    pagination: tuple[int, int] = Depends(pagination_params),
    read: Optional[bool] = None,
    priority: Optional[NotificationPriority] = None,
    source_module: Optional[str] = Query(default=None, min_length=1, max_length=80),
    patient_id: Optional[UUID] = None,
    include_dismissed: bool = False,
    include_archived: bool = False,
    db: Session = Depends(get_db),
    current_hospital: Hospital = Depends(get_current_hospital),
    current_user: User = Depends(require_permissions(Permission.notifications_view)),
) -> list[NotificationRead]:
    skip, limit = pagination
    return NotificationService(db).list_notifications(
        current_user=current_user,
        skip=skip,
        limit=limit,
        read=read,
        priority=priority.value if priority else None,
        source_module=source_module,
        patient_id=patient_id,
        include_dismissed=include_dismissed,
        include_archived=include_archived,
        hospital_id=current_hospital.id,
    )


@router.post("", response_model=NotificationRead, status_code=status.HTTP_201_CREATED)
def create_notification(
    payload: NotificationCreate,
    request: Request,
    db: Session = Depends(get_db),
    current_hospital: Hospital = Depends(get_current_hospital),
    current_user: User = Depends(require_permissions(Permission.notifications_manage)),
) -> NotificationRead:
    return NotificationService(db).create_notification(
        payload,
        current_user.id,
        request,
        hospital_id=current_hospital.id,
    )


@router.get("/unread-count", response_model=NotificationUnreadCount)
def unread_count(
    db: Session = Depends(get_db),
    current_hospital: Hospital = Depends(get_current_hospital),
    current_user: User = Depends(require_permissions(Permission.notifications_view)),
) -> NotificationUnreadCount:
    return NotificationService(db).unread_count(current_user, hospital_id=current_hospital.id)


@router.post("/bulk-read", response_model=NotificationUnreadCount)
def bulk_mark_read(
    payload: NotificationBulkUpdate,
    request: Request,
    db: Session = Depends(get_db),
    current_hospital: Hospital = Depends(get_current_hospital),
    current_user: User = Depends(require_permissions(Permission.notifications_view)),
) -> NotificationUnreadCount:
    return NotificationService(db).bulk_mark_read(payload, current_user, request, hospital_id=current_hospital.id)


@router.post("/{notification_id}/read", response_model=NotificationRead)
def mark_read(
    notification_id: UUID,
    request: Request,
    db: Session = Depends(get_db),
    current_hospital: Hospital = Depends(get_current_hospital),
    current_user: User = Depends(require_permissions(Permission.notifications_view)),
) -> NotificationRead:
    return NotificationService(db).mark_read(notification_id, current_user, request, hospital_id=current_hospital.id)


@router.post("/{notification_id}/unread", response_model=NotificationRead)
def mark_unread(
    notification_id: UUID,
    request: Request,
    db: Session = Depends(get_db),
    current_hospital: Hospital = Depends(get_current_hospital),
    current_user: User = Depends(require_permissions(Permission.notifications_view)),
) -> NotificationRead:
    return NotificationService(db).mark_unread(notification_id, current_user, request, hospital_id=current_hospital.id)


@router.post("/{notification_id}/dismiss", response_model=NotificationRead)
def dismiss(
    notification_id: UUID,
    request: Request,
    db: Session = Depends(get_db),
    current_hospital: Hospital = Depends(get_current_hospital),
    current_user: User = Depends(require_permissions(Permission.notifications_view)),
) -> NotificationRead:
    return NotificationService(db).dismiss(notification_id, current_user, request, hospital_id=current_hospital.id)


@router.post("/{notification_id}/archive", response_model=NotificationRead)
def archive(
    notification_id: UUID,
    request: Request,
    db: Session = Depends(get_db),
    current_hospital: Hospital = Depends(get_current_hospital),
    current_user: User = Depends(require_permissions(Permission.notifications_view)),
) -> NotificationRead:
    return NotificationService(db).archive(notification_id, current_user, request, hospital_id=current_hospital.id)


@router.get("/events/stream")
async def stream_events(
    since: Optional[datetime] = None,
    current_hospital: Hospital = Depends(get_current_hospital),
    current_user: User = Depends(require_permissions(Permission.notifications_view)),
) -> StreamingResponse:
    async def event_generator():
        cursor = since or datetime.now(timezone.utc)
        if cursor.tzinfo is None:
            cursor = cursor.replace(tzinfo=timezone.utc)
        initial_role = current_user.role
        yield ": connected\n\n"
        while True:
            with system_session() as access_db:
                membership = access_db.scalar(
                    select(UserHospitalMembership)
                    .join(Hospital)
                    .where(
                        UserHospitalMembership.user_id == current_user.id,
                        UserHospitalMembership.hospital_id == current_hospital.id,
                        UserHospitalMembership.is_active.is_(True),
                        Hospital.is_active.is_(True),
                    )
                )
                if not membership or membership.role != initial_role:
                    break

            with tenant_session(current_hospital.id, role=membership.role, is_active=membership.is_active) as stream_db:
                stream_user = stream_db.get(User, current_user.id)
                if not stream_user or not stream_user.is_active:
                    break
                events = NotificationService(stream_db).stream_events(
                    current_user=stream_user,
                    hospital_id=current_hospital.id,
                    created_after=cursor,
                )
            for event in events:
                cursor = max(cursor, event["created_at"])
                yield (
                        f"id: {event['id']}\n"
                        f"event: {event['event']}\n"
                        f"data: {json.dumps(event['data'])}\n\n"
                    )
            await asyncio.sleep(5)

    return StreamingResponse(event_generator(), media_type="text/event-stream")


@router.get("/activity", response_model=list[ActivityEventRead])
def list_activity(
    pagination: tuple[int, int] = Depends(pagination_params),
    q: Optional[str] = Query(default=None, min_length=1),
    event_type: Optional[str] = Query(default=None, min_length=1, max_length=120),
    priority: Optional[NotificationPriority] = None,
    source_module: Optional[str] = Query(default=None, min_length=1, max_length=80),
    patient_id: Optional[UUID] = None,
    department_id: Optional[UUID] = None,
    created_from: Optional[datetime] = None,
    created_to: Optional[datetime] = None,
    db: Session = Depends(get_db),
    current_hospital: Hospital = Depends(get_current_hospital),
    current_user: User = Depends(require_permissions(Permission.notifications_view)),
) -> list[ActivityEventRead]:
    skip, limit = pagination
    return NotificationService(db).list_activity_events(
        current_user=current_user,
        skip=skip,
        limit=limit,
        q=q,
        event_type=event_type,
        priority=priority.value if priority else None,
        source_module=source_module,
        patient_id=patient_id,
        department_id=department_id,
        created_from=created_from,
        created_to=created_to,
        hospital_id=current_hospital.id,
    )


@router.post("/activity", response_model=ActivityEventRead, status_code=status.HTTP_201_CREATED)
def create_activity(
    payload: ActivityEventCreate,
    request: Request,
    db: Session = Depends(get_db),
    current_hospital: Hospital = Depends(get_current_hospital),
    current_user: User = Depends(require_permissions(Permission.notifications_manage)),
) -> ActivityEventRead:
    return NotificationService(db).create_activity_event(
        payload,
        current_user.id,
        request,
        hospital_id=current_hospital.id,
    )


@router.get("/activity/patients/{patient_id}", response_model=list[ActivityEventRead])
def patient_activity(
    patient_id: UUID,
    pagination: tuple[int, int] = Depends(pagination_params),
    source_module: Optional[str] = Query(default=None, min_length=1, max_length=80),
    db: Session = Depends(get_db),
    current_hospital: Hospital = Depends(get_current_hospital),
    current_user: User = Depends(require_permissions(Permission.notifications_view)),
) -> list[ActivityEventRead]:
    skip, limit = pagination
    return NotificationService(db).list_activity_events(
        current_user=current_user,
        skip=skip,
        limit=limit,
        q=None,
        event_type=None,
        priority=None,
        source_module=source_module,
        patient_id=patient_id,
        department_id=None,
        created_from=None,
        created_to=None,
        hospital_id=current_hospital.id,
    )
