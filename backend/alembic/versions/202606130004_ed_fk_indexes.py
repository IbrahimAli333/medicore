"""emergency department foreign key indexes

Revision ID: 202606130004
Revises: 202606130003
Create Date: 2026-06-13

Production note: for large production tables, create the equivalent indexes
with CREATE INDEX CONCURRENTLY or the online index playbook before relying on
this transactional Alembic migration during a release window.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Optional, Union

from alembic import op

revision: str = "202606130004"
down_revision: Optional[str] = "202606130003"
branch_labels: Optional[Union[str, Sequence[str]]] = None
depends_on: Optional[Union[str, Sequence[str]]] = None

ED_FK_INDEXES: tuple[tuple[str, str, tuple[str, ...]], ...] = (
    (
        "ed_encounters",
        "ix_ed_encounters_hospital_acuity_level_id",
        ("hospital_id", "acuity_level_id"),
    ),
    (
        "ed_encounters",
        "ix_ed_encounters_hospital_department_id",
        ("hospital_id", "department_id"),
    ),
    (
        "ed_encounters",
        "ix_ed_encounters_hospital_destination_department_id",
        ("hospital_id", "destination_department_id"),
    ),
    (
        "ed_encounters",
        "ix_ed_encounters_hospital_inpatient_admission_id",
        ("hospital_id", "inpatient_admission_id"),
    ),
    (
        "ed_encounters",
        "ix_ed_encounters_hospital_patient_id",
        ("hospital_id", "patient_id"),
    ),
    (
        "ed_encounters",
        "ix_ed_encounters_hospital_room_id",
        ("hospital_id", "room_id"),
    ),
    (
        "ed_encounters",
        "ix_ed_encounters_hospital_visit_id",
        ("hospital_id", "visit_id"),
    ),
    (
        "ed_room_assignments",
        "ix_ed_room_assignments_hospital_encounter_id",
        ("hospital_id", "encounter_id"),
    ),
    (
        "ed_room_assignments",
        "ix_ed_room_assignments_hospital_room_id",
        ("hospital_id", "room_id"),
    ),
    (
        "ed_supply_usages",
        "ix_ed_supply_usages_hospital_encounter_id",
        ("hospital_id", "encounter_id"),
    ),
    (
        "ed_supply_usages",
        "ix_ed_supply_usages_hospital_item_id",
        ("hospital_id", "item_id"),
    ),
    (
        "ed_supply_usages",
        "ix_ed_supply_usages_hospital_location_id",
        ("hospital_id", "location_id"),
    ),
    (
        "ed_supply_usages",
        "ix_ed_supply_usages_hospital_patient_id",
        ("hospital_id", "patient_id"),
    ),
    (
        "ed_supply_usages",
        "ix_ed_supply_usages_hospital_stock_lot_id",
        ("hospital_id", "stock_lot_id"),
    ),
    (
        "ed_escalation_events",
        "ix_ed_escalation_events_hospital_department_id",
        ("hospital_id", "department_id"),
    ),
    (
        "ed_escalation_events",
        "ix_ed_escalation_events_hospital_encounter_id",
        ("hospital_id", "encounter_id"),
    ),
    (
        "ed_escalation_events",
        "ix_ed_escalation_events_hospital_patient_id",
        ("hospital_id", "patient_id"),
    ),
)


def upgrade() -> None:
    for table_name, index_name, columns in ED_FK_INDEXES:
        op.create_index(index_name, table_name, list(columns), unique=False)


def downgrade() -> None:
    for table_name, index_name, _columns in reversed(ED_FK_INDEXES):
        op.drop_index(index_name, table_name=table_name)
