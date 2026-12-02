from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
import logging
from typing import Literal, Protocol
from uuid import uuid4

from sqlalchemy.orm import Session

from app.db.session import tenant_context
from app.modules.notifications.models import NotificationDelivery, NotificationOutbox
from app.modules.notifications.repository import NotificationRepository

OutboxStatus = Literal["delivered", "skipped"]
logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class DeliveryResult:
    status: OutboxStatus
    provider_message_id: str | None = None
    error: str | None = None


class NotificationSender(Protocol):
    def send(self, item: NotificationOutbox) -> DeliveryResult:
        ...


class NoopNotificationSender:
    def send(self, item: NotificationOutbox) -> DeliveryResult:
        logger.info(
            "notification_outbox_noop_delivery channel=%s item_id=%s hospital_id=%s",
            item.channel,
            item.id,
            item.hospital_id,
        )
        return DeliveryResult(
            status="skipped",
            error=f"No provider configured for notification channel '{item.channel}'",
        )


class NotificationOutboxWorker:
    def __init__(
        self,
        db: Session,
        *,
        sender: NotificationSender | None = None,
        worker_id: str | None = None,
        repository: NotificationRepository | None = None,
        lock_timeout: timedelta = timedelta(minutes=5),
    ) -> None:
        self.db = db
        self.repository = repository or NotificationRepository(db)
        self.sender = sender or NoopNotificationSender()
        self.worker_id = worker_id or f"notification-worker-{uuid4()}"
        self.lock_timeout = lock_timeout

    def process_due(self, *, limit: int = 50) -> int:
        now = datetime.now(timezone.utc)
        self.repository.recover_stale_outbox_items(
            now=now,
            locked_before=now - self.lock_timeout,
        )
        items = self.repository.claim_due_outbox_items(limit=limit, locked_by=self.worker_id, now=now)
        processed = 0
        for item in items:
            with tenant_context(self.db, item.hospital_id):
                self._process_item(item)
            processed += 1
        return processed

    def _process_item(self, item: NotificationOutbox) -> None:
        item_id = item.id
        hospital_id = item.hospital_id
        delivery = self.db.get(NotificationDelivery, item.delivery_id)
        now = datetime.now(timezone.utc)
        try:
            item.locked_at = None
            item.locked_by = None
            result = self.sender.send(item)
            item.attempts += 1
            if result.status == "delivered":
                item.status = "delivered"
                item.delivered_at = now
                item.provider_message_id = result.provider_message_id
                item.error = None
                if delivery:
                    delivery.status = "delivered"
                    delivery.attempted_at = now
                    delivery.delivered_at = now
                    delivery.provider_message_id = result.provider_message_id
                    delivery.error = None
            else:
                item.status = "skipped"
                item.error = result.error
                if delivery:
                    delivery.status = "skipped"
                    delivery.attempted_at = now
                    delivery.error = result.error
            self.db.add(item)
            if delivery:
                self.db.add(delivery)
            self.db.commit()
        except Exception as exc:
            self.db.rollback()
            with tenant_context(self.db, hospital_id):
                self._mark_failed(item_id, str(exc))

    def _mark_failed(self, item_id, error: str) -> None:
        item = self.db.get(NotificationOutbox, item_id)
        if not item:
            return
        delivery = self.db.get(NotificationDelivery, item.delivery_id)
        now = datetime.now(timezone.utc)
        item.attempts += 1
        item.error = error[:4000]
        item.locked_at = None
        item.locked_by = None
        if item.attempts >= item.max_attempts:
            item.status = "dead_letter"
            if delivery:
                delivery.status = "dead_letter"
        else:
            item.status = "failed"
            item.next_attempt_at = now + self._backoff(item.attempts)
            if delivery:
                delivery.status = "failed"
        if delivery:
            delivery.attempted_at = now
            delivery.error = item.error
            self.db.add(delivery)
        self.db.add(item)
        self.db.commit()

    @staticmethod
    def _backoff(attempts: int) -> timedelta:
        seconds = min(3600, 30 * (2 ** max(0, attempts - 1)))
        return timedelta(seconds=seconds)
