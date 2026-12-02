from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Optional
from uuid import UUID

from fastapi import HTTPException, Request, status
from sqlalchemy.orm import Session

from app.crud.hospital import list_user_hospital_memberships
from app.models.enums import Permission, UserRole
from app.models.patient import Patient
from app.models.user import User
from app.modules.departments.models import Department
from app.modules.notifications.models import ActivityEvent, Notification, UserNotificationState
from app.modules.notifications.repository import NotificationRepository
from app.modules.notifications.schemas import (
    ActivityEventCreate,
    ActivityEventRead,
    LocalizedText,
    NotificationBulkUpdate,
    NotificationCreate,
    NotificationRead,
    NotificationUnreadCount,
)
from app.modules.staff.models import StaffProfile
from app.services.access_control import can_access_patient, deny_access, get_access_scope, has_permission_in_scope
from app.services.audit import record_audit_log


MODULE_VIEW_PERMISSIONS: dict[str, Permission] = {
    "patients": Permission.patients_view,
    "appointments": Permission.appointments_view,
    "visits": Permission.visits_view,
    "emergency": Permission.emergency_view,
    "ed": Permission.emergency_view,
    "surgery": Permission.surgery_view,
    "or": Permission.surgery_view,
    "ai": Permission.ai_view,
    "ai_assistant": Permission.ai_view,
    "inpatient": Permission.inpatient_view,
    "clinical": Permission.clinical_view,
    "departments": Permission.departments_view,
    "staff": Permission.staff_view,
    "billing": Permission.billing_view,
    "insurance": Permission.insurance_view,
    "finance": Permission.finance_view,
    "laboratory": Permission.laboratory_view,
    "imaging": Permission.radiology_view,
    "radiology": Permission.radiology_view,
    "pharmacy": Permission.pharmacy_view,
    "inventory": Permission.inventory_view,
    "audit_logs": Permission.audit_logs_view,
    "admin_settings": Permission.admin_settings_view,
    "notifications": Permission.notifications_view,
}


def _localized(value: Optional[LocalizedText | dict[str, str]]) -> Optional[dict[str, str]]:
    if value is None:
        return None
    if isinstance(value, LocalizedText):
        return value.model_dump()
    return value


def _role_values(roles: Optional[list[UserRole | str]]) -> list[str]:
    if not roles:
        return []
    return [role.value if isinstance(role, UserRole) else str(role) for role in roles]


class NotificationService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.repository = NotificationRepository(db)

    def _validate_references(
        self,
        *,
        patient_id: Optional[UUID],
        department_id: Optional[UUID],
        target_user_id: Optional[UUID],
        target_staff_profile_id: Optional[UUID],
        target_department_id: Optional[UUID],
    ) -> None:
        if patient_id and not self.db.get(Patient, patient_id):
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Patient not found")
        for value in (department_id, target_department_id):
            if value and not self.db.get(Department, value):
                raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Department not found")
        if target_user_id and not self.db.get(User, target_user_id):
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Target user not found")
        if target_staff_profile_id and not self.db.get(StaffProfile, target_staff_profile_id):
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Target staff profile not found")

    def _can_read_module(self, current_user: User, source_module: Optional[str]) -> bool:
        if not source_module:
            return True
        permission = MODULE_VIEW_PERMISSIONS.get(source_module)
        if not permission:
            return True
        return has_permission_in_scope(self.db, current_user, permission)

    def _can_read_patient(self, current_user: User, patient_id: Optional[UUID]) -> bool:
        if not patient_id:
            return True
        patient = self.db.get(Patient, patient_id)
        return bool(patient and can_access_patient(self.db, current_user, patient))

    def _infer_hospital_id(
        self,
        *,
        hospital_id: Optional[UUID],
        patient_id: Optional[UUID],
        created_by_id: Optional[UUID] = None,
        target_user_id: Optional[UUID] = None,
        actor_id: Optional[UUID] = None,
    ) -> UUID:
        if hospital_id:
            return hospital_id
        if patient_id:
            patient = self.db.get(Patient, patient_id)
            if patient:
                return patient.hospital_id
        for user_id in (created_by_id, target_user_id, actor_id):
            if not user_id:
                continue
            memberships = list_user_hospital_memberships(self.db, user_id=user_id)
            default_membership = next((membership for membership in memberships if membership.is_default), None)
            if default_membership:
                return default_membership.hospital_id
            if len(memberships) == 1:
                return memberships[0].hospital_id
        raise ValueError("hospital_id is required for notification events")

    def _can_receive_notification(self, current_user: User, notification: Notification) -> bool:
        scope = get_access_scope(self.db, current_user)
        if notification.broadcast:
            targeted = True
        else:
            targeted = any(
                [
                    notification.target_user_id == current_user.id,
                    notification.target_staff_profile_id is not None
                    and notification.target_staff_profile_id == scope.staff_profile_id,
                    notification.target_department_id is not None
                    and notification.target_department_id == scope.department_id,
                    scope.role.value in (notification.target_roles or []),
                ]
            )
        return targeted and self._can_read_patient(current_user, notification.patient_id)

    def _serialize_notification(
        self,
        notification: Notification,
        state: Optional[UserNotificationState],
    ) -> NotificationRead:
        read_at = state.read_at if state else None
        dismissed_at = state.dismissed_at if state else None
        archived_at = state.archived_at if state else None
        return NotificationRead(
            id=notification.id,
            hospital_id=notification.hospital_id,
            event_type=notification.event_type,
            priority=notification.priority,
            category=notification.category,
            title=notification.title,
            message=notification.message,
            title_i18n=notification.title_i18n,
            message_i18n=notification.message_i18n,
            source_module=notification.source_module,
            source_entity_type=notification.source_entity_type,
            source_entity_id=notification.source_entity_id,
            patient_id=notification.patient_id,
            department_id=notification.department_id,
            target_user_id=notification.target_user_id,
            target_staff_profile_id=notification.target_staff_profile_id,
            target_department_id=notification.target_department_id,
            target_roles=notification.target_roles or [],
            broadcast=notification.broadcast,
            delivery_channels=notification.delivery_channels or [],
            metadata_json=notification.metadata_json,
            expires_at=notification.expires_at,
            created_by_id=notification.created_by_id,
            created_at=notification.created_at,
            updated_at=notification.updated_at,
            read_at=read_at,
            dismissed_at=dismissed_at,
            archived_at=archived_at,
            is_read=read_at is not None,
            is_dismissed=dismissed_at is not None,
            is_archived=archived_at is not None,
            deliveries=list(notification.deliveries or []),
        )

    def list_notifications(
        self,
        *,
        current_user: User,
        skip: int,
        limit: int,
        read: Optional[bool],
        priority: Optional[str],
        source_module: Optional[str],
        patient_id: Optional[UUID],
        include_dismissed: bool,
        include_archived: bool,
        hospital_id: UUID,
    ) -> list[NotificationRead]:
        rows = self.repository.list_notifications_for_user(
            current_user=current_user,
            skip=skip,
            limit=limit,
            read=read,
            priority=priority,
            source_module=source_module,
            patient_id=patient_id,
            include_dismissed=include_dismissed,
            include_archived=include_archived,
            hospital_id=hospital_id,
        )
        visible = [
            self._serialize_notification(notification, state)
            for notification, state in rows
            if self._can_receive_notification(current_user, notification)
        ]
        return visible

    def unread_count(self, current_user: User, *, hospital_id: UUID) -> NotificationUnreadCount:
        unread, critical = self.repository.unread_counts(current_user, hospital_id=hospital_id)
        return NotificationUnreadCount(unread=unread, critical=critical)

    def _get_visible_notification(
        self,
        notification_id: UUID,
        current_user: User,
        request: Optional[Request],
        *,
        hospital_id: UUID,
    ) -> Notification:
        notification = self.repository.get_notification(notification_id)
        if not notification:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Notification not found")
        if notification.expires_at and notification.expires_at <= datetime.now(timezone.utc):
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Notification not found")
        if notification.hospital_id != hospital_id:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Notification not found")
        if not self._can_receive_notification(current_user, notification):
            deny_access(
                self.db,
                current_user,
                request,
                reason="notification_scope_denied",
                entity_type="notification",
                entity_id=notification.id,
            )
        return notification

    def _change_state(
        self,
        notification_id: UUID,
        current_user: User,
        request: Request,
        *,
        action: str,
        hospital_id: UUID,
    ) -> NotificationRead:
        notification = self._get_visible_notification(notification_id, current_user, request, hospital_id=hospital_id)
        state_row = self.repository.get_or_create_state(notification.id, current_user.id)
        now = datetime.now(timezone.utc)
        if action == "read":
            state_row.read_at = now
        elif action == "unread":
            state_row.read_at = None
        elif action == "dismiss":
            state_row.dismissed_at = now
            state_row.read_at = state_row.read_at or now
        elif action == "archive":
            state_row.archived_at = now
            state_row.read_at = state_row.read_at or now
        else:
            raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail="Unsupported notification action")
        self.db.add(state_row)
        self.db.flush()
        self.db.refresh(state_row)
        record_audit_log(
            self.db,
            actor_id=current_user.id,
            action=f"notification_{action}",
            entity_type="notification",
            entity_id=notification.id,
            request=request,
            details={"event_type": notification.event_type, "priority": notification.priority},
        )
        notification = self.repository.get_notification(notification.id)
        assert notification is not None
        return self._serialize_notification(notification, state_row)

    def mark_read(self, notification_id: UUID, current_user: User, request: Request, *, hospital_id: UUID) -> NotificationRead:
        return self._change_state(notification_id, current_user, request, action="read", hospital_id=hospital_id)

    def mark_unread(self, notification_id: UUID, current_user: User, request: Request, *, hospital_id: UUID) -> NotificationRead:
        return self._change_state(notification_id, current_user, request, action="unread", hospital_id=hospital_id)

    def dismiss(self, notification_id: UUID, current_user: User, request: Request, *, hospital_id: UUID) -> NotificationRead:
        return self._change_state(notification_id, current_user, request, action="dismiss", hospital_id=hospital_id)

    def archive(self, notification_id: UUID, current_user: User, request: Request, *, hospital_id: UUID) -> NotificationRead:
        return self._change_state(notification_id, current_user, request, action="archive", hospital_id=hospital_id)

    def bulk_mark_read(
        self,
        payload: NotificationBulkUpdate,
        current_user: User,
        request: Request,
        hospital_id: UUID,
    ) -> NotificationUnreadCount:
        if payload.notification_ids:
            notifications = [
                self._get_visible_notification(notification_id, current_user, request, hospital_id=hospital_id)
                for notification_id in payload.notification_ids
            ]
        else:
            notifications = [
                row
                for row in (
                    self.repository.list_notifications_for_user(
                        current_user=current_user,
                        skip=0,
                        limit=200,
                        read=False,
                        priority=payload.priority.value if payload.priority else None,
                        source_module=payload.source_module,
                        patient_id=payload.patient_id,
                        include_dismissed=False,
                        include_archived=False,
                        hospital_id=hospital_id,
                    )
                )
            ]
            notifications = [notification for notification, _ in notifications]
        now = datetime.now(timezone.utc)
        for notification in notifications:
            if not self._can_receive_notification(current_user, notification):
                continue
            state_row = self.repository.get_or_create_state(notification.id, current_user.id)
            state_row.read_at = now
            self.db.add(state_row)
        self.db.flush()
        record_audit_log(
            self.db,
            actor_id=current_user.id,
            action="notification_bulk_read",
            entity_type="notification",
            entity_id="bulk",
            request=request,
            details={"count": len(notifications), "source_module": payload.source_module},
        )
        return self.unread_count(current_user, hospital_id=hospital_id)

    def emit_notification(
        self,
        *,
        event_type: str,
        priority: str,
        category: str,
        title_i18n: dict[str, str],
        message_i18n: dict[str, str],
        source_module: Optional[str] = None,
        source_entity_type: Optional[str] = None,
        source_entity_id: Optional[str | UUID] = None,
        patient_id: Optional[UUID] = None,
        department_id: Optional[UUID] = None,
        target_user_id: Optional[UUID] = None,
        target_staff_profile_id: Optional[UUID] = None,
        target_department_id: Optional[UUID] = None,
        target_roles: Optional[list[UserRole | str]] = None,
        broadcast: bool = False,
        delivery_channels: Optional[list[str]] = None,
        dedupe_key: Optional[str] = None,
        metadata_json: Optional[dict[str, Any]] = None,
        created_by_id: Optional[UUID] = None,
        expires_at: Optional[datetime] = None,
        hospital_id: Optional[UUID] = None,
    ) -> Notification:
        resolved_hospital_id = self._infer_hospital_id(
            hospital_id=hospital_id,
            patient_id=patient_id,
            created_by_id=created_by_id,
            target_user_id=target_user_id,
        )
        existing = self.repository.get_existing_by_dedupe_key(dedupe_key, hospital_id=resolved_hospital_id)
        if existing:
            return existing
        channels = delivery_channels or ["in_app"]
        notification = Notification(
            hospital_id=resolved_hospital_id,
            event_type=event_type,
            priority=priority,
            category=category,
            title=title_i18n.get("en") or next(iter(title_i18n.values())),
            message=message_i18n.get("en") or next(iter(message_i18n.values())),
            title_i18n=title_i18n,
            message_i18n=message_i18n,
            source_module=source_module,
            source_entity_type=source_entity_type,
            source_entity_id=str(source_entity_id) if source_entity_id else None,
            patient_id=patient_id,
            department_id=department_id,
            target_user_id=target_user_id,
            target_staff_profile_id=target_staff_profile_id,
            target_department_id=target_department_id,
            target_roles=_role_values(target_roles),
            broadcast=broadcast,
            delivery_channels=channels,
            dedupe_key=dedupe_key,
            metadata_json=metadata_json,
            created_by_id=created_by_id,
            expires_at=expires_at,
        )
        self.repository.add_notification(notification, channels)
        self.db.flush()
        self.db.refresh(notification)
        return notification

    def create_notification(
        self,
        payload: NotificationCreate,
        actor_id: UUID,
        request: Request,
        *,
        hospital_id: UUID,
    ) -> NotificationRead:
        self._validate_references(
            patient_id=payload.patient_id,
            department_id=payload.department_id,
            target_user_id=payload.target_user_id,
            target_staff_profile_id=payload.target_staff_profile_id,
            target_department_id=payload.target_department_id,
        )
        notification = self.emit_notification(
            event_type=payload.event_type,
            priority=payload.priority.value,
            category=payload.category,
            title_i18n=_localized(payload.title_i18n) or {"en": payload.title, "az": payload.title, "ru": payload.title},
            message_i18n=_localized(payload.message_i18n) or {"en": payload.message, "az": payload.message, "ru": payload.message},
            source_module=payload.source_module,
            source_entity_type=payload.source_entity_type,
            source_entity_id=payload.source_entity_id,
            patient_id=payload.patient_id,
            department_id=payload.department_id,
            target_user_id=payload.target_user_id,
            target_staff_profile_id=payload.target_staff_profile_id,
            target_department_id=payload.target_department_id,
            target_roles=payload.target_roles,
            broadcast=payload.broadcast,
            delivery_channels=[channel.value for channel in payload.delivery_channels],
            dedupe_key=payload.dedupe_key,
            metadata_json=payload.metadata_json,
            created_by_id=actor_id,
            expires_at=payload.expires_at,
            hospital_id=hospital_id,
        )
        record_audit_log(
            self.db,
            actor_id=actor_id,
            action="create_notification",
            entity_type="notification",
            entity_id=notification.id,
            request=request,
            details={"event_type": notification.event_type, "priority": notification.priority},
        )
        return self._serialize_notification(notification, None)

    def emit_activity(
        self,
        *,
        event_type: str,
        priority: str,
        category: str,
        source_module: str,
        title_i18n: dict[str, str],
        description_i18n: dict[str, str],
        source_entity_type: Optional[str] = None,
        source_entity_id: Optional[str | UUID] = None,
        actor_id: Optional[UUID] = None,
        patient_id: Optional[UUID] = None,
        department_id: Optional[UUID] = None,
        metadata_json: Optional[dict[str, Any]] = None,
        hospital_id: Optional[UUID] = None,
    ) -> ActivityEvent:
        resolved_hospital_id = self._infer_hospital_id(
            hospital_id=hospital_id,
            patient_id=patient_id,
            actor_id=actor_id,
        )
        event = ActivityEvent(
            hospital_id=resolved_hospital_id,
            event_type=event_type,
            priority=priority,
            category=category,
            source_module=source_module,
            source_entity_type=source_entity_type,
            source_entity_id=str(source_entity_id) if source_entity_id else None,
            title=title_i18n.get("en") or next(iter(title_i18n.values())),
            description=description_i18n.get("en") or next(iter(description_i18n.values())),
            title_i18n=title_i18n,
            description_i18n=description_i18n,
            actor_id=actor_id,
            patient_id=patient_id,
            department_id=department_id,
            metadata_json=metadata_json,
        )
        self.repository.add_activity_event(event)
        self.db.flush()
        self.db.refresh(event)
        return event

    def create_activity_event(
        self,
        payload: ActivityEventCreate,
        actor_id: UUID,
        request: Request,
        *,
        hospital_id: UUID,
    ) -> ActivityEventRead:
        actor = self.db.get(User, actor_id)
        if not actor:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Actor not found")
        self._validate_references(
            patient_id=payload.patient_id,
            department_id=payload.department_id,
            target_user_id=None,
            target_staff_profile_id=None,
            target_department_id=None,
        )
        if payload.patient_id and not self._can_read_patient(actor, payload.patient_id):
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Insufficient patient scope")
        event = self.emit_activity(
            event_type=payload.event_type,
            priority=payload.priority.value,
            category=payload.category,
            source_module=payload.source_module,
            source_entity_type=payload.source_entity_type,
            source_entity_id=payload.source_entity_id,
            title_i18n=_localized(payload.title_i18n) or {"en": payload.title, "az": payload.title, "ru": payload.title},
            description_i18n=_localized(payload.description_i18n)
            or {"en": payload.description, "az": payload.description, "ru": payload.description},
            actor_id=payload.actor_id or actor_id,
            patient_id=payload.patient_id,
            department_id=payload.department_id,
            metadata_json=payload.metadata_json,
            hospital_id=hospital_id,
        )
        record_audit_log(
            self.db,
            actor_id=actor_id,
            action="create_activity_event",
            entity_type="activity_event",
            entity_id=event.id,
            request=request,
            details={"event_type": event.event_type, "source_module": event.source_module},
        )
        return ActivityEventRead.model_validate(event)

    def safe_emit_activity(self, **kwargs: Any) -> Optional[ActivityEvent]:
        self.db.flush()
        try:
            with self.db.begin_nested():
                return self.emit_activity(**kwargs)
        except Exception:
            return None

    def safe_emit_notification(self, **kwargs: Any) -> Optional[Notification]:
        self.db.flush()
        try:
            with self.db.begin_nested():
                return self.emit_notification(**kwargs)
        except Exception:
            return None

    def list_activity_events(
        self,
        *,
        current_user: User,
        skip: int,
        limit: int,
        q: Optional[str],
        event_type: Optional[str],
        priority: Optional[str],
        source_module: Optional[str],
        patient_id: Optional[UUID],
        department_id: Optional[UUID],
        created_from: Optional[datetime],
        created_to: Optional[datetime],
        hospital_id: UUID,
    ) -> list[ActivityEventRead]:
        if patient_id and not self._can_read_patient(current_user, patient_id):
            deny_access(
                self.db,
                current_user,
                None,
                reason="activity_patient_scope_denied",
                entity_type="patient",
                entity_id=patient_id,
            )
        events = self.repository.list_activity_events(
            skip=skip,
            limit=limit,
            q=q,
            event_type=event_type,
            priority=priority,
            source_module=source_module,
            patient_id=patient_id,
            department_id=department_id,
            created_from=created_from,
            created_to=created_to,
            hospital_id=hospital_id,
        )
        visible = [
            event
            for event in events
            if self._can_read_module(current_user, event.source_module)
            and self._can_read_patient(current_user, event.patient_id)
        ]
        return [ActivityEventRead.model_validate(event) for event in visible]

    def stream_events(
        self,
        *,
        current_user: User,
        hospital_id: UUID,
        created_after: datetime,
        limit: int = 50,
    ) -> list[dict[str, Any]]:
        notification_rows = self.repository.list_notifications_for_user(
            current_user=current_user,
            skip=0,
            limit=limit,
            read=None,
            priority=None,
            source_module=None,
            patient_id=None,
            include_dismissed=True,
            include_archived=True,
            hospital_id=hospital_id,
            created_after=created_after,
        )
        activity_rows = self.repository.list_activity_events_after(
            hospital_id=hospital_id,
            created_after=created_after,
            limit=limit,
        )
        events: list[dict[str, Any]] = []
        for notification, state in notification_rows:
            if not self._can_receive_notification(current_user, notification):
                continue
            events.append(
                {
                    "id": str(notification.id),
                    "event": "notification.created",
                    "created_at": notification.created_at,
                    "data": self._serialize_notification(notification, state).model_dump(mode="json"),
                }
            )
        for activity in activity_rows:
            if not self._can_read_module(current_user, activity.source_module):
                continue
            if not self._can_read_patient(current_user, activity.patient_id):
                continue
            events.append(
                {
                    "id": str(activity.id),
                    "event": "activity.created",
                    "created_at": activity.created_at,
                    "data": ActivityEventRead.model_validate(activity).model_dump(mode="json"),
                }
            )
        return sorted(events, key=lambda event: event["created_at"])[:limit]
