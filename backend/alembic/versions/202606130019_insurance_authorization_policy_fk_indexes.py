"""insurance authorization policy foreign key indexes

Revision ID: 202606130019
Revises: 202606130018
Create Date: 2026-06-13

Production note: for large production tables, create the equivalent indexes
with CREATE INDEX CONCURRENTLY or the online index playbook before relying on
this transactional Alembic migration during a release window.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Optional, Union

from alembic import op

revision: str = "202606130019"
down_revision: Optional[str] = "202606130018"
branch_labels: Optional[Union[str, Sequence[str]]] = None
depends_on: Optional[Union[str, Sequence[str]]] = None

INSURANCE_AUTHORIZATION_POLICY_FK_INDEXES: tuple[tuple[str, str, tuple[str, ...]], ...] = (
    (
        "insurance_authorizations",
        "ix_insurance_authorizations_hospital_appointment_id",
        ("hospital_id", "appointment_id"),
    ),
    (
        "insurance_authorizations",
        "ix_insurance_authorizations_hospital_policy_id",
        ("hospital_id", "policy_id"),
    ),
    (
        "insurance_authorizations",
        "ix_insurance_authorizations_hospital_visit_id",
        ("hospital_id", "visit_id"),
    ),
    (
        "patient_insurance_policies",
        "ix_patient_insurance_policies_hospital_provider_id",
        ("hospital_id", "provider_id"),
    ),
)


def upgrade() -> None:
    for table_name, index_name, columns in INSURANCE_AUTHORIZATION_POLICY_FK_INDEXES:
        op.create_index(index_name, table_name, list(columns), unique=False)


def downgrade() -> None:
    for table_name, index_name, _columns in reversed(INSURANCE_AUTHORIZATION_POLICY_FK_INDEXES):
        op.drop_index(index_name, table_name=table_name)
