"""notifications foreign key indexes

Revision ID: 202606130010
Revises: 202606130009
Create Date: 2026-06-13

Production note: for large production tables, create the equivalent indexes
with CREATE INDEX CONCURRENTLY or the online index playbook before relying on
this transactional Alembic migration during a release window.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Optional, Union

from alembic import op

revision: str = "202606130010"
down_revision: Optional[str] = "202606130009"
branch_labels: Optional[Union[str, Sequence[str]]] = None
depends_on: Optional[Union[str, Sequence[str]]] = None

NOTIFICATIONS_FK_INDEXES: tuple[tuple[str, str, tuple[str, ...]], ...] = (
    (
        "notifications",
        "ix_notifications_hospital_created_by_id",
        ("hospital_id", "created_by_id"),
    ),
    (
        "notifications",
        "ix_notifications_hospital_department_id",
        ("hospital_id", "department_id"),
    ),
    (
        "notifications",
        "ix_notifications_hospital_patient_id",
        ("hospital_id", "patient_id"),
    ),
    (
        "notifications",
        "ix_notifications_hospital_target_department_id",
        ("hospital_id", "target_department_id"),
    ),
    (
        "notifications",
        "ix_notifications_hospital_target_staff_profile_id",
        ("hospital_id", "target_staff_profile_id"),
    ),
)


def upgrade() -> None:
    for table_name, index_name, columns in NOTIFICATIONS_FK_INDEXES:
        op.create_index(index_name, table_name, list(columns), unique=False)


def downgrade() -> None:
    for table_name, index_name, _columns in reversed(NOTIFICATIONS_FK_INDEXES):
        op.drop_index(index_name, table_name=table_name)
