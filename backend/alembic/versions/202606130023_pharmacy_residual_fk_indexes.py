"""pharmacy residual foreign key indexes

Revision ID: 202606130023
Revises: 202606130022
Create Date: 2026-06-13

Production note: for large production tables, create the equivalent indexes
with CREATE INDEX CONCURRENTLY or the online index playbook before relying on
this transactional Alembic migration during a release window.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Optional, Union

from alembic import op

revision: str = "202606130023"
down_revision: Optional[str] = "202606130022"
branch_labels: Optional[Union[str, Sequence[str]]] = None
depends_on: Optional[Union[str, Sequence[str]]] = None

PHARMACY_RESIDUAL_FK_INDEXES: tuple[tuple[str, str, tuple[str, ...]], ...] = (
    (
        "pharmacy_medication_dispenses",
        "ix_pharmacy_medication_dispenses_hospital_order_id",
        ("hospital_id", "order_id"),
    ),
    (
        "pharmacy_medication_administrations",
        "ix_pharmacy_medication_administrations_hospital_order_id",
        ("hospital_id", "order_id"),
    ),
    (
        "pharmacy_medication_administrations",
        "ix_pharmacy_medication_administrations_hospital_patient_id",
        ("hospital_id", "patient_id"),
    ),
)


def upgrade() -> None:
    for table_name, index_name, columns in PHARMACY_RESIDUAL_FK_INDEXES:
        op.create_index(index_name, table_name, list(columns), unique=False)


def downgrade() -> None:
    for table_name, index_name, _columns in reversed(PHARMACY_RESIDUAL_FK_INDEXES):
        op.drop_index(index_name, table_name=table_name)
