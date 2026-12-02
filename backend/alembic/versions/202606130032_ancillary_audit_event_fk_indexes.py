"""ancillary audit event foreign key indexes

Revision ID: 202606130032
Revises: 202606130031
Create Date: 2026-06-13

Production note: for large production audit-event tables, create the
equivalent indexes with CREATE INDEX CONCURRENTLY or the online index playbook
before relying on this transactional Alembic migration during a release window.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Optional, Union

from alembic import op

revision: str = "202606130032"
down_revision: Optional[str] = "202606130031"
branch_labels: Optional[Union[str, Sequence[str]]] = None
depends_on: Optional[Union[str, Sequence[str]]] = None

ANCILLARY_AUDIT_EVENT_FK_INDEXES: tuple[tuple[str, str, tuple[str, ...]], ...] = (
    (
        "lab_audit_events",
        "ix_lab_audit_events_hospital_patient_created_at",
        ("hospital_id", "patient_id", "created_at"),
    ),
    (
        "lab_audit_events",
        "ix_lab_audit_events_hospital_order_created_at",
        ("hospital_id", "order_id", "created_at"),
    ),
    (
        "lab_audit_events",
        "ix_lab_audit_events_hospital_result_created_at",
        ("hospital_id", "result_id", "created_at"),
    ),
    (
        "lab_audit_events",
        "ix_lab_audit_events_hospital_actor_id",
        ("hospital_id", "actor_id"),
    ),
    (
        "lab_audit_events",
        "ix_lab_audit_events_hospital_specimen_id",
        ("hospital_id", "specimen_id"),
    ),
    (
        "imaging_audit_events",
        "ix_imaging_audit_events_hospital_patient_created_at",
        ("hospital_id", "patient_id", "created_at"),
    ),
    (
        "imaging_audit_events",
        "ix_imaging_audit_events_hospital_order_created_at",
        ("hospital_id", "order_id", "created_at"),
    ),
    (
        "imaging_audit_events",
        "ix_imaging_audit_events_hospital_report_created_at",
        ("hospital_id", "report_id", "created_at"),
    ),
    (
        "imaging_audit_events",
        "ix_imaging_audit_events_hospital_critical_finding_created_at",
        ("hospital_id", "critical_finding_id", "created_at"),
    ),
    (
        "imaging_audit_events",
        "ix_imaging_audit_events_hospital_actor_id",
        ("hospital_id", "actor_id"),
    ),
)


def upgrade() -> None:
    for table_name, index_name, columns in ANCILLARY_AUDIT_EVENT_FK_INDEXES:
        op.create_index(index_name, table_name, list(columns), unique=False)


def downgrade() -> None:
    for table_name, index_name, _columns in reversed(ANCILLARY_AUDIT_EVENT_FK_INDEXES):
        op.drop_index(index_name, table_name=table_name)
