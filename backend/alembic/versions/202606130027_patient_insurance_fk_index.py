"""patient insurance foreign key index

Revision ID: 202606130027
Revises: 202606130026
Create Date: 2026-06-13

Production note: for large production tables, create the equivalent index
with CREATE INDEX CONCURRENTLY or the online index playbook before relying on
this transactional Alembic migration during a release window.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Optional, Union

from alembic import op

revision: str = "202606130027"
down_revision: Optional[str] = "202606130026"
branch_labels: Optional[Union[str, Sequence[str]]] = None
depends_on: Optional[Union[str, Sequence[str]]] = None

PATIENT_INSURANCE_FK_INDEXES: tuple[tuple[str, str, tuple[str, ...]], ...] = (
    (
        "patients",
        "ix_patients_hospital_insurance_company_id",
        ("hospital_id", "insurance_company_id"),
    ),
)


def upgrade() -> None:
    for table_name, index_name, columns in PATIENT_INSURANCE_FK_INDEXES:
        op.create_index(index_name, table_name, list(columns), unique=False)


def downgrade() -> None:
    for table_name, index_name, _columns in reversed(PATIENT_INSURANCE_FK_INDEXES):
        op.drop_index(index_name, table_name=table_name)
