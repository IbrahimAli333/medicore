"""lab residual foreign key indexes

Revision ID: 202606130022
Revises: 202606130021
Create Date: 2026-06-13

Production note: for large production tables, create the equivalent indexes
with CREATE INDEX CONCURRENTLY or the online index playbook before relying on
this transactional Alembic migration during a release window.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Optional, Union

from alembic import op

revision: str = "202606130022"
down_revision: Optional[str] = "202606130021"
branch_labels: Optional[Union[str, Sequence[str]]] = None
depends_on: Optional[Union[str, Sequence[str]]] = None

LAB_RESIDUAL_FK_INDEXES: tuple[tuple[str, str, tuple[str, ...]], ...] = (
    (
        "lab_order_tests",
        "ix_lab_order_tests_hospital_catalog_test_id",
        ("hospital_id", "catalog_test_id"),
    ),
    (
        "lab_order_tests",
        "ix_lab_order_tests_hospital_order_id",
        ("hospital_id", "order_id"),
    ),
    (
        "lab_specimens",
        "ix_lab_specimens_hospital_order_id",
        ("hospital_id", "order_id"),
    ),
    (
        "lab_results",
        "ix_lab_results_hospital_order_id",
        ("hospital_id", "order_id"),
    ),
    (
        "lab_results",
        "ix_lab_results_hospital_order_test_id",
        ("hospital_id", "order_test_id"),
    ),
    (
        "lab_critical_acknowledgements",
        "ix_lab_critical_acknowledgements_hospital_result_id",
        ("hospital_id", "result_id"),
    ),
)


def upgrade() -> None:
    for table_name, index_name, columns in LAB_RESIDUAL_FK_INDEXES:
        op.create_index(index_name, table_name, list(columns), unique=False)


def downgrade() -> None:
    for table_name, index_name, _columns in reversed(LAB_RESIDUAL_FK_INDEXES):
        op.drop_index(index_name, table_name=table_name)
