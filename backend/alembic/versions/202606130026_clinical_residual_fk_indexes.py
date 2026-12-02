"""clinical residual foreign key indexes

Revision ID: 202606130026
Revises: 202606130025
Create Date: 2026-06-13

Production note: for large production tables, create the equivalent indexes
with CREATE INDEX CONCURRENTLY or the online index playbook before relying on
this transactional Alembic migration during a release window.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Optional, Union

from alembic import op

revision: str = "202606130026"
down_revision: Optional[str] = "202606130025"
branch_labels: Optional[Union[str, Sequence[str]]] = None
depends_on: Optional[Union[str, Sequence[str]]] = None

CLINICAL_RESIDUAL_FK_INDEXES: tuple[tuple[str, str, tuple[str, ...]], ...] = (
    (
        "clinical_note_addenda",
        "ix_clinical_note_addenda_hospital_note_id",
        ("hospital_id", "note_id"),
    ),
    (
        "clinical_note_revisions",
        "ix_clinical_note_revisions_hospital_note_id",
        ("hospital_id", "note_id"),
    ),
    (
        "clinical_discharge_summaries",
        "ix_clinical_discharge_summaries_hospital_patient_id",
        ("hospital_id", "patient_id"),
    ),
    (
        "clinical_discharge_summaries",
        "ix_clinical_discharge_summaries_hospital_admission_id",
        ("hospital_id", "admission_id"),
    ),
)


def upgrade() -> None:
    for table_name, index_name, columns in CLINICAL_RESIDUAL_FK_INDEXES:
        op.create_index(index_name, table_name, list(columns), unique=False)


def downgrade() -> None:
    for table_name, index_name, _columns in reversed(CLINICAL_RESIDUAL_FK_INDEXES):
        op.drop_index(index_name, table_name=table_name)
