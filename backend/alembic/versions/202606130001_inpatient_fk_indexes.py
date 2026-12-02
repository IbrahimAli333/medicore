"""inpatient foreign key indexes

Revision ID: 202606130001
Revises: 202606120004
Create Date: 2026-06-13

Production note: for large production tables, create the equivalent indexes
with CREATE INDEX CONCURRENTLY or the online index playbook before relying on
this transactional Alembic migration during a release window.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Optional, Union

from alembic import op

revision: str = "202606130001"
down_revision: Optional[str] = "202606120004"
branch_labels: Optional[Union[str, Sequence[str]]] = None
depends_on: Optional[Union[str, Sequence[str]]] = None

INPATIENT_FK_INDEXES: tuple[tuple[str, str, tuple[str, ...]], ...] = (
    (
        "inpatient_admissions",
        "ix_inpatient_admissions_hospital_appointment_id",
        ("hospital_id", "appointment_id"),
    ),
    (
        "inpatient_admissions",
        "ix_inpatient_admissions_hospital_attending_physician_id",
        ("hospital_id", "attending_physician_id"),
    ),
    (
        "inpatient_admissions",
        "ix_inpatient_admissions_hospital_current_bed_id",
        ("hospital_id", "current_bed_id"),
    ),
    (
        "inpatient_admissions",
        "ix_inpatient_admissions_hospital_current_room_id",
        ("hospital_id", "current_room_id"),
    ),
    (
        "inpatient_admissions",
        "ix_inpatient_admissions_hospital_current_ward_id",
        ("hospital_id", "current_ward_id"),
    ),
    (
        "inpatient_admissions",
        "ix_inpatient_admissions_hospital_department_id",
        ("hospital_id", "department_id"),
    ),
    (
        "inpatient_admissions",
        "ix_inpatient_admissions_hospital_patient_id",
        ("hospital_id", "patient_id"),
    ),
    (
        "inpatient_admissions",
        "ix_inpatient_admissions_hospital_primary_nurse_id",
        ("hospital_id", "primary_nurse_id"),
    ),
    (
        "inpatient_admissions",
        "ix_inpatient_admissions_hospital_visit_id",
        ("hospital_id", "visit_id"),
    ),
    (
        "inpatient_bed_assignments",
        "ix_inpatient_bed_assignments_hospital_admission_id",
        ("hospital_id", "admission_id"),
    ),
    (
        "inpatient_bed_assignments",
        "ix_inpatient_bed_assignments_hospital_bed_id",
        ("hospital_id", "bed_id"),
    ),
    (
        "inpatient_bed_assignments",
        "ix_inpatient_bed_assignments_hospital_patient_id",
        ("hospital_id", "patient_id"),
    ),
    (
        "inpatient_bed_assignments",
        "ix_inpatient_bed_assignments_hospital_room_id",
        ("hospital_id", "room_id"),
    ),
    (
        "inpatient_bed_assignments",
        "ix_inpatient_bed_assignments_hospital_ward_id",
        ("hospital_id", "ward_id"),
    ),
    (
        "inpatient_bed_assignments",
        "ix_inpatient_bed_assignments_initiated_by_id",
        ("initiated_by_id",),
    ),
    (
        "inpatient_bed_assignments",
        "ix_inpatient_bed_assignments_room_id",
        ("room_id",),
    ),
    (
        "inpatient_bed_assignments",
        "ix_inpatient_bed_assignments_ward_id",
        ("ward_id",),
    ),
    (
        "inpatient_movements",
        "ix_inpatient_movements_from_bed_id",
        ("from_bed_id",),
    ),
    (
        "inpatient_movements",
        "ix_inpatient_movements_from_room_id",
        ("from_room_id",),
    ),
    (
        "inpatient_movements",
        "ix_inpatient_movements_from_ward_id",
        ("from_ward_id",),
    ),
    (
        "inpatient_movements",
        "ix_inpatient_movements_hospital_admission_id",
        ("hospital_id", "admission_id"),
    ),
    (
        "inpatient_movements",
        "ix_inpatient_movements_hospital_from_bed_id",
        ("hospital_id", "from_bed_id"),
    ),
    (
        "inpatient_movements",
        "ix_inpatient_movements_hospital_from_room_id",
        ("hospital_id", "from_room_id"),
    ),
    (
        "inpatient_movements",
        "ix_inpatient_movements_hospital_from_ward_id",
        ("hospital_id", "from_ward_id"),
    ),
    (
        "inpatient_movements",
        "ix_inpatient_movements_hospital_patient_id",
        ("hospital_id", "patient_id"),
    ),
    (
        "inpatient_movements",
        "ix_inpatient_movements_hospital_to_bed_id",
        ("hospital_id", "to_bed_id"),
    ),
    (
        "inpatient_movements",
        "ix_inpatient_movements_hospital_to_room_id",
        ("hospital_id", "to_room_id"),
    ),
    (
        "inpatient_movements",
        "ix_inpatient_movements_hospital_to_ward_id",
        ("hospital_id", "to_ward_id"),
    ),
    (
        "inpatient_movements",
        "ix_inpatient_movements_initiated_by_id",
        ("initiated_by_id",),
    ),
    (
        "inpatient_movements",
        "ix_inpatient_movements_to_bed_id",
        ("to_bed_id",),
    ),
    (
        "inpatient_movements",
        "ix_inpatient_movements_to_room_id",
        ("to_room_id",),
    ),
    (
        "inpatient_movements",
        "ix_inpatient_movements_to_ward_id",
        ("to_ward_id",),
    ),
    (
        "inpatient_transfer_requests",
        "ix_inpatient_transfer_requests_cancelled_by_id",
        ("cancelled_by_id",),
    ),
    (
        "inpatient_transfer_requests",
        "ix_inpatient_transfer_requests_completed_by_id",
        ("completed_by_id",),
    ),
    (
        "inpatient_transfer_requests",
        "ix_inpatient_transfer_requests_from_bed_id",
        ("from_bed_id",),
    ),
    (
        "inpatient_transfer_requests",
        "ix_inpatient_transfer_requests_from_room_id",
        ("from_room_id",),
    ),
    (
        "inpatient_transfer_requests",
        "ix_inpatient_transfer_requests_from_ward_id",
        ("from_ward_id",),
    ),
    (
        "inpatient_transfer_requests",
        "ix_inpatient_transfer_requests_hospital_admission_id",
        ("hospital_id", "admission_id"),
    ),
    (
        "inpatient_transfer_requests",
        "ix_inpatient_transfer_requests_hospital_from_bed_id",
        ("hospital_id", "from_bed_id"),
    ),
    (
        "inpatient_transfer_requests",
        "ix_inpatient_transfer_requests_hospital_from_ward_id",
        ("hospital_id", "from_ward_id"),
    ),
    (
        "inpatient_transfer_requests",
        "ix_inpatient_transfer_requests_hospital_requested_bed_id",
        ("hospital_id", "requested_bed_id"),
    ),
    (
        "inpatient_transfer_requests",
        "ix_inpatient_transfer_requests_hospital_requested_room_id",
        ("hospital_id", "requested_room_id"),
    ),
    (
        "inpatient_transfer_requests",
        "ix_inpatient_transfer_requests_hospital_requested_ward_id",
        ("hospital_id", "requested_ward_id"),
    ),
    (
        "inpatient_transfer_requests",
        "ix_inpatient_transfer_requests_patient_id",
        ("patient_id",),
    ),
    (
        "inpatient_transfer_requests",
        "ix_inpatient_transfer_requests_requested_bed_id",
        ("requested_bed_id",),
    ),
    (
        "inpatient_transfer_requests",
        "ix_inpatient_transfer_requests_requested_by_id",
        ("requested_by_id",),
    ),
    (
        "inpatient_transfer_requests",
        "ix_inpatient_transfer_requests_requested_room_id",
        ("requested_room_id",),
    ),
    (
        "inpatient_tasks",
        "ix_inpatient_tasks_assigned_staff_profile_id",
        ("assigned_staff_profile_id",),
    ),
    (
        "inpatient_tasks",
        "ix_inpatient_tasks_completed_by_id",
        ("completed_by_id",),
    ),
    (
        "inpatient_tasks",
        "ix_inpatient_tasks_created_by_id",
        ("created_by_id",),
    ),
    (
        "inpatient_tasks",
        "ix_inpatient_tasks_hospital_admission_id",
        ("hospital_id", "admission_id"),
    ),
    (
        "inpatient_tasks",
        "ix_inpatient_tasks_hospital_assigned_staff_profile_id",
        ("hospital_id", "assigned_staff_profile_id"),
    ),
    (
        "inpatient_tasks",
        "ix_inpatient_tasks_hospital_patient_id",
        ("hospital_id", "patient_id"),
    ),
    (
        "inpatient_tasks",
        "ix_inpatient_tasks_patient_id",
        ("patient_id",),
    ),
    (
        "inpatient_tasks",
        "ix_inpatient_tasks_updated_by_id",
        ("updated_by_id",),
    ),
    (
        "inpatient_supply_usages",
        "ix_inpatient_supply_usages_hospital_admission_id",
        ("hospital_id", "admission_id"),
    ),
    (
        "inpatient_supply_usages",
        "ix_inpatient_supply_usages_hospital_item_id",
        ("hospital_id", "item_id"),
    ),
    (
        "inpatient_supply_usages",
        "ix_inpatient_supply_usages_hospital_movement_id",
        ("hospital_id", "movement_id"),
    ),
    (
        "inpatient_supply_usages",
        "ix_inpatient_supply_usages_hospital_patient_id",
        ("hospital_id", "patient_id"),
    ),
    (
        "inpatient_supply_usages",
        "ix_inpatient_supply_usages_hospital_stock_location_id",
        ("hospital_id", "stock_location_id"),
    ),
    (
        "inpatient_supply_usages",
        "ix_inpatient_supply_usages_hospital_stock_lot_id",
        ("hospital_id", "stock_lot_id"),
    ),
    (
        "inpatient_supply_usages",
        "ix_inpatient_supply_usages_hospital_ward_id",
        ("hospital_id", "ward_id"),
    ),
    (
        "inpatient_supply_usages",
        "ix_inpatient_supply_usages_movement_id",
        ("movement_id",),
    ),
    (
        "inpatient_supply_usages",
        "ix_inpatient_supply_usages_patient_id",
        ("patient_id",),
    ),
    (
        "inpatient_supply_usages",
        "ix_inpatient_supply_usages_stock_location_id",
        ("stock_location_id",),
    ),
    (
        "inpatient_supply_usages",
        "ix_inpatient_supply_usages_stock_lot_id",
        ("stock_lot_id",),
    ),
    (
        "inpatient_supply_usages",
        "ix_inpatient_supply_usages_used_by_id",
        ("used_by_id",),
    ),
)


def upgrade() -> None:
    for table_name, index_name, columns in INPATIENT_FK_INDEXES:
        op.create_index(index_name, table_name, list(columns), unique=False)


def downgrade() -> None:
    for table_name, index_name, _columns in reversed(INPATIENT_FK_INDEXES):
        op.drop_index(index_name, table_name=table_name)
