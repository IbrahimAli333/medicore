from __future__ import annotations

from datetime import datetime, timezone
from typing import Optional
from uuid import UUID

from sqlalchemy import and_, func, or_, select
from sqlalchemy.orm import Session, selectinload

from app.models.user import User
from app.modules.notifications.models import (
    ActivityEvent,
    Notification,
    NotificationDelivery,
    NotificationOutbox,
    UserNotificationState,
)
from app.services.access_control import get_access_scope


class NotificationRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def _notification_options(self):
        return (
            selectinload(Notification.deliveries),
            selectinload(Notification.patient),
            selectinload(Notification.department),
            selectinload(Notification.target_department),
        )

    def target_predicate(self, current_user: User):
        scope = get_access_scope(self.db, current_user)
        conditions = [
            Notification.broadcast.is_(True),
            Notification.target_user_id == current_user.id,
            Notification.target_roles.contains([scope.role.value]),
        ]
        if scope.staff_profile_id:
            conditions.append(Notification.target_staff_profile_id == scope.staff_profile_id)
        if scope.department_id:
            conditions.append(Notification.target_department_id == scope.department_id)
        return or_(*conditions)

    def list_notifications_for_user(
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
        hospital_id: Optional[UUID] = None,
        created_after: Optional[datetime] = None,
    ) -> list[tuple[Notification, Optional[UserNotificationState]]]:
        state_join = and_(
            UserNotificationState.notification_id == Notification.id,
            UserNotificationState.user_id == current_user.id,
        )
        statement = (
            select(Notification, UserNotificationState)
            .outerjoin(UserNotificationState, state_join)
            .options(*self._notification_options())
            .where(
                self.target_predicate(current_user),
                or_(Notification.expires_at.is_(None), Notification.expires_at > datetime.now(timezone.utc)),
            )
        )
        if hospital_id:
            statement = statement.where(Notification.hospital_id == hospital_id)
        if created_after:
            statement = statement.where(Notification.created_at > created_after)
        if read is True:
            statement = statement.where(UserNotificationState.read_at.is_not(None))
        elif read is False:
            statement = statement.where(or_(UserNotificationState.id.is_(None), UserNotificationState.read_at.is_(None)))
        if not include_dismissed:
            statement = statement.where(or_(UserNotificationState.id.is_(None), UserNotificationState.dismissed_at.is_(None)))
        if not include_archived:
            statement = statement.where(or_(UserNotificationState.id.is_(None), UserNotificationState.archived_at.is_(None)))
        if priority:
            statement = statement.where(Notification.priority == priority)
        if source_module:
            statement = statement.where(Notification.source_module == source_module)
        if patient_id:
            statement = statement.where(Notification.patient_id == patient_id)
        statement = statement.order_by(Notification.created_at.desc()).offset(skip).limit(limit)
        return [(row[0], row[1]) for row in self.db.execute(statement).unique().all()]

    def unread_counts(self, current_user: User, *, hospital_id: Optional[UUID] = None) -> tuple[int, int]:
        state_join = and_(
            UserNotificationState.notification_id == Notification.id,
            UserNotificationState.user_id == current_user.id,
        )
        base_statement = (
            select(Notification.id, Notification.priority)
            .outerjoin(UserNotificationState, state_join)
            .where(
                self.target_predicate(current_user),
                or_(Notification.expires_at.is_(None), Notification.expires_at > datetime.now(timezone.utc)),
                or_(UserNotificationState.id.is_(None), UserNotificationState.read_at.is_(None)),
                or_(UserNotificationState.id.is_(None), UserNotificationState.dismissed_at.is_(None)),
                or_(UserNotificationState.id.is_(None), UserNotificationState.archived_at.is_(None)),
            )
        )
        if hospital_id:
            base_statement = base_statement.where(Notification.hospital_id == hospital_id)
        base = base_statement.subquery()
        unread = int(self.db.scalar(select(func.count(base.c.id))) or 0)
        critical = int(self.db.scalar(select(func.count(base.c.id)).where(base.c.priority == "critical")) or 0)
        return unread, critical

    def get_notification(self, notification_id: UUID) -> Optional[Notification]:
        return self.db.scalar(
            select(Notification).options(*self._notification_options()).where(Notification.id == notification_id)
        )

    def get_existing_by_dedupe_key(self, dedupe_key: Optional[str], *, hospital_id: UUID) -> Optional[Notification]:
        if not dedupe_key:
            return None
        return self.db.scalar(
            select(Notification).where(
                Notification.hospital_id == hospital_id,
                Notification.dedupe_key == dedupe_key,
            )
        )

    def add_notification(self, notification: Notification, delivery_channels: list[str]) -> Notification:
        self.db.add(notification)
        self.db.flush()
        now = datetime.now(timezone.utc)
        for channel in delivery_channels:
            delivery = NotificationDelivery(
                notification_id=notification.id,
                channel=channel,
                status="delivered" if channel == "in_app" else "queued",
                attempted_at=now if channel == "in_app" else None,
                delivered_at=now if channel == "in_app" else None,
            )
            self.db.add(delivery)
            self.db.flush()
            if channel != "in_app":
                self.db.add(
                    NotificationOutbox(
                        hospital_id=notification.hospital_id,
                        notification_id=notification.id,
                        delivery_id=delivery.id,
                        event_type=notification.event_type,
                        channel=channel,
                        status="queued",
                        payload={
                            "notification_id": str(notification.id),
                            "event_type": notification.event_type,
                            "priority": notification.priority,
                            "category": notification.category,
                            "title": notification.title,
                            "message": notification.message,
                            "target_user_id": str(notification.target_user_id)
                            if notification.target_user_id
                            else None,
                            "target_roles": notification.target_roles or [],
                            "metadata_json": notification.metadata_json or {},
                        },
                    )
                )
        return notification

    def get_state(self, notification_id: UUID, user_id: UUID) -> Optional[UserNotificationState]:
        return self.db.scalar(
            select(UserNotificationState).where(
                UserNotificationState.notification_id == notification_id,
                UserNotificationState.user_id == user_id,
            )
        )

    def get_or_create_state(self, notification_id: UUID, user_id: UUID) -> UserNotificationState:
        state = self.get_state(notification_id, user_id)
        if state:
            return state
        state = UserNotificationState(notification_id=notification_id, user_id=user_id)
        self.db.add(state)
        self.db.flush()
        return state

    def add_activity_event(self, event: ActivityEvent) -> ActivityEvent:
        self.db.add(event)
        self.db.flush()
        return event

    def list_activity_events(
        self,
        *,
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
        hospital_id: Optional[UUID] = None,
    ) -> list[ActivityEvent]:
        statement = select(ActivityEvent)
        if hospital_id:
            statement = statement.where(ActivityEvent.hospital_id == hospital_id)
        if q:
            search = f"%{q.strip()}%"
            statement = statement.where(or_(ActivityEvent.title.ilike(search), ActivityEvent.description.ilike(search)))
        if event_type:
            statement = statement.where(ActivityEvent.event_type == event_type)
        if priority:
            statement = statement.where(ActivityEvent.priority == priority)
        if source_module:
            statement = statement.where(ActivityEvent.source_module == source_module)
        if patient_id:
            statement = statement.where(ActivityEvent.patient_id == patient_id)
        if department_id:
            statement = statement.where(ActivityEvent.department_id == department_id)
        if created_from:
            statement = statement.where(ActivityEvent.created_at >= created_from)
        if created_to:
            statement = statement.where(ActivityEvent.created_at <= created_to)
        statement = statement.order_by(ActivityEvent.created_at.desc()).offset(skip).limit(limit)
        return list(self.db.scalars(statement).all())

    def list_activity_events_after(
        self,
        *,
        hospital_id: UUID,
        created_after: datetime,
        limit: int,
    ) -> list[ActivityEvent]:
        statement = (
            select(ActivityEvent)
            .where(ActivityEvent.hospital_id == hospital_id, ActivityEvent.created_at > created_after)
            .order_by(ActivityEvent.created_at.asc())
            .limit(limit)
        )
        return list(self.db.scalars(statement).all())

    def claim_due_outbox_items(
        self,
        *,
        limit: int,
        locked_by: str,
        now: datetime,
    ) -> list[NotificationOutbox]:
        statement = (
            select(NotificationOutbox)
            .where(
                NotificationOutbox.status.in_(["queued", "failed"]),
                NotificationOutbox.next_attempt_at <= now,
                NotificationOutbox.attempts < NotificationOutbox.max_attempts,
            )
            .order_by(NotificationOutbox.created_at.asc())
            .limit(limit)
            .with_for_update(skip_locked=True)
        )
        items = list(self.db.scalars(statement).all())
        for item in items:
            item.status = "processing"
            item.locked_at = now
            item.locked_by = locked_by
            self.db.add(item)
        self.db.commit()
        return items

    def recover_stale_outbox_items(
        self,
        *,
        now: datetime,
        locked_before: datetime,
    ) -> int:
        statement = (
            select(NotificationOutbox)
            .where(
                NotificationOutbox.status == "processing",
                NotificationOutbox.locked_at.is_not(None),
                NotificationOutbox.locked_at <= locked_before,
            )
            .with_for_update(skip_locked=True)
        )
        items = list(self.db.scalars(statement).all())
        for item in items:
            item.status = "failed"
            item.locked_at = None
            item.locked_by = None
            item.next_attempt_at = now
            item.error = "Notification outbox worker lock expired before delivery completed"
            self.db.add(item)
        if items:
            self.db.commit()
        return len(items)
