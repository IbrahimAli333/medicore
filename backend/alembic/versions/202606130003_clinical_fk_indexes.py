"""clinical foreign key indexes

Revision ID: 202606130003
Revises: 202606130002
Create Date: 2026-06-13

Production note: for large production tables, create the equivalent indexes
with CREATE INDEX CONCURRENTLY or the online index playbook before relying on
this transactional Alembic migration during a release window.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Optional, Union

from alembic import op

revision: str = "202606130003"
down_revision: Optional[str] = "202606130002"
branch_labels: Optional[Union[str, Sequence[str]]] = None
depends_on: Optional[Union[str, Sequence[str]]] = None

CLINICAL_FK_INDEXES: tuple[tuple[str, str, tuple[str, ...]], ...] = (
    (
        "clinical_notes",
        "ix_clinical_notes_hospital_admission_id",
        ("hospital_id", "admission_id"),
    ),
    (
        "clinical_notes",
        "ix_clinical_notes_hospital_author_id",
        ("hospital_id", "author_id"),
    ),
    (
        "clinical_notes",
        "ix_clinical_notes_hospital_author_staff_profile_id",
        ("hospital_id", "author_staff_profile_id"),
    ),
    (
        "clinical_notes",
        "ix_clinical_notes_hospital_bed_id",
        ("hospital_id", "bed_id"),
    ),
    (
        "clinical_notes",
        "ix_clinical_notes_hospital_patient_id",
        ("hospital_id", "patient_id"),
    ),
    (
        "clinical_notes",
        "ix_clinical_notes_hospital_visit_id",
        ("hospital_id", "visit_id"),
    ),
    (
        "clinical_notes",
        "ix_clinical_notes_hospital_ward_id",
        ("hospital_id", "ward_id"),
    ),
    (
        "clinical_orders",
        "ix_clinical_orders_hospital_admission_id",
        ("hospital_id", "admission_id"),
    ),
    (
        "clinical_orders",
        "ix_clinical_orders_hospital_assigned_staff_profile_id",
        ("hospital_id", "assigned_staff_profile_id"),
    ),
    (
        "clinical_orders",
        "ix_clinical_orders_hospital_assigned_to_id",
        ("hospital_id", "assigned_to_id"),
    ),
    (
        "clinical_orders",
        "ix_clinical_orders_hospital_linked_imaging_order_id",
        ("hospital_id", "linked_imaging_order_id"),
    ),
    (
        "clinical_orders",
        "ix_clinical_orders_hospital_linked_inpatient_task_id",
        ("hospital_id", "linked_inpatient_task_id"),
    ),
    (
        "clinical_orders",
        "ix_clinical_orders_hospital_linked_lab_order_id",
        ("hospital_id", "linked_lab_order_id"),
    ),
    (
        "clinical_orders",
        "ix_clinical_orders_hospital_linked_medication_order_id",
        ("hospital_id", "linked_medication_order_id"),
    ),
    (
        "clinical_orders",
        "ix_clinical_orders_hospital_ordering_provider_id",
        ("hospital_id", "ordering_provider_id"),
    ),
    (
        "clinical_orders",
        "ix_clinical_orders_hospital_patient_id",
        ("hospital_id", "patient_id"),
    ),
    (
        "clinical_orders",
        "ix_clinical_orders_hospital_target_department_id",
        ("hospital_id", "target_department_id"),
    ),
    (
        "clinical_orders",
        "ix_clinical_orders_hospital_visit_id",
        ("hospital_id", "visit_id"),
    ),
)


def upgrade() -> None:
    for table_name, index_name, columns in CLINICAL_FK_INDEXES:
        op.create_index(index_name, table_name, list(columns), unique=False)


def downgrade() -> None:
    for table_name, index_name, _columns in reversed(CLINICAL_FK_INDEXES):
        op.drop_index(index_name, table_name=table_name)
