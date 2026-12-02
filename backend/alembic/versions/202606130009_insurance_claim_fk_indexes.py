"""insurance claim foreign key indexes

Revision ID: 202606130009
Revises: 202606130008
Create Date: 2026-06-13

Production note: for large production tables, create the equivalent indexes
with CREATE INDEX CONCURRENTLY or the online index playbook before relying on
this transactional Alembic migration during a release window.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Optional, Union

from alembic import op

revision: str = "202606130009"
down_revision: Optional[str] = "202606130008"
branch_labels: Optional[Union[str, Sequence[str]]] = None
depends_on: Optional[Union[str, Sequence[str]]] = None

INSURANCE_CLAIM_FK_INDEXES: tuple[tuple[str, str, tuple[str, ...]], ...] = (
    (
        "insurance_claims",
        "ix_insurance_claims_hospital_appointment_id",
        ("hospital_id", "appointment_id"),
    ),
    (
        "insurance_claims",
        "ix_insurance_claims_hospital_authorization_id",
        ("hospital_id", "authorization_id"),
    ),
    (
        "insurance_claims",
        "ix_insurance_claims_hospital_policy_id",
        ("hospital_id", "policy_id"),
    ),
    (
        "insurance_claims",
        "ix_insurance_claims_hospital_provider_id",
        ("hospital_id", "provider_id"),
    ),
    (
        "insurance_claims",
        "ix_insurance_claims_hospital_visit_id",
        ("hospital_id", "visit_id"),
    ),
)


def upgrade() -> None:
    for table_name, index_name, columns in INSURANCE_CLAIM_FK_INDEXES:
        op.create_index(index_name, table_name, list(columns), unique=False)


def downgrade() -> None:
    for table_name, index_name, _columns in reversed(INSURANCE_CLAIM_FK_INDEXES):
        op.drop_index(index_name, table_name=table_name)
