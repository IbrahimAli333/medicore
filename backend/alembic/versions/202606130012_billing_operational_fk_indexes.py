"""billing operational foreign key indexes

Revision ID: 202606130012
Revises: 202606130011
Create Date: 2026-06-13

Production note: for large production tables, create the equivalent indexes
with CREATE INDEX CONCURRENTLY or the online index playbook before relying on
this transactional Alembic migration during a release window.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Optional, Union

from alembic import op

revision: str = "202606130012"
down_revision: Optional[str] = "202606130011"
branch_labels: Optional[Union[str, Sequence[str]]] = None
depends_on: Optional[Union[str, Sequence[str]]] = None

BILLING_OPERATIONAL_FK_INDEXES: tuple[tuple[str, str, tuple[str, ...]], ...] = (
    (
        "billing_invoices",
        "ix_billing_invoices_hospital_appointment_id",
        ("hospital_id", "appointment_id"),
    ),
    (
        "billing_invoices",
        "ix_billing_invoices_hospital_insurance_claim_id",
        ("hospital_id", "insurance_claim_id"),
    ),
    (
        "billing_invoices",
        "ix_billing_invoices_hospital_visit_id",
        ("hospital_id", "visit_id"),
    ),
    (
        "billing_line_items",
        "ix_billing_line_items_hospital_invoice_id",
        ("hospital_id", "invoice_id"),
    ),
    (
        "billing_line_items",
        "ix_billing_line_items_hospital_visit_id",
        ("hospital_id", "visit_id"),
    ),
    (
        "billing_payments",
        "ix_billing_payments_hospital_invoice_id",
        ("hospital_id", "invoice_id"),
    ),
    (
        "billing_payments",
        "ix_billing_payments_hospital_patient_id",
        ("hospital_id", "patient_id"),
    ),
)


def upgrade() -> None:
    for table_name, index_name, columns in BILLING_OPERATIONAL_FK_INDEXES:
        op.create_index(index_name, table_name, list(columns), unique=False)


def downgrade() -> None:
    for table_name, index_name, _columns in reversed(BILLING_OPERATIONAL_FK_INDEXES):
        op.drop_index(index_name, table_name=table_name)
