"""inpatient care team vitals foreign key indexes

Revision ID: 202606130018
Revises: 202606130017
Create Date: 2026-06-13

Production note: for large production tables, create the equivalent indexes
with CREATE INDEX CONCURRENTLY or the online index playbook before relying on
this transactional Alembic migration during a release window.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Optional, Union

from alembic import op

revision: str = "202606130018"
down_revision: Optional[str] = "202606130017"
branch_labels: Optional[Union[str, Sequence[str]]] = None
depends_on: Optional[Union[str, Sequence[str]]] = None

INPATIENT_CARE_TEAM_VITALS_FK_INDEXES: tuple[tuple[str, str, tuple[str, ...]], ...] = (
    (
        "inpatient_care_team_assignments",
        "ix_inpatient_care_team_assignments_assigned_by_id",
        ("assigned_by_id",),
    ),
    (
        "inpatient_care_team_assignments",
        "ix_inpatient_care_team_assignments_hospital_admission_id",
        ("hospital_id", "admission_id"),
    ),
    (
        "inpatient_care_team_assignments",
        "ix_inpatient_care_team_assignments_hospital_staff_profile_id",
        ("hospital_id", "staff_profile_id"),
    ),
    (
        "inpatient_vital_signs",
        "ix_inpatient_vital_signs_hospital_admission_id",
        ("hospital_id", "admission_id"),
    ),
    (
        "inpatient_vital_signs",
        "ix_inpatient_vital_signs_hospital_patient_id",
        ("hospital_id", "patient_id"),
    ),
    (
        "inpatient_vital_signs",
        "ix_inpatient_vital_signs_recorded_by_id",
        ("recorded_by_id",),
    ),
)


def upgrade() -> None:
    for table_name, index_name, columns in INPATIENT_CARE_TEAM_VITALS_FK_INDEXES:
        op.create_index(index_name, table_name, list(columns), unique=False)


def downgrade() -> None:
    for table_name, index_name, _columns in reversed(INPATIENT_CARE_TEAM_VITALS_FK_INDEXES):
        op.drop_index(index_name, table_name=table_name)
