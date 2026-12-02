"""surgery operating room workflow

Revision ID: 202605250004
Revises: 202605250003
Create Date: 2026-05-25
"""

from __future__ import annotations

import uuid
from collections.abc import Sequence
from typing import Optional, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "202605250004"
down_revision: Optional[str] = "202605250003"
branch_labels: Optional[Union[str, Sequence[str]]] = None
depends_on: Optional[Union[str, Sequence[str]]] = None

UUID_COL = postgresql.UUID(as_uuid=True)
JSONB = postgresql.JSONB(astext_type=sa.Text())


def _timestamps() -> list[sa.Column]:
    return [
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
    ]


def _index_columns(table: str, columns: tuple[str, ...]) -> None:
    for column in columns:
        op.create_index(op.f(f"ix_{table}_{column}"), table, [column])


def upgrade() -> None:
    op.create_table(
        "or_rooms",
        sa.Column("id", UUID_COL, primary_key=True, default=uuid.uuid4),
        sa.Column("department_id", UUID_COL, nullable=True),
        sa.Column("stock_location_id", UUID_COL, nullable=True),
        sa.Column("room_number", sa.String(length=80), nullable=False),
        sa.Column("name", sa.String(length=255), nullable=True),
        sa.Column("room_type", sa.String(length=50), nullable=False, server_default="operating_room"),
        sa.Column("status", sa.String(length=50), nullable=False, server_default="available"),
        sa.Column("turnover_minutes", sa.Integer(), nullable=False, server_default="30"),
        sa.Column("out_of_service_reason", sa.Text(), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("created_by_id", UUID_COL, nullable=True),
        sa.Column("updated_by_id", UUID_COL, nullable=True),
        *_timestamps(),
        sa.ForeignKeyConstraint(["created_by_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["department_id"], ["departments.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["stock_location_id"], ["inventory_stock_locations.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["updated_by_id"], ["users.id"], ondelete="SET NULL"),
        sa.UniqueConstraint("department_id", "room_number", name="uq_or_rooms_department_number"),
    )
    op.create_index("ix_or_rooms_department_status", "or_rooms", ["department_id", "status"])
    op.create_index("ix_or_rooms_type_status", "or_rooms", ["room_type", "status"])
    _index_columns("or_rooms", ("department_id", "stock_location_id", "room_number", "room_type", "status", "created_by_id", "updated_by_id"))

    op.create_table(
        "surgical_cases",
        sa.Column("id", UUID_COL, primary_key=True, default=uuid.uuid4),
        sa.Column("case_number", sa.String(length=80), nullable=False),
        sa.Column("patient_id", UUID_COL, nullable=False),
        sa.Column("visit_id", UUID_COL, nullable=True),
        sa.Column("admission_id", UUID_COL, nullable=True),
        sa.Column("ed_encounter_id", UUID_COL, nullable=True),
        sa.Column("department_id", UUID_COL, nullable=True),
        sa.Column("room_id", UUID_COL, nullable=True),
        sa.Column("case_type", sa.String(length=40), nullable=False, server_default="elective"),
        sa.Column("procedure_type", sa.String(length=255), nullable=False),
        sa.Column("surgical_specialty", sa.String(length=120), nullable=False),
        sa.Column("priority", sa.String(length=40), nullable=False, server_default="routine"),
        sa.Column("diagnosis", sa.Text(), nullable=False),
        sa.Column("status", sa.String(length=50), nullable=False, server_default="requested"),
        sa.Column("pre_op_status", sa.String(length=50), nullable=False, server_default="not_started"),
        sa.Column("post_op_status", sa.String(length=50), nullable=False, server_default="not_started"),
        sa.Column("cancellation_reason", sa.Text(), nullable=True),
        sa.Column("scheduled_start_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("scheduled_end_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("estimated_duration_minutes", sa.Integer(), nullable=False, server_default="60"),
        sa.Column("turnover_minutes", sa.Integer(), nullable=False, server_default="30"),
        sa.Column("patient_arrival_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("procedure_start_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("procedure_end_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("closed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("cancelled_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("surgeon_id", UUID_COL, nullable=True),
        sa.Column("assistant_surgeon_id", UUID_COL, nullable=True),
        sa.Column("anesthesiologist_id", UUID_COL, nullable=True),
        sa.Column("scrub_nurse_id", UUID_COL, nullable=True),
        sa.Column("circulating_nurse_id", UUID_COL, nullable=True),
        sa.Column("or_technician_id", UUID_COL, nullable=True),
        sa.Column("intra_op_notes", sa.Text(), nullable=True),
        sa.Column("procedure_summary", sa.Text(), nullable=True),
        sa.Column("anesthesia_notes", sa.Text(), nullable=True),
        sa.Column("post_op_instructions", sa.Text(), nullable=True),
        sa.Column("pacu_bay", sa.String(length=80), nullable=True),
        sa.Column("pacu_status", sa.String(length=50), nullable=True),
        sa.Column("pacu_assigned_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("pacu_discharged_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("destination_department_id", UUID_COL, nullable=True),
        sa.Column("destination", sa.String(length=120), nullable=True),
        sa.Column("transferred_to_inpatient_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("inpatient_admission_id", UUID_COL, nullable=True),
        sa.Column("metadata_json", JSONB, nullable=True),
        sa.Column("created_by_id", UUID_COL, nullable=True),
        sa.Column("updated_by_id", UUID_COL, nullable=True),
        *_timestamps(),
        sa.ForeignKeyConstraint(["admission_id"], ["inpatient_admissions.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["anesthesiologist_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["assistant_surgeon_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["circulating_nurse_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["created_by_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["department_id"], ["departments.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["destination_department_id"], ["departments.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["ed_encounter_id"], ["ed_encounters.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["inpatient_admission_id"], ["inpatient_admissions.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["or_technician_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["patient_id"], ["patients.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["room_id"], ["or_rooms.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["scrub_nurse_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["surgeon_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["updated_by_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["visit_id"], ["visits.id"], ondelete="SET NULL"),
        sa.UniqueConstraint("case_number", name="uq_surgical_cases_number"),
    )
    op.create_index("ix_surgical_cases_patient_status", "surgical_cases", ["patient_id", "status"])
    op.create_index("ix_surgical_cases_department_status", "surgical_cases", ["department_id", "status"])
    op.create_index("ix_surgical_cases_room_status", "surgical_cases", ["room_id", "status"])
    op.create_index("ix_surgical_cases_schedule_window", "surgical_cases", ["scheduled_start_at", "scheduled_end_at"])
    op.create_index("ix_surgical_cases_priority_status", "surgical_cases", ["priority", "status"])
    op.create_index("ix_surgical_cases_team", "surgical_cases", ["surgeon_id", "anesthesiologist_id", "status"])
    op.create_index("ix_surgical_cases_pacu_status", "surgical_cases", ["pacu_status", "status"])
    _index_columns(
        "surgical_cases",
        (
            "case_number",
            "visit_id",
            "admission_id",
            "ed_encounter_id",
            "case_type",
            "procedure_type",
            "surgical_specialty",
            "pre_op_status",
            "post_op_status",
            "scheduled_start_at",
            "scheduled_end_at",
            "patient_arrival_at",
            "procedure_start_at",
            "procedure_end_at",
            "closed_at",
            "cancelled_at",
            "assistant_surgeon_id",
            "scrub_nurse_id",
            "circulating_nurse_id",
            "or_technician_id",
            "pacu_bay",
            "pacu_assigned_at",
            "pacu_discharged_at",
            "destination_department_id",
            "transferred_to_inpatient_at",
            "inpatient_admission_id",
            "created_by_id",
            "updated_by_id",
        ),
    )

    op.create_table(
        "surgical_checklists",
        sa.Column("id", UUID_COL, primary_key=True, default=uuid.uuid4),
        sa.Column("case_id", UUID_COL, nullable=False),
        sa.Column("consent_signed", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("labs_complete", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("imaging_complete", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("anesthesia_clearance", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("blood_availability", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("allergies_reviewed", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("medication_holds", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("npo_confirmed", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completed_by_id", UUID_COL, nullable=True),
        sa.Column("updated_by_id", UUID_COL, nullable=True),
        *_timestamps(),
        sa.ForeignKeyConstraint(["case_id"], ["surgical_cases.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["completed_by_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["updated_by_id"], ["users.id"], ondelete="SET NULL"),
        sa.UniqueConstraint("case_id", name="uq_surgical_checklists_case"),
    )
    op.create_index("ix_surgical_checklists_case_complete", "surgical_checklists", ["case_id", "completed_at"])
    _index_columns("surgical_checklists", ("case_id", "completed_at", "completed_by_id", "updated_by_id"))

    op.create_table(
        "surgical_supply_usages",
        sa.Column("id", UUID_COL, primary_key=True, default=uuid.uuid4),
        sa.Column("case_id", UUID_COL, nullable=False),
        sa.Column("patient_id", UUID_COL, nullable=False),
        sa.Column("item_id", UUID_COL, nullable=False),
        sa.Column("quantity", sa.Numeric(12, 2), nullable=False),
        sa.Column("location_id", UUID_COL, nullable=True),
        sa.Column("stock_lot_id", UUID_COL, nullable=True),
        sa.Column("movement_ids", JSONB, nullable=True),
        sa.Column("surgical_kit_code", sa.String(length=120), nullable=True),
        sa.Column("is_implant", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("implant_name", sa.String(length=255), nullable=True),
        sa.Column("implant_serial_number", sa.String(length=120), nullable=True),
        sa.Column("implant_lot_number", sa.String(length=120), nullable=True),
        sa.Column("implant_manufacturer", sa.String(length=255), nullable=True),
        sa.Column("device_issue", sa.Text(), nullable=True),
        sa.Column("reason", sa.Text(), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("used_by_id", UUID_COL, nullable=True),
        sa.Column("used_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["case_id"], ["surgical_cases.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["item_id"], ["inventory_items.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["location_id"], ["inventory_stock_locations.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["patient_id"], ["patients.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["stock_lot_id"], ["inventory_stock_lots.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["used_by_id"], ["users.id"], ondelete="SET NULL"),
    )
    op.create_index("ix_surgical_supply_usage_case_time", "surgical_supply_usages", ["case_id", "used_at"])
    op.create_index("ix_surgical_supply_usage_item_time", "surgical_supply_usages", ["item_id", "used_at"])
    op.create_index("ix_surgical_supply_usage_implant", "surgical_supply_usages", ["is_implant", "implant_serial_number"])
    _index_columns("surgical_supply_usages", ("patient_id", "location_id", "stock_lot_id", "surgical_kit_code", "implant_lot_number", "used_by_id"))

    op.create_table(
        "anesthesia_events",
        sa.Column("id", UUID_COL, primary_key=True, default=uuid.uuid4),
        sa.Column("case_id", UUID_COL, nullable=False),
        sa.Column("event_type", sa.String(length=80), nullable=False),
        sa.Column("event_time", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("medication", sa.String(length=255), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("vitals_json", JSONB, nullable=True),
        sa.Column("recorded_by_id", UUID_COL, nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["case_id"], ["surgical_cases.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["recorded_by_id"], ["users.id"], ondelete="SET NULL"),
    )
    op.create_index("ix_anesthesia_events_case_time", "anesthesia_events", ["case_id", "event_time"])
    op.create_index("ix_anesthesia_events_type_time", "anesthesia_events", ["event_type", "event_time"])
    _index_columns("anesthesia_events", ("case_id", "event_type", "event_time", "recorded_by_id"))

    op.create_table(
        "surgical_complications",
        sa.Column("id", UUID_COL, primary_key=True, default=uuid.uuid4),
        sa.Column("case_id", UUID_COL, nullable=False),
        sa.Column("complication_type", sa.String(length=120), nullable=False),
        sa.Column("severity", sa.String(length=40), nullable=False, server_default="moderate"),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("occurred_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("resolved", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("resolution_notes", sa.Text(), nullable=True),
        sa.Column("recorded_by_id", UUID_COL, nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["case_id"], ["surgical_cases.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["recorded_by_id"], ["users.id"], ondelete="SET NULL"),
    )
    op.create_index("ix_surgical_complications_case_severity", "surgical_complications", ["case_id", "severity"])
    op.create_index("ix_surgical_complications_time", "surgical_complications", ["occurred_at"])
    _index_columns("surgical_complications", ("case_id", "complication_type", "severity", "resolved", "recorded_by_id"))

    op.create_table(
        "surgery_audit_events",
        sa.Column("id", UUID_COL, primary_key=True, default=uuid.uuid4),
        sa.Column("actor_id", UUID_COL, nullable=True),
        sa.Column("entity_type", sa.String(length=80), nullable=False),
        sa.Column("entity_id", sa.String(length=120), nullable=True),
        sa.Column("action", sa.String(length=120), nullable=False),
        sa.Column("case_id", UUID_COL, nullable=True),
        sa.Column("patient_id", UUID_COL, nullable=True),
        sa.Column("department_id", UUID_COL, nullable=True),
        sa.Column("details", JSONB, nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["actor_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["case_id"], ["surgical_cases.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["department_id"], ["departments.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["patient_id"], ["patients.id"], ondelete="SET NULL"),
    )
    op.create_index("ix_surgery_audit_events_entity", "surgery_audit_events", ["entity_type", "entity_id"])
    op.create_index("ix_surgery_audit_events_case_time", "surgery_audit_events", ["case_id", "created_at"])
    op.create_index("ix_surgery_audit_events_patient_time", "surgery_audit_events", ["patient_id", "created_at"])
    _index_columns("surgery_audit_events", ("actor_id", "entity_type", "entity_id", "action", "department_id", "created_at"))

    conn = op.get_bind()
    or_department = conn.execute(sa.text("SELECT id FROM departments WHERE code = 'OR'")).scalar()
    if not or_department:
        or_department = uuid.uuid4()
        conn.execute(
            sa.text(
                """
                INSERT INTO departments (id, code, name, care_setting, description, is_active, is_deleted, created_at, updated_at)
                VALUES (:id, 'OR', 'Surgery / Operating Room', 'operating_room',
                        'Operating room scheduling, perioperative care, PACU, and surgical supply workflows.',
                        TRUE, FALSE, now(), now())
                """
            ),
            {"id": or_department},
        )

    or_stock = conn.execute(sa.text("SELECT id FROM inventory_stock_locations WHERE code = 'OR-DEPO'")).scalar()
    if not or_stock:
        or_stock = uuid.uuid4()
        conn.execute(
            sa.text(
                """
                INSERT INTO inventory_stock_locations (
                    id, code, name, department_id, care_setting, location_type, is_active, notes, created_at, updated_at
                )
                VALUES (:id, 'OR-DEPO', 'Surgery / Operating Room Depo', :department_id,
                        'operating_room', 'operating_room', TRUE, 'OR surgical supply depot.', now(), now())
                """
            ),
            {"id": or_stock, "department_id": or_department},
        )

    for room_number, name, room_type, turnover in (
        ("OR-01", "Operating room 1", "operating_room", 30),
        ("OR-02", "Operating room 2", "operating_room", 30),
        ("TOR-01", "Trauma OR 1", "trauma_or", 20),
        ("HYB-01", "Hybrid OR 1", "hybrid_or", 45),
    ):
        existing_room = conn.execute(
            sa.text(
                """
                SELECT id FROM or_rooms
                WHERE department_id = :department_id AND room_number = :room_number
                """
            ),
            {"department_id": or_department, "room_number": room_number},
        ).scalar()
        if not existing_room:
            conn.execute(
                sa.text(
                    """
                    INSERT INTO or_rooms (
                        id, department_id, stock_location_id, room_number, name, room_type,
                        status, turnover_minutes, created_at, updated_at
                    )
                    VALUES (
                        :id, :department_id, :stock_location_id, :room_number, :name, :room_type,
                        'available', :turnover, now(), now()
                    )
                    """
                ),
                {
                    "id": uuid.uuid4(),
                    "department_id": or_department,
                    "stock_location_id": or_stock,
                    "room_number": room_number,
                    "name": name,
                    "room_type": room_type,
                    "turnover": turnover,
                },
            )

    staff_rows = conn.execute(
        sa.text(
            """
            SELECT sp.id
            FROM staff_profiles sp
            JOIN users u ON u.id = sp.user_id
            LEFT JOIN departments d ON d.id = sp.department_id
            WHERE u.role IN ('doctor', 'nurse', 'department_manager')
              AND d.care_setting = 'operating_room'
            """
        )
    ).mappings().all()
    for staff in staff_rows:
        existing = conn.execute(
            sa.text(
                """
                SELECT id
                FROM staff_module_assignments
                WHERE staff_profile_id = :staff_profile_id AND module_key = 'surgery'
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
                    WHERE staff_profile_id = :staff_profile_id AND module_key = 'surgery'
                    """
                ),
                {"staff_profile_id": staff["id"]},
            )
        else:
            conn.execute(
                sa.text(
                    """
                    INSERT INTO staff_module_assignments (id, staff_profile_id, module_key, is_active, created_at, updated_at)
                    VALUES (:id, :staff_profile_id, 'surgery', TRUE, now(), now())
                    """
                ),
                {"id": uuid.uuid4(), "staff_profile_id": staff["id"]},
            )


def downgrade() -> None:
    op.drop_table("surgery_audit_events")
    op.drop_table("surgical_complications")
    op.drop_table("anesthesia_events")
    op.drop_table("surgical_supply_usages")
    op.drop_table("surgical_checklists")
    op.drop_table("surgical_cases")
    op.drop_table("or_rooms")
