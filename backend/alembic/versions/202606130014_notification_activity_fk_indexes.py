"""notification activity foreign key indexes

Revision ID: 202606130014
Revises: 202606130013
Create Date: 2026-06-13

Production note: for large production tables, create the equivalent indexes
with CREATE INDEX CONCURRENTLY or the online index playbook before relying on
this transactional Alembic migration during a release window.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Optional, Union

from alembic import op

revision: str = "202606130014"
down_revision: Optional[str] = "202606130013"
branch_labels: Optional[Union[str, Sequence[str]]] = None
depends_on: Optional[Union[str, Sequence[str]]] = None

NOTIFICATION_ACTIVITY_FK_INDEXES: tuple[tuple[str, str, tuple[str, ...]], ...] = (
    (
        "activity_events",
        "ix_activity_events_hospital_department_id",
        ("hospital_id", "department_id"),
    ),
    (
        "activity_events",
        "ix_activity_events_hospital_patient_id",
        ("hospital_id", "patient_id"),
    ),
    (
        "notification_outbox",
        "ix_notification_outbox_hospital_notification_id",
        ("hospital_id", "notification_id"),
    ),
)


def upgrade() -> None:
    for table_name, index_name, columns in NOTIFICATION_ACTIVITY_FK_INDEXES:
        op.create_index(index_name, table_name, list(columns), unique=False)


def downgrade() -> None:
    for table_name, index_name, _columns in reversed(NOTIFICATION_ACTIVITY_FK_INDEXES):
        op.drop_index(index_name, table_name=table_name)
