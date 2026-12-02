"""imaging foreign key indexes

Revision ID: 202606130006
Revises: 202606130005
Create Date: 2026-06-13

Production note: for large production tables, create the equivalent indexes
with CREATE INDEX CONCURRENTLY or the online index playbook before relying on
this transactional Alembic migration during a release window.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Optional, Union

from alembic import op

revision: str = "202606130006"
down_revision: Optional[str] = "202606130005"
branch_labels: Optional[Union[str, Sequence[str]]] = None
depends_on: Optional[Union[str, Sequence[str]]] = None

IMAGING_FK_INDEXES: tuple[tuple[str, str, tuple[str, ...]], ...] = (
    (
        "imaging_orders",
        "ix_imaging_orders_hospital_assigned_radiologist_id",
        ("hospital_id", "assigned_radiologist_id"),
    ),
    (
        "imaging_orders",
        "ix_imaging_orders_hospital_department_id",
        ("hospital_id", "department_id"),
    ),
    (
        "imaging_orders",
        "ix_imaging_orders_hospital_modality_id",
        ("hospital_id", "modality_id"),
    ),
    (
        "imaging_orders",
        "ix_imaging_orders_hospital_ordering_provider_id",
        ("hospital_id", "ordering_provider_id"),
    ),
    (
        "imaging_orders",
        "ix_imaging_orders_hospital_patient_id",
        ("hospital_id", "patient_id"),
    ),
    (
        "imaging_orders",
        "ix_imaging_orders_hospital_technologist_id",
        ("hospital_id", "technologist_id"),
    ),
    (
        "imaging_orders",
        "ix_imaging_orders_hospital_visit_id",
        ("hospital_id", "visit_id"),
    ),
    (
        "imaging_reports",
        "ix_imaging_reports_hospital_order_id",
        ("hospital_id", "order_id"),
    ),
    (
        "imaging_critical_findings",
        "ix_imaging_critical_findings_hospital_order_id",
        ("hospital_id", "order_id"),
    ),
    (
        "imaging_critical_findings",
        "ix_imaging_critical_findings_hospital_patient_id",
        ("hospital_id", "patient_id"),
    ),
    (
        "imaging_critical_findings",
        "ix_imaging_critical_findings_hospital_report_id",
        ("hospital_id", "report_id"),
    ),
)


def upgrade() -> None:
    for table_name, index_name, columns in IMAGING_FK_INDEXES:
        op.create_index(index_name, table_name, list(columns), unique=False)


def downgrade() -> None:
    for table_name, index_name, _columns in reversed(IMAGING_FK_INDEXES):
        op.drop_index(index_name, table_name=table_name)
