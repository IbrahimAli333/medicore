"""pharmacy audit event foreign key indexes

Revision ID: 202606130033
Revises: 202606130032
Create Date: 2026-06-13

Production note: for large production audit-event tables, create the
equivalent indexes with CREATE INDEX CONCURRENTLY or the online index playbook
before relying on this transactional Alembic migration during a release window.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Optional, Union

from alembic import op

revision: str = "202606130033"
down_revision: Optional[str] = "202606130032"
branch_labels: Optional[Union[str, Sequence[str]]] = None
depends_on: Optional[Union[str, Sequence[str]]] = None

PHARMACY_AUDIT_EVENT_FK_INDEXES: tuple[tuple[str, str, tuple[str, ...]], ...] = (
    (
        "pharmacy_audit_events",
        "ix_pharmacy_audit_events_hospital_patient_created_at",
        ("hospital_id", "patient_id", "created_at"),
    ),
    (
        "pharmacy_audit_events",
        "ix_pharmacy_audit_events_hospital_order_created_at",
        ("hospital_id", "order_id", "created_at"),
    ),
    (
        "pharmacy_audit_events",
        "ix_pharmacy_audit_events_hospital_medication_created_at",
        ("hospital_id", "medication_id", "created_at"),
    ),
    (
        "pharmacy_audit_events",
        "ix_pharmacy_audit_events_hospital_warning_created_at",
        ("hospital_id", "warning_id", "created_at"),
    ),
    (
        "pharmacy_audit_events",
        "ix_pharmacy_audit_events_hospital_dispense_created_at",
        ("hospital_id", "dispense_id", "created_at"),
    ),
    (
        "pharmacy_audit_events",
        "ix_pharmacy_audit_events_hospital_administration_created_at",
        ("hospital_id", "administration_id", "created_at"),
    ),
    (
        "pharmacy_audit_events",
        "ix_pharmacy_audit_events_hospital_actor_id",
        ("hospital_id", "actor_id"),
    ),
)


def upgrade() -> None:
    for table_name, index_name, columns in PHARMACY_AUDIT_EVENT_FK_INDEXES:
        op.create_index(index_name, table_name, list(columns), unique=False)


def downgrade() -> None:
    for table_name, index_name, _columns in reversed(PHARMACY_AUDIT_EVENT_FK_INDEXES):
        op.drop_index(index_name, table_name=table_name)
