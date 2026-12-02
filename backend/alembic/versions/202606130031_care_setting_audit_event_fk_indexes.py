"""care-setting audit event foreign key indexes

Revision ID: 202606130031
Revises: 202606130030
Create Date: 2026-06-13

Production note: for large production audit-event tables, create the
equivalent indexes with CREATE INDEX CONCURRENTLY or the online index playbook
before relying on this transactional Alembic migration during a release window.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Optional, Union

from alembic import op

revision: str = "202606130031"
down_revision: Optional[str] = "202606130030"
branch_labels: Optional[Union[str, Sequence[str]]] = None
depends_on: Optional[Union[str, Sequence[str]]] = None

CARE_SETTING_AUDIT_EVENT_FK_INDEXES: tuple[tuple[str, str, tuple[str, ...]], ...] = (
    (
        "clinical_audit_events",
        "ix_clinical_audit_events_hospital_patient_created_at",
        ("hospital_id", "patient_id", "created_at"),
    ),
    (
        "clinical_audit_events",
        "ix_clinical_audit_events_hospital_admission_created_at",
        ("hospital_id", "admission_id", "created_at"),
    ),
    (
        "clinical_audit_events",
        "ix_clinical_audit_events_hospital_actor_id",
        ("hospital_id", "actor_id"),
    ),
    (
        "clinical_audit_events",
        "ix_clinical_audit_events_hospital_visit_id",
        ("hospital_id", "visit_id"),
    ),
    (
        "ed_audit_events",
        "ix_ed_audit_events_hospital_encounter_created_at",
        ("hospital_id", "encounter_id", "created_at"),
    ),
    (
        "ed_audit_events",
        "ix_ed_audit_events_hospital_patient_created_at",
        ("hospital_id", "patient_id", "created_at"),
    ),
    (
        "ed_audit_events",
        "ix_ed_audit_events_hospital_actor_id",
        ("hospital_id", "actor_id"),
    ),
    (
        "ed_audit_events",
        "ix_ed_audit_events_hospital_department_id",
        ("hospital_id", "department_id"),
    ),
    (
        "surgery_audit_events",
        "ix_surgery_audit_events_hospital_case_created_at",
        ("hospital_id", "case_id", "created_at"),
    ),
    (
        "surgery_audit_events",
        "ix_surgery_audit_events_hospital_patient_created_at",
        ("hospital_id", "patient_id", "created_at"),
    ),
    (
        "surgery_audit_events",
        "ix_surgery_audit_events_hospital_actor_id",
        ("hospital_id", "actor_id"),
    ),
    (
        "surgery_audit_events",
        "ix_surgery_audit_events_hospital_department_id",
        ("hospital_id", "department_id"),
    ),
)


def upgrade() -> None:
    for table_name, index_name, columns in CARE_SETTING_AUDIT_EVENT_FK_INDEXES:
        op.create_index(index_name, table_name, list(columns), unique=False)


def downgrade() -> None:
    for table_name, index_name, _columns in reversed(CARE_SETTING_AUDIT_EVENT_FK_INDEXES):
        op.drop_index(index_name, table_name=table_name)
