"""revenue audit event foreign key indexes

Revision ID: 202606130030
Revises: 202606130029
Create Date: 2026-06-13

Production note: for large production audit-event tables, create the
equivalent indexes with CREATE INDEX CONCURRENTLY or the online index playbook
before relying on this transactional Alembic migration during a release window.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Optional, Union

from alembic import op

revision: str = "202606130030"
down_revision: Optional[str] = "202606130029"
branch_labels: Optional[Union[str, Sequence[str]]] = None
depends_on: Optional[Union[str, Sequence[str]]] = None

REVENUE_AUDIT_EVENT_FK_INDEXES: tuple[tuple[str, str, tuple[str, ...]], ...] = (
    (
        "billing_audit_events",
        "ix_billing_audit_events_hospital_patient_created_at",
        ("hospital_id", "patient_id", "created_at"),
    ),
    (
        "billing_audit_events",
        "ix_billing_audit_events_hospital_invoice_created_at",
        ("hospital_id", "invoice_id", "created_at"),
    ),
    (
        "billing_audit_events",
        "ix_billing_audit_events_hospital_payment_created_at",
        ("hospital_id", "payment_id", "created_at"),
    ),
    (
        "billing_audit_events",
        "ix_billing_audit_events_hospital_actor_id",
        ("hospital_id", "actor_id"),
    ),
    (
        "insurance_audit_events",
        "ix_insurance_audit_events_hospital_patient_created_at",
        ("hospital_id", "patient_id", "created_at"),
    ),
    (
        "insurance_audit_events",
        "ix_insurance_audit_events_hospital_claim_created_at",
        ("hospital_id", "claim_id", "created_at"),
    ),
    (
        "insurance_audit_events",
        "ix_insurance_audit_events_hospital_policy_created_at",
        ("hospital_id", "policy_id", "created_at"),
    ),
    (
        "insurance_audit_events",
        "ix_insurance_audit_events_hospital_actor_id",
        ("hospital_id", "actor_id"),
    ),
)


def upgrade() -> None:
    for table_name, index_name, columns in REVENUE_AUDIT_EVENT_FK_INDEXES:
        op.create_index(index_name, table_name, list(columns), unique=False)


def downgrade() -> None:
    for table_name, index_name, _columns in reversed(REVENUE_AUDIT_EVENT_FK_INDEXES):
        op.drop_index(index_name, table_name=table_name)
