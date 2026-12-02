"""staff scope foreign key indexes

Revision ID: 202606130021
Revises: 202606130020
Create Date: 2026-06-13

Production note: for large production tables, create the equivalent indexes
with CREATE INDEX CONCURRENTLY or the online index playbook before relying on
this transactional Alembic migration during a release window.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Optional, Union

from alembic import op

revision: str = "202606130021"
down_revision: Optional[str] = "202606130020"
branch_labels: Optional[Union[str, Sequence[str]]] = None
depends_on: Optional[Union[str, Sequence[str]]] = None

STAFF_SCOPE_FK_INDEXES: tuple[tuple[str, str, tuple[str, ...]], ...] = (
    (
        "staff_profiles",
        "ix_staff_profiles_hospital_department_id",
        ("hospital_id", "department_id"),
    ),
    (
        "staff_module_assignments",
        "ix_staff_module_assignments_hospital_staff_profile_id",
        ("hospital_id", "staff_profile_id"),
    ),
    (
        "staff_patient_assignments",
        "ix_staff_patient_assignments_hospital_patient_id",
        ("hospital_id", "patient_id"),
    ),
    (
        "staff_patient_assignments",
        "ix_staff_patient_assignments_hospital_staff_profile_id",
        ("hospital_id", "staff_profile_id"),
    ),
)


def upgrade() -> None:
    for table_name, index_name, columns in STAFF_SCOPE_FK_INDEXES:
        op.create_index(index_name, table_name, list(columns), unique=False)


def downgrade() -> None:
    for table_name, index_name, _columns in reversed(STAFF_SCOPE_FK_INDEXES):
        op.drop_index(index_name, table_name=table_name)
