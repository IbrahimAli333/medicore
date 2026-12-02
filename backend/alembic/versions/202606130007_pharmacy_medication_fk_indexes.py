"""pharmacy medication foreign key indexes

Revision ID: 202606130007
Revises: 202606130006
Create Date: 2026-06-13

Production note: for large production tables, create the equivalent indexes
with CREATE INDEX CONCURRENTLY or the online index playbook before relying on
this transactional Alembic migration during a release window.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Optional, Union

from alembic import op

revision: str = "202606130007"
down_revision: Optional[str] = "202606130006"
branch_labels: Optional[Union[str, Sequence[str]]] = None
depends_on: Optional[Union[str, Sequence[str]]] = None

PHARMACY_MEDICATION_FK_INDEXES: tuple[tuple[str, str, tuple[str, ...]], ...] = (
    (
        "pharmacy_medication_orders",
        "ix_pharmacy_medication_orders_hospital_admission_id",
        ("hospital_id", "admission_id"),
    ),
    (
        "pharmacy_medication_orders",
        "ix_pharmacy_medication_orders_hospital_department_id",
        ("hospital_id", "department_id"),
    ),
    (
        "pharmacy_medication_orders",
        "ix_pharmacy_medication_orders_hospital_medication_id",
        ("hospital_id", "medication_id"),
    ),
    (
        "pharmacy_medication_orders",
        "ix_pharmacy_medication_orders_hospital_patient_id",
        ("hospital_id", "patient_id"),
    ),
    (
        "pharmacy_medication_orders",
        "ix_pharmacy_medication_orders_hospital_prescribing_provider_id",
        ("hospital_id", "prescribing_provider_id"),
    ),
    (
        "pharmacy_medication_orders",
        "ix_pharmacy_medication_orders_hospital_visit_id",
        ("hospital_id", "visit_id"),
    ),
    (
        "pharmacy_medication_warnings",
        "ix_pharmacy_medication_warnings_hospital_order_id",
        ("hospital_id", "order_id"),
    ),
    (
        "pharmacy_medication_warnings",
        "ix_pharmacy_medication_warnings_hospital_patient_id",
        ("hospital_id", "patient_id"),
    ),
    (
        "pharmacy_medication_warnings",
        "ix_pharmacy_med_warnings_hospital_related_order_id",
        ("hospital_id", "related_medication_order_id"),
    ),
)


def upgrade() -> None:
    for table_name, index_name, columns in PHARMACY_MEDICATION_FK_INDEXES:
        op.create_index(index_name, table_name, list(columns), unique=False)


def downgrade() -> None:
    for table_name, index_name, _columns in reversed(PHARMACY_MEDICATION_FK_INDEXES):
        op.drop_index(index_name, table_name=table_name)
