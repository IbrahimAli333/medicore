from uuid import UUID

from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from app.models.audit_log import AuditLog


def get_audit_logs(db: Session, *, hospital_id: UUID, skip: int = 0, limit: int = 100) -> list[AuditLog]:
    statement = (
        select(AuditLog)
        .where(AuditLog.hospital_id == hospital_id)
        .order_by(desc(AuditLog.created_at))
        .offset(skip)
        .limit(limit)
    )
    return list(db.scalars(statement).all())
