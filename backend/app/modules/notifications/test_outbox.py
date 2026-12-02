from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from uuid import UUID, uuid4

from app.modules.notifications.outbox import DeliveryResult, NotificationOutboxWorker


@dataclass
class FakeOutboxItem:
    id: UUID
    hospital_id: UUID
    delivery_id: UUID
    channel: str = "email"
    attempts: int = 0
    max_attempts: int = 3
    status: str = "queued"
    next_attempt_at: datetime | None = None
    locked_at: datetime | None = None
    locked_by: str | None = None
    provider_message_id: str | None = None
    error: str | None = None
    delivered_at: datetime | None = None


@dataclass
class FakeDelivery:
    id: UUID
    status: str = "queued"
    attempted_at: datetime | None = None
    delivered_at: datetime | None = None
    provider_message_id: str | None = None
    error: str | None = None


class FakeDb:
    def __init__(self, item: FakeOutboxItem, delivery: FakeDelivery) -> None:
        self.info: dict[str, object] = {}
        self.item = item
        self.delivery = delivery
        self.commits = 0
        self.rollbacks = 0

    def get(self, model, object_id):
        if model.__name__ == "NotificationOutbox" and object_id == self.item.id:
            return self.item
        if model.__name__ == "NotificationDelivery" and object_id == self.delivery.id:
            return self.delivery
        return None

    def add(self, _obj) -> None:
        return None

    def commit(self) -> None:
        self.commits += 1

    def rollback(self) -> None:
        self.rollbacks += 1


class FakeRepository:
    def __init__(self, item: FakeOutboxItem) -> None:
        self.item = item
        self.claim_locked_by: str | None = None
        self.recover_args: tuple[datetime, datetime] | None = None

    def recover_stale_outbox_items(self, *, now: datetime, locked_before: datetime) -> int:
        self.recover_args = (now, locked_before)
        return 0

    def claim_due_outbox_items(self, *, limit: int, locked_by: str, now: datetime):
        self.claim_locked_by = locked_by
        self.item.status = "processing"
        self.item.locked_at = now
        self.item.locked_by = locked_by
        return [self.item][:limit]


class DeliveringSender:
    def send(self, _item: FakeOutboxItem) -> DeliveryResult:
        return DeliveryResult(status="delivered", provider_message_id="provider-123")


class FailingSender:
    def send(self, _item: FakeOutboxItem) -> DeliveryResult:
        raise RuntimeError("provider unavailable")


def _worker(sender, *, item: FakeOutboxItem | None = None, lock_timeout: timedelta = timedelta(minutes=5)):
    delivery_id = uuid4()
    item = item or FakeOutboxItem(id=uuid4(), hospital_id=uuid4(), delivery_id=delivery_id)
    delivery = FakeDelivery(id=item.delivery_id)
    db = FakeDb(item, delivery)
    repository = FakeRepository(item)
    worker = NotificationOutboxWorker(
        db,
        sender=sender,
        worker_id="worker-a",
        repository=repository,
        lock_timeout=lock_timeout,
    )
    return worker, db, repository, item, delivery


def test_outbox_worker_claims_and_marks_delivered() -> None:
    worker, db, repository, item, delivery = _worker(DeliveringSender())

    processed = worker.process_due(limit=10)

    assert processed == 1
    assert repository.claim_locked_by == "worker-a"
    assert item.attempts == 1
    assert item.status == "delivered"
    assert item.locked_at is None
    assert item.locked_by is None
    assert item.provider_message_id == "provider-123"
    assert delivery.status == "delivered"
    assert delivery.provider_message_id == "provider-123"
    assert db.commits == 1


def test_outbox_worker_retries_failures_then_dead_letters() -> None:
    item = FakeOutboxItem(id=uuid4(), hospital_id=uuid4(), delivery_id=uuid4(), max_attempts=2)
    worker, db, _repository, item, delivery = _worker(FailingSender(), item=item)

    assert worker.process_due(limit=10) == 1
    assert db.rollbacks == 1
    assert item.attempts == 1
    assert item.status == "failed"
    assert item.locked_at is None
    assert item.locked_by is None
    assert item.next_attempt_at is not None
    assert item.next_attempt_at > datetime.now(timezone.utc)
    assert delivery.status == "failed"
    assert "provider unavailable" in (delivery.error or "")

    assert worker.process_due(limit=10) == 1
    assert item.attempts == 2
    assert item.status == "dead_letter"
    assert delivery.status == "dead_letter"


def test_outbox_worker_recovers_stale_locks_before_claiming() -> None:
    worker, _db, repository, _item, _delivery = _worker(DeliveringSender(), lock_timeout=timedelta(seconds=120))

    worker.process_due(limit=10)

    assert repository.recover_args is not None
    now, locked_before = repository.recover_args
    assert now - locked_before == timedelta(seconds=120)
