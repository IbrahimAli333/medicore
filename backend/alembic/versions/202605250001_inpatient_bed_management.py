"""inpatient stasionar bed management

Revision ID: 202605250001
Revises: 202605240005
Create Date: 2026-05-25
"""

from __future__ import annotations

import uuid
from collections.abc import Sequence
from typing import Optional, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "202605250001"
down_revision: Optional[str] = "202605240005"
branch_labels: Optional[Union[str, Sequence[str]]] = None
depends_on: Optional[Union[str, Sequence[str]]] = None


UUID_COL = postgresql.UUID(as_uuid=True)


def _user_fk(column: str) -> sa.ForeignKeyConstraint:
    return sa.ForeignKeyConstraint([column], ["users.id"], ondelete="SET NULL")


def upgrade() -> None:
    op.create_table(
        "inpatient_wards",
        sa.Column("id", UUID_COL, nullable=False),
        sa.Column("name", sa.String(length=255), nullable=False),
        sa.Column("code", sa.String(length=80), nullable=False),
        sa.Column("department_id", UUID_COL, nullable=True),
        sa.Column("stock_location_id", UUID_COL, nullable=True),
        sa.Column("care_setting", sa.String(length=50), nullable=False),
        sa.Column("floor", sa.String(length=80), nullable=True),
        sa.Column("specialty", sa.String(length=120), nullable=True),
        sa.Column("gender_restriction", sa.String(length=40), nullable=True),
        sa.Column("is_icu", sa.Boolean(), nullable=False),
        sa.Column("isolation_capable", sa.Boolean(), nullable=False),
        sa.Column("status", sa.String(length=50), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("created_by_id", UUID_COL, nullable=True),
        sa.Column("updated_by_id", UUID_COL, nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["created_by_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["department_id"], ["departments.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["stock_location_id"], ["inventory_stock_locations.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["updated_by_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("code", name="uq_inpatient_wards_code"),
    )
    op.create_index("ix_inpatient_wards_department_active", "inpatient_wards", ["department_id", "is_active"])
    op.create_index("ix_inpatient_wards_care_icu", "inpatient_wards", ["care_setting", "is_icu"])
    op.create_index("ix_inpatient_wards_status_active", "inpatient_wards", ["status", "is_active"])
    for column in ("name", "code", "floor", "specialty", "gender_restriction", "created_by_id", "updated_by_id", "stock_location_id"):
        op.create_index(op.f(f"ix_inpatient_wards_{column}"), "inpatient_wards", [column])

    op.create_table(
        "inpatient_rooms",
        sa.Column("id", UUID_COL, nullable=False),
        sa.Column("ward_id", UUID_COL, nullable=False),
        sa.Column("room_number", sa.String(length=80), nullable=False),
        sa.Column("name", sa.String(length=255), nullable=True),
        sa.Column("room_type", sa.String(length=50), nullable=False),
        sa.Column("gender_restriction", sa.String(length=40), nullable=True),
        sa.Column("is_icu", sa.Boolean(), nullable=False),
        sa.Column("isolation_capable", sa.Boolean(), nullable=False),
        sa.Column("status", sa.String(length=50), nullable=False),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("created_by_id", UUID_COL, nullable=True),
        sa.Column("updated_by_id", UUID_COL, nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["created_by_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["updated_by_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["ward_id"], ["inpatient_wards.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("ward_id", "room_number", name="uq_inpatient_rooms_ward_number"),
    )
    op.create_index("ix_inpatient_rooms_ward_status", "inpatient_rooms", ["ward_id", "status"])
    op.create_index("ix_inpatient_rooms_type_status", "inpatient_rooms", ["room_type", "status"])
    for column in ("room_number", "gender_restriction", "created_by_id", "updated_by_id"):
        op.create_index(op.f(f"ix_inpatient_rooms_{column}"), "inpatient_rooms", [column])

    op.create_table(
        "inpatient_beds",
        sa.Column("id", UUID_COL, nullable=False),
        sa.Column("ward_id", UUID_COL, nullable=False),
        sa.Column("room_id", UUID_COL, nullable=False),
        sa.Column("bed_number", sa.String(length=80), nullable=False),
        sa.Column("label", sa.String(length=120), nullable=True),
        sa.Column("bed_type", sa.String(length=50), nullable=False),
        sa.Column("status", sa.String(length=50), nullable=False),
        sa.Column("gender_restriction", sa.String(length=40), nullable=True),
        sa.Column("is_icu", sa.Boolean(), nullable=False),
        sa.Column("isolation", sa.Boolean(), nullable=False),
        sa.Column("out_of_service_reason", sa.Text(), nullable=True),
        sa.Column("last_cleaned_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("created_by_id", UUID_COL, nullable=True),
        sa.Column("updated_by_id", UUID_COL, nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["created_by_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["room_id"], ["inpatient_rooms.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["updated_by_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["ward_id"], ["inpatient_wards.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("room_id", "bed_number", name="uq_inpatient_beds_room_number"),
    )
    op.create_index("ix_inpatient_beds_ward_status", "inpatient_beds", ["ward_id", "status"])
    op.create_index("ix_inpatient_beds_room_status", "inpatient_beds", ["room_id", "status"])
    op.create_index("ix_inpatient_beds_icu_isolation", "inpatient_beds", ["is_icu", "isolation"])
    for column in ("bed_number", "bed_type", "status", "gender_restriction", "last_cleaned_at", "created_by_id", "updated_by_id"):
        op.create_index(op.f(f"ix_inpatient_beds_{column}"), "inpatient_beds", [column])

    op.create_table(
        "inpatient_admissions",
        sa.Column("id", UUID_COL, nullable=False),
        sa.Column("admission_number", sa.String(length=80), nullable=False),
        sa.Column("patient_id", UUID_COL, nullable=False),
        sa.Column("visit_id", UUID_COL, nullable=True),
        sa.Column("appointment_id", UUID_COL, nullable=True),
        sa.Column("department_id", UUID_COL, nullable=True),
        sa.Column("current_ward_id", UUID_COL, nullable=True),
        sa.Column("current_room_id", UUID_COL, nullable=True),
        sa.Column("current_bed_id", UUID_COL, nullable=True),
        sa.Column("attending_physician_id", UUID_COL, nullable=False),
        sa.Column("primary_nurse_id", UUID_COL, nullable=True),
        sa.Column("admission_reason", sa.Text(), nullable=False),
        sa.Column("admission_source", sa.String(length=50), nullable=False),
        sa.Column("status", sa.String(length=50), nullable=False),
        sa.Column("isolation_required", sa.Boolean(), nullable=False),
        sa.Column("is_icu", sa.Boolean(), nullable=False),
        sa.Column("discharge_ready_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("expected_discharge_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("admitted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("discharged_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("discharge_disposition", sa.String(length=120), nullable=True),
        sa.Column("discharge_notes", sa.Text(), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("metadata_json", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("created_by_id", UUID_COL, nullable=True),
        sa.Column("updated_by_id", UUID_COL, nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["appointment_id"], ["appointments.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["attending_physician_id"], ["users.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["created_by_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["current_bed_id"], ["inpatient_beds.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["current_room_id"], ["inpatient_rooms.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["current_ward_id"], ["inpatient_wards.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["department_id"], ["departments.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["patient_id"], ["patients.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["primary_nurse_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["updated_by_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["visit_id"], ["visits.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("admission_number", name="uq_inpatient_admissions_number"),
    )
    op.create_index("ix_inpatient_admissions_patient_status", "inpatient_admissions", ["patient_id", "status"])
    op.create_index("ix_inpatient_admissions_current_ward_status", "inpatient_admissions", ["current_ward_id", "status"])
    op.create_index("ix_inpatient_admissions_department_status", "inpatient_admissions", ["department_id", "status"])
    op.create_index("ix_inpatient_admissions_physician_status", "inpatient_admissions", ["attending_physician_id", "status"])
    op.create_index("ix_inpatient_admissions_nurse_status", "inpatient_admissions", ["primary_nurse_id", "status"])
    op.create_index("ix_inpatient_admissions_dates", "inpatient_admissions", ["admitted_at", "discharged_at"])
    for column in (
        "admission_number",
        "visit_id",
        "appointment_id",
        "current_room_id",
        "current_bed_id",
        "admission_source",
        "discharge_ready_at",
        "expected_discharge_at",
        "discharge_disposition",
        "created_by_id",
        "updated_by_id",
    ):
        op.create_index(op.f(f"ix_inpatient_admissions_{column}"), "inpatient_admissions", [column])

    op.create_table(
        "inpatient_bed_assignments",
        sa.Column("id", UUID_COL, nullable=False),
        sa.Column("admission_id", UUID_COL, nullable=False),
        sa.Column("patient_id", UUID_COL, nullable=False),
        sa.Column("ward_id", UUID_COL, nullable=False),
        sa.Column("room_id", UUID_COL, nullable=False),
        sa.Column("bed_id", UUID_COL, nullable=False),
        sa.Column("assignment_reason", sa.Text(), nullable=True),
        sa.Column("started_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("ended_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("initiated_by_id", UUID_COL, nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["admission_id"], ["inpatient_admissions.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["bed_id"], ["inpatient_beds.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["initiated_by_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["patient_id"], ["patients.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["room_id"], ["inpatient_rooms.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["ward_id"], ["inpatient_wards.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_inpatient_bed_assignments_admission_active", "inpatient_bed_assignments", ["admission_id", "is_active"])
    op.create_index("ix_inpatient_bed_assignments_bed_active", "inpatient_bed_assignments", ["bed_id", "is_active"])
    op.create_index("ix_inpatient_bed_assignments_patient_time", "inpatient_bed_assignments", ["patient_id", "started_at"])

    op.create_table(
        "inpatient_movements",
        sa.Column("id", UUID_COL, nullable=False),
        sa.Column("admission_id", UUID_COL, nullable=False),
        sa.Column("patient_id", UUID_COL, nullable=False),
        sa.Column("movement_type", sa.String(length=80), nullable=False),
        sa.Column("from_ward_id", UUID_COL, nullable=True),
        sa.Column("from_room_id", UUID_COL, nullable=True),
        sa.Column("from_bed_id", UUID_COL, nullable=True),
        sa.Column("to_ward_id", UUID_COL, nullable=True),
        sa.Column("to_room_id", UUID_COL, nullable=True),
        sa.Column("to_bed_id", UUID_COL, nullable=True),
        sa.Column("reason", sa.Text(), nullable=True),
        sa.Column("initiated_by_id", UUID_COL, nullable=True),
        sa.Column("occurred_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("metadata_json", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["admission_id"], ["inpatient_admissions.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["from_bed_id"], ["inpatient_beds.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["from_room_id"], ["inpatient_rooms.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["from_ward_id"], ["inpatient_wards.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["initiated_by_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["patient_id"], ["patients.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["to_bed_id"], ["inpatient_beds.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["to_room_id"], ["inpatient_rooms.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["to_ward_id"], ["inpatient_wards.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_inpatient_movements_admission_time", "inpatient_movements", ["admission_id", "occurred_at"])
    op.create_index("ix_inpatient_movements_patient_time", "inpatient_movements", ["patient_id", "occurred_at"])
    op.create_index("ix_inpatient_movements_type_time", "inpatient_movements", ["movement_type", "occurred_at"])

    op.create_table(
        "inpatient_care_team_assignments",
        sa.Column("id", UUID_COL, nullable=False),
        sa.Column("admission_id", UUID_COL, nullable=False),
        sa.Column("staff_profile_id", UUID_COL, nullable=True),
        sa.Column("user_id", UUID_COL, nullable=True),
        sa.Column("role", sa.String(length=80), nullable=False),
        sa.Column("shift_start_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("shift_end_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("assigned_by_id", UUID_COL, nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["admission_id"], ["inpatient_admissions.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["assigned_by_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["staff_profile_id"], ["staff_profiles.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_inpatient_care_team_admission_active", "inpatient_care_team_assignments", ["admission_id", "is_active"])
    op.create_index("ix_inpatient_care_team_staff_active", "inpatient_care_team_assignments", ["staff_profile_id", "is_active"])
    op.create_index("ix_inpatient_care_team_user_active", "inpatient_care_team_assignments", ["user_id", "is_active"])
    op.create_index("ix_inpatient_care_team_shift", "inpatient_care_team_assignments", ["shift_start_at", "shift_end_at"])

    op.create_table(
        "inpatient_transfer_requests",
        sa.Column("id", UUID_COL, nullable=False),
        sa.Column("admission_id", UUID_COL, nullable=False),
        sa.Column("patient_id", UUID_COL, nullable=False),
        sa.Column("from_ward_id", UUID_COL, nullable=True),
        sa.Column("from_room_id", UUID_COL, nullable=True),
        sa.Column("from_bed_id", UUID_COL, nullable=True),
        sa.Column("requested_ward_id", UUID_COL, nullable=True),
        sa.Column("requested_room_id", UUID_COL, nullable=True),
        sa.Column("requested_bed_id", UUID_COL, nullable=True),
        sa.Column("priority", sa.String(length=50), nullable=False),
        sa.Column("reason", sa.Text(), nullable=False),
        sa.Column("status", sa.String(length=50), nullable=False),
        sa.Column("requested_by_id", UUID_COL, nullable=True),
        sa.Column("requested_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("completed_by_id", UUID_COL, nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("cancelled_by_id", UUID_COL, nullable=True),
        sa.Column("cancelled_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["admission_id"], ["inpatient_admissions.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["cancelled_by_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["completed_by_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["from_bed_id"], ["inpatient_beds.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["from_room_id"], ["inpatient_rooms.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["from_ward_id"], ["inpatient_wards.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["patient_id"], ["patients.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["requested_bed_id"], ["inpatient_beds.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["requested_by_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["requested_room_id"], ["inpatient_rooms.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["requested_ward_id"], ["inpatient_wards.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_inpatient_transfer_requests_status_created", "inpatient_transfer_requests", ["status", "created_at"])
    op.create_index("ix_inpatient_transfer_requests_admission_status", "inpatient_transfer_requests", ["admission_id", "status"])
    op.create_index("ix_inpatient_transfer_requests_target_ward", "inpatient_transfer_requests", ["requested_ward_id", "status"])

    op.create_table(
        "inpatient_tasks",
        sa.Column("id", UUID_COL, nullable=False),
        sa.Column("admission_id", UUID_COL, nullable=False),
        sa.Column("patient_id", UUID_COL, nullable=False),
        sa.Column("assigned_to_id", UUID_COL, nullable=True),
        sa.Column("assigned_staff_profile_id", UUID_COL, nullable=True),
        sa.Column("task_type", sa.String(length=80), nullable=False),
        sa.Column("priority", sa.String(length=50), nullable=False),
        sa.Column("status", sa.String(length=50), nullable=False),
        sa.Column("title", sa.String(length=255), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("due_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completed_by_id", UUID_COL, nullable=True),
        sa.Column("created_by_id", UUID_COL, nullable=True),
        sa.Column("updated_by_id", UUID_COL, nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["admission_id"], ["inpatient_admissions.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["assigned_staff_profile_id"], ["staff_profiles.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["assigned_to_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["completed_by_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["created_by_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["patient_id"], ["patients.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["updated_by_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_inpatient_tasks_admission_status", "inpatient_tasks", ["admission_id", "status"])
    op.create_index("ix_inpatient_tasks_assignee_status", "inpatient_tasks", ["assigned_to_id", "status"])
    op.create_index("ix_inpatient_tasks_due_status", "inpatient_tasks", ["due_at", "status"])
    op.create_index("ix_inpatient_tasks_type_status", "inpatient_tasks", ["task_type", "status"])

    op.create_table(
        "inpatient_vital_signs",
        sa.Column("id", UUID_COL, nullable=False),
        sa.Column("admission_id", UUID_COL, nullable=False),
        sa.Column("patient_id", UUID_COL, nullable=False),
        sa.Column("recorded_by_id", UUID_COL, nullable=True),
        sa.Column("recorded_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("temperature_c", sa.Numeric(5, 2), nullable=True),
        sa.Column("heart_rate", sa.Integer(), nullable=True),
        sa.Column("systolic_bp", sa.Integer(), nullable=True),
        sa.Column("diastolic_bp", sa.Integer(), nullable=True),
        sa.Column("respiratory_rate", sa.Integer(), nullable=True),
        sa.Column("oxygen_saturation", sa.Numeric(5, 2), nullable=True),
        sa.Column("pain_score", sa.Integer(), nullable=True),
        sa.Column("is_critical", sa.Boolean(), nullable=False),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["admission_id"], ["inpatient_admissions.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["patient_id"], ["patients.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["recorded_by_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_inpatient_vitals_admission_time", "inpatient_vital_signs", ["admission_id", "recorded_at"])
    op.create_index("ix_inpatient_vitals_patient_time", "inpatient_vital_signs", ["patient_id", "recorded_at"])
    op.create_index("ix_inpatient_vitals_critical_time", "inpatient_vital_signs", ["is_critical", "recorded_at"])

    op.create_table(
        "inpatient_supply_usages",
        sa.Column("id", UUID_COL, nullable=False),
        sa.Column("admission_id", UUID_COL, nullable=False),
        sa.Column("patient_id", UUID_COL, nullable=False),
        sa.Column("ward_id", UUID_COL, nullable=True),
        sa.Column("stock_location_id", UUID_COL, nullable=True),
        sa.Column("item_id", UUID_COL, nullable=False),
        sa.Column("stock_lot_id", UUID_COL, nullable=True),
        sa.Column("movement_id", UUID_COL, nullable=True),
        sa.Column("quantity", sa.Numeric(12, 2), nullable=False),
        sa.Column("reason", sa.Text(), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("used_by_id", UUID_COL, nullable=True),
        sa.Column("used_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["admission_id"], ["inpatient_admissions.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["item_id"], ["inventory_items.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["movement_id"], ["inventory_stock_movements.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["patient_id"], ["patients.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["stock_location_id"], ["inventory_stock_locations.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["stock_lot_id"], ["inventory_stock_lots.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["used_by_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["ward_id"], ["inpatient_wards.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_inpatient_supply_usage_admission_time", "inpatient_supply_usages", ["admission_id", "used_at"])
    op.create_index("ix_inpatient_supply_usage_item_time", "inpatient_supply_usages", ["item_id", "used_at"])
    op.create_index("ix_inpatient_supply_usage_ward_time", "inpatient_supply_usages", ["ward_id", "used_at"])

    op.create_table(
        "inpatient_audit_events",
        sa.Column("id", UUID_COL, nullable=False),
        sa.Column("actor_id", UUID_COL, nullable=True),
        sa.Column("entity_type", sa.String(length=100), nullable=False),
        sa.Column("entity_id", sa.String(length=80), nullable=True),
        sa.Column("action", sa.String(length=100), nullable=False),
        sa.Column("admission_id", UUID_COL, nullable=True),
        sa.Column("patient_id", UUID_COL, nullable=True),
        sa.Column("ward_id", UUID_COL, nullable=True),
        sa.Column("bed_id", UUID_COL, nullable=True),
        sa.Column("details", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["actor_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["admission_id"], ["inpatient_admissions.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["bed_id"], ["inpatient_beds.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["patient_id"], ["patients.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["ward_id"], ["inpatient_wards.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_inpatient_audit_events_entity", "inpatient_audit_events", ["entity_type", "entity_id"])
    op.create_index("ix_inpatient_audit_events_admission_time", "inpatient_audit_events", ["admission_id", "created_at"])
    op.create_index("ix_inpatient_audit_events_patient_time", "inpatient_audit_events", ["patient_id", "created_at"])

    op.add_column("pharmacy_medication_orders", sa.Column("admission_id", UUID_COL, nullable=True))
    op.create_foreign_key(
        "fk_pharmacy_medication_orders_admission_id",
        "pharmacy_medication_orders",
        "inpatient_admissions",
        ["admission_id"],
        ["id"],
        ondelete="SET NULL",
    )
    op.create_index("ix_pharmacy_medication_orders_admission_id", "pharmacy_medication_orders", ["admission_id"])
    op.create_index("ix_pharmacy_medication_orders_admission_status", "pharmacy_medication_orders", ["admission_id", "status"])

    conn = op.get_bind()
    staff_rows = conn.execute(
        sa.text(
            """
            SELECT sp.id
            FROM staff_profiles sp
            JOIN users u ON u.id = sp.user_id
            WHERE u.role::text IN (
                'doctor', 'nurse', 'receptionist', 'lab_technician',
                'radiology_technician', 'radiologist', 'pharmacist',
                'department_manager'
            )
            """
        )
    ).mappings().all()
    for staff in staff_rows:
        existing = conn.execute(
            sa.text(
                """
                SELECT id
                FROM staff_module_assignments
                WHERE staff_profile_id = :staff_profile_id AND module_key = 'inpatient'
                """
            ),
            {"staff_profile_id": staff["id"]},
        ).first()
        if existing:
            conn.execute(
                sa.text(
                    """
                    UPDATE staff_module_assignments
                    SET is_active = TRUE, updated_at = now()
                    WHERE staff_profile_id = :staff_profile_id AND module_key = 'inpatient'
                    """
                ),
                {"staff_profile_id": staff["id"]},
            )
        else:
            conn.execute(
                sa.text(
                    """
                    INSERT INTO staff_module_assignments (id, staff_profile_id, module_key, is_active, created_at, updated_at)
                    VALUES (:id, :staff_profile_id, 'inpatient', TRUE, now(), now())
                    """
                ),
                {"id": uuid.uuid4(), "staff_profile_id": staff["id"]},
            )


def downgrade() -> None:
    op.drop_index("ix_pharmacy_medication_orders_admission_status", table_name="pharmacy_medication_orders")
    op.drop_index("ix_pharmacy_medication_orders_admission_id", table_name="pharmacy_medication_orders")
    op.drop_constraint("fk_pharmacy_medication_orders_admission_id", "pharmacy_medication_orders", type_="foreignkey")
    op.drop_column("pharmacy_medication_orders", "admission_id")

    op.drop_table("inpatient_audit_events")
    op.drop_table("inpatient_supply_usages")
    op.drop_table("inpatient_vital_signs")
    op.drop_table("inpatient_tasks")
    op.drop_table("inpatient_transfer_requests")
    op.drop_table("inpatient_care_team_assignments")
    op.drop_table("inpatient_movements")
    op.drop_table("inpatient_bed_assignments")
    op.drop_table("inpatient_admissions")
    op.drop_table("inpatient_beds")
    op.drop_table("inpatient_rooms")
    op.drop_table("inpatient_wards")
