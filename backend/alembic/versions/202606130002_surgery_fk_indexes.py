"""surgery foreign key indexes

Revision ID: 202606130002
Revises: 202606130001
Create Date: 2026-06-13

Production note: for large production tables, create the equivalent indexes
with CREATE INDEX CONCURRENTLY or the online index playbook before relying on
this transactional Alembic migration during a release window.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Optional, Union

from alembic import op

revision: str = "202606130002"
down_revision: Optional[str] = "202606130001"
branch_labels: Optional[Union[str, Sequence[str]]] = None
depends_on: Optional[Union[str, Sequence[str]]] = None

SURGERY_FK_INDEXES: tuple[tuple[str, str, tuple[str, ...]], ...] = (
    (
        "or_rooms",
        "ix_or_rooms_hospital_department_id",
        ("hospital_id", "department_id"),
    ),
    (
        "or_rooms",
        "ix_or_rooms_hospital_stock_location_id",
        ("hospital_id", "stock_location_id"),
    ),
    (
        "surgical_cases",
        "ix_surgical_cases_anesthesiologist_id",
        ("anesthesiologist_id",),
    ),
    (
        "surgical_cases",
        "ix_surgical_cases_hospital_admission_id",
        ("hospital_id", "admission_id"),
    ),
    (
        "surgical_cases",
        "ix_surgical_cases_hospital_anesthesiologist_id",
        ("hospital_id", "anesthesiologist_id"),
    ),
    (
        "surgical_cases",
        "ix_surgical_cases_hospital_assistant_surgeon_id",
        ("hospital_id", "assistant_surgeon_id"),
    ),
    (
        "surgical_cases",
        "ix_surgical_cases_hospital_circulating_nurse_id",
        ("hospital_id", "circulating_nurse_id"),
    ),
    (
        "surgical_cases",
        "ix_surgical_cases_hospital_department_id",
        ("hospital_id", "department_id"),
    ),
    (
        "surgical_cases",
        "ix_surgical_cases_hospital_destination_department_id",
        ("hospital_id", "destination_department_id"),
    ),
    (
        "surgical_cases",
        "ix_surgical_cases_hospital_ed_encounter_id",
        ("hospital_id", "ed_encounter_id"),
    ),
    (
        "surgical_cases",
        "ix_surgical_cases_hospital_inpatient_admission_id",
        ("hospital_id", "inpatient_admission_id"),
    ),
    (
        "surgical_cases",
        "ix_surgical_cases_hospital_or_technician_id",
        ("hospital_id", "or_technician_id"),
    ),
    (
        "surgical_cases",
        "ix_surgical_cases_hospital_patient_id",
        ("hospital_id", "patient_id"),
    ),
    (
        "surgical_cases",
        "ix_surgical_cases_hospital_room_id",
        ("hospital_id", "room_id"),
    ),
    (
        "surgical_cases",
        "ix_surgical_cases_hospital_scrub_nurse_id",
        ("hospital_id", "scrub_nurse_id"),
    ),
    (
        "surgical_cases",
        "ix_surgical_cases_hospital_surgeon_id",
        ("hospital_id", "surgeon_id"),
    ),
    (
        "surgical_cases",
        "ix_surgical_cases_hospital_visit_id",
        ("hospital_id", "visit_id"),
    ),
    (
        "surgical_checklists",
        "ix_surgical_checklists_hospital_case_id",
        ("hospital_id", "case_id"),
    ),
    (
        "surgical_supply_usages",
        "ix_surgical_supply_usages_hospital_case_id",
        ("hospital_id", "case_id"),
    ),
    (
        "surgical_supply_usages",
        "ix_surgical_supply_usages_hospital_item_id",
        ("hospital_id", "item_id"),
    ),
    (
        "surgical_supply_usages",
        "ix_surgical_supply_usages_hospital_location_id",
        ("hospital_id", "location_id"),
    ),
    (
        "surgical_supply_usages",
        "ix_surgical_supply_usages_hospital_patient_id",
        ("hospital_id", "patient_id"),
    ),
    (
        "surgical_supply_usages",
        "ix_surgical_supply_usages_hospital_stock_lot_id",
        ("hospital_id", "stock_lot_id"),
    ),
    (
        "anesthesia_events",
        "ix_anesthesia_events_hospital_case_id",
        ("hospital_id", "case_id"),
    ),
    (
        "surgical_complications",
        "ix_surgical_complications_hospital_case_id",
        ("hospital_id", "case_id"),
    ),
)


def upgrade() -> None:
    for table_name, index_name, columns in SURGERY_FK_INDEXES:
        op.create_index(index_name, table_name, list(columns), unique=False)


def downgrade() -> None:
    for table_name, index_name, _columns in reversed(SURGERY_FK_INDEXES):
        op.drop_index(index_name, table_name=table_name)
