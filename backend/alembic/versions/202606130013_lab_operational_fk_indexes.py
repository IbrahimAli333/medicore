"""lab operational foreign key indexes

Revision ID: 202606130013
Revises: 202606130012
Create Date: 2026-06-13

Production note: for large production tables, create the equivalent indexes
with CREATE INDEX CONCURRENTLY or the online index playbook before relying on
this transactional Alembic migration during a release window.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Optional, Union

from alembic import op

revision: str = "202606130013"
down_revision: Optional[str] = "202606130012"
branch_labels: Optional[Union[str, Sequence[str]]] = None
depends_on: Optional[Union[str, Sequence[str]]] = None

LAB_OPERATIONAL_FK_INDEXES: tuple[tuple[str, str, tuple[str, ...]], ...] = (
    (
        "lab_orders",
        "ix_lab_orders_hospital_department_id",
        ("hospital_id", "department_id"),
    ),
    (
        "lab_orders",
        "ix_lab_orders_hospital_ordering_provider_id",
        ("hospital_id", "ordering_provider_id"),
    ),
    (
        "lab_orders",
        "ix_lab_orders_hospital_patient_id",
        ("hospital_id", "patient_id"),
    ),
    (
        "lab_orders",
        "ix_lab_orders_hospital_visit_id",
        ("hospital_id", "visit_id"),
    ),
)


def upgrade() -> None:
    for table_name, index_name, columns in LAB_OPERATIONAL_FK_INDEXES:
        op.create_index(index_name, table_name, list(columns), unique=False)


def downgrade() -> None:
    for table_name, index_name, _columns in reversed(LAB_OPERATIONAL_FK_INDEXES):
        op.drop_index(index_name, table_name=table_name)
