"""inpatient audit event foreign key indexes

Revision ID: 202606130028
Revises: 202606130027
Create Date: 2026-06-13

Production note: for large production audit-event tables, create the
equivalent indexes with CREATE INDEX CONCURRENTLY or the online index playbook
before relying on this transactional Alembic migration during a release window.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Optional, Union

from alembic import op

revision: str = "202606130028"
down_revision: Optional[str] = "202606130027"
branch_labels: Optional[Union[str, Sequence[str]]] = None
depends_on: Optional[Union[str, Sequence[str]]] = None

INPATIENT_AUDIT_EVENT_FK_INDEXES: tuple[tuple[str, str, tuple[str, ...]], ...] = (
    ("inpatient_audit_events", "ix_inpatient_audit_events_actor_id", ("actor_id",)),
    ("inpatient_audit_events", "ix_inpatient_audit_events_ward_id", ("ward_id",)),
    ("inpatient_audit_events", "ix_inpatient_audit_events_bed_id", ("bed_id",)),
    (
        "inpatient_audit_events",
        "ix_inpatient_audit_events_hospital_admission_created_at",
        ("hospital_id", "admission_id", "created_at"),
    ),
    (
        "inpatient_audit_events",
        "ix_inpatient_audit_events_hospital_patient_created_at",
        ("hospital_id", "patient_id", "created_at"),
    ),
    (
        "inpatient_audit_events",
        "ix_inpatient_audit_events_hospital_actor_id",
        ("hospital_id", "actor_id"),
    ),
    (
        "inpatient_audit_events",
        "ix_inpatient_audit_events_hospital_ward_id",
        ("hospital_id", "ward_id"),
    ),
    (
        "inpatient_audit_events",
        "ix_inpatient_audit_events_hospital_bed_id",
        ("hospital_id", "bed_id"),
    ),
)


def upgrade() -> None:
    for table_name, index_name, columns in INPATIENT_AUDIT_EVENT_FK_INDEXES:
        op.create_index(index_name, table_name, list(columns), unique=False)


def downgrade() -> None:
    for table_name, index_name, _columns in reversed(INPATIENT_AUDIT_EVENT_FK_INDEXES):
        op.drop_index(index_name, table_name=table_name)
