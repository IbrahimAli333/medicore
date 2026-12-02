"""clinical care plan foreign key indexes

Revision ID: 202606130016
Revises: 202606130015
Create Date: 2026-06-13

Production note: for large production tables, create the equivalent indexes
with CREATE INDEX CONCURRENTLY or the online index playbook before relying on
this transactional Alembic migration during a release window.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Optional, Union

from alembic import op

revision: str = "202606130016"
down_revision: Optional[str] = "202606130015"
branch_labels: Optional[Union[str, Sequence[str]]] = None
depends_on: Optional[Union[str, Sequence[str]]] = None

CLINICAL_CARE_PLAN_FK_INDEXES: tuple[tuple[str, str, tuple[str, ...]], ...] = (
    (
        "clinical_care_plans",
        "ix_clinical_care_plans_hospital_admission_id",
        ("hospital_id", "admission_id"),
    ),
    (
        "clinical_care_plans",
        "ix_clinical_care_plans_hospital_patient_id",
        ("hospital_id", "patient_id"),
    ),
    (
        "clinical_care_plans",
        "ix_clinical_care_plans_hospital_visit_id",
        ("hospital_id", "visit_id"),
    ),
    (
        "clinical_care_plan_goals",
        "ix_clinical_care_plan_goals_hospital_care_plan_id",
        ("hospital_id", "care_plan_id"),
    ),
    (
        "clinical_care_plan_interventions",
        "ix_clinical_care_plan_interventions_hospital_care_plan_id",
        ("hospital_id", "care_plan_id"),
    ),
    (
        "clinical_care_plan_progress",
        "ix_clinical_care_plan_progress_hospital_care_plan_id",
        ("hospital_id", "care_plan_id"),
    ),
)


def upgrade() -> None:
    for table_name, index_name, columns in CLINICAL_CARE_PLAN_FK_INDEXES:
        op.create_index(index_name, table_name, list(columns), unique=False)


def downgrade() -> None:
    for table_name, index_name, _columns in reversed(CLINICAL_CARE_PLAN_FK_INDEXES):
        op.drop_index(index_name, table_name=table_name)
