from __future__ import annotations

from uuid import uuid4

from app.services.audit import record_audit_log


class _AuditDb:
    def __init__(self) -> None:
        self.info = {}
        self.added = None
        self.flushed = False
        self.refreshed = False
        self.committed = False

    def add(self, obj) -> None:
        self.added = obj

    def flush(self) -> None:
        self.flushed = True

    def refresh(self, obj) -> None:
        assert obj is self.added
        self.refreshed = True

    def commit(self) -> None:
        self.committed = True


def test_record_audit_log_flushes_without_committing_shared_session() -> None:
    db = _AuditDb()

    audit_log = record_audit_log(
        db,
        actor_id=None,
        hospital_id=uuid4(),
        action="unit_test",
        entity_type="test",
    )

    assert audit_log is db.added
    assert db.flushed is True
    assert db.refreshed is True
    assert db.committed is False
