"""emergency department triage board

Revision ID: 202605250003
Revises: 202605250002
Create Date: 2026-05-25
"""

from __future__ import annotations

import uuid
from collections.abc import Sequence
from typing import Optional, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "202605250003"
down_revision: Optional[str] = "202605250002"
branch_labels: Optional[Union[str, Sequence[str]]] = None
depends_on: Optional[Union[str, Sequence[str]]] = None

UUID_COL = postgresql.UUID(as_uuid=True)
JSONB = postgresql.JSONB(astext_type=sa.Text())


def _timestamps() -> list[sa.Column]:
    return [
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
    ]


def upgrade() -> None:
    op.create_table(
        "ed_acuity_levels",
        sa.Column("id", UUID_COL, primary_key=True, default=uuid.uuid4),
        sa.Column("system", sa.String(length=40), nullable=False, server_default="ESI"),
        sa.Column("level", sa.Integer(), nullable=False),
        sa.Column("code", sa.String(length=40), nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("color_token", sa.String(length=40), nullable=False, server_default="neutral"),
        sa.Column("target_triage_minutes", sa.Integer(), nullable=False, server_default="10"),
        sa.Column("target_provider_minutes", sa.Integer(), nullable=False, server_default="60"),
        sa.Column("escalation_minutes", sa.Integer(), nullable=False, server_default="90"),
        sa.Column("is_critical", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("created_by_id", UUID_COL, nullable=True),
        sa.Column("updated_by_id", UUID_COL, nullable=True),
        *_timestamps(),
        sa.ForeignKeyConstraint(["created_by_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["updated_by_id"], ["users.id"], ondelete="SET NULL"),
        sa.UniqueConstraint("system", "level", name="uq_ed_acuity_levels_system_level"),
    )
    op.create_index("ix_ed_acuity_levels_active_system", "ed_acuity_levels", ["is_active", "system"])
    for column in ("system", "level", "code", "is_critical", "is_active", "created_by_id", "updated_by_id"):
        op.create_index(op.f(f"ix_ed_acuity_levels_{column}"), "ed_acuity_levels", [column])

    op.create_table(
        "ed_rooms",
        sa.Column("id", UUID_COL, primary_key=True, default=uuid.uuid4),
        sa.Column("department_id", UUID_COL, nullable=True),
        sa.Column("stock_location_id", UUID_COL, nullable=True),
        sa.Column("room_number", sa.String(length=80), nullable=False),
        sa.Column("name", sa.String(length=255), nullable=True),
        sa.Column("room_type", sa.String(length=50), nullable=False, server_default="exam_room"),
        sa.Column("status", sa.String(length=50), nullable=False, server_default="available"),
        sa.Column("trauma_capable", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("isolation_capable", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("telemetry_capable", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("hallway", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("out_of_service_reason", sa.Text(), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("created_by_id", UUID_COL, nullable=True),
        sa.Column("updated_by_id", UUID_COL, nullable=True),
        *_timestamps(),
        sa.ForeignKeyConstraint(["created_by_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["department_id"], ["departments.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["stock_location_id"], ["inventory_stock_locations.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["updated_by_id"], ["users.id"], ondelete="SET NULL"),
        sa.UniqueConstraint("department_id", "room_number", name="uq_ed_rooms_department_number"),
    )
    op.create_index("ix_ed_rooms_department_status", "ed_rooms", ["department_id", "status"])
    op.create_index("ix_ed_rooms_type_status", "ed_rooms", ["room_type", "status"])
    op.create_index("ix_ed_rooms_capability_status", "ed_rooms", ["trauma_capable", "isolation_capable", "status"])
    for column in ("department_id", "stock_location_id", "room_number", "room_type", "status", "trauma_capable", "isolation_capable", "telemetry_capable", "hallway", "created_by_id", "updated_by_id"):
        op.create_index(op.f(f"ix_ed_rooms_{column}"), "ed_rooms", [column])

    op.create_table(
        "ed_encounters",
        sa.Column("id", UUID_COL, primary_key=True, default=uuid.uuid4),
        sa.Column("encounter_number", sa.String(length=80), nullable=False),
        sa.Column("patient_id", UUID_COL, nullable=False),
        sa.Column("visit_id", UUID_COL, nullable=True),
        sa.Column("department_id", UUID_COL, nullable=True),
        sa.Column("arrival_mode", sa.String(length=40), nullable=False, server_default="walk_in"),
        sa.Column("ambulance_unit", sa.String(length=120), nullable=True),
        sa.Column("status", sa.String(length=50), nullable=False, server_default="waiting_triage"),
        sa.Column("acuity_level_id", UUID_COL, nullable=True),
        sa.Column("acuity_score", sa.Integer(), nullable=True),
        sa.Column("chief_complaint", sa.Text(), nullable=False),
        sa.Column("triage_notes", sa.Text(), nullable=True),
        sa.Column("trauma_flag", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("infectious_isolation", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("sepsis_flag", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("stroke_flag", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("room_id", UUID_COL, nullable=True),
        sa.Column("assigned_provider_id", UUID_COL, nullable=True),
        sa.Column("triage_nurse_id", UUID_COL, nullable=True),
        sa.Column("primary_nurse_id", UUID_COL, nullable=True),
        sa.Column("disposition", sa.String(length=80), nullable=True),
        sa.Column("disposition_notes", sa.Text(), nullable=True),
        sa.Column("inpatient_admission_id", UUID_COL, nullable=True),
        sa.Column("destination_department_id", UUID_COL, nullable=True),
        sa.Column("destination", sa.String(length=120), nullable=True),
        sa.Column("arrived_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("triage_started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("triaged_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("provider_assigned_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("provider_seen_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("first_lab_ordered_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("first_imaging_ordered_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("disposition_decided_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("discharged_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("admitted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("transferred_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_staff_contact_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("metadata_json", JSONB, nullable=True),
        sa.Column("created_by_id", UUID_COL, nullable=True),
        sa.Column("updated_by_id", UUID_COL, nullable=True),
        *_timestamps(),
        sa.ForeignKeyConstraint(["acuity_level_id"], ["ed_acuity_levels.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["assigned_provider_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["created_by_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["department_id"], ["departments.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["destination_department_id"], ["departments.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["inpatient_admission_id"], ["inpatient_admissions.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["patient_id"], ["patients.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["primary_nurse_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["room_id"], ["ed_rooms.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["triage_nurse_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["updated_by_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["visit_id"], ["visits.id"], ondelete="SET NULL"),
        sa.UniqueConstraint("encounter_number", name="uq_ed_encounters_number"),
    )
    op.create_index("ix_ed_encounters_patient_status", "ed_encounters", ["patient_id", "status"])
    op.create_index("ix_ed_encounters_visit_status", "ed_encounters", ["visit_id", "status"])
    op.create_index("ix_ed_encounters_department_status", "ed_encounters", ["department_id", "status"])
    op.create_index("ix_ed_encounters_arrival_status", "ed_encounters", ["arrived_at", "status"])
    op.create_index("ix_ed_encounters_acuity_status", "ed_encounters", ["acuity_score", "status"])
    op.create_index("ix_ed_encounters_room_status", "ed_encounters", ["room_id", "status"])
    op.create_index("ix_ed_encounters_provider_status", "ed_encounters", ["assigned_provider_id", "status"])
    op.create_index("ix_ed_encounters_flags", "ed_encounters", ["trauma_flag", "sepsis_flag", "stroke_flag", "infectious_isolation"])
    for column in ("encounter_number", "arrival_mode", "ambulance_unit", "status", "acuity_level_id", "trauma_flag", "infectious_isolation", "sepsis_flag", "stroke_flag", "triage_nurse_id", "primary_nurse_id", "disposition", "inpatient_admission_id", "destination_department_id", "triage_started_at", "triaged_at", "provider_assigned_at", "provider_seen_at", "first_lab_ordered_at", "first_imaging_ordered_at", "disposition_decided_at", "discharged_at", "admitted_at", "transferred_at", "last_staff_contact_at", "created_by_id", "updated_by_id"):
        op.create_index(op.f(f"ix_ed_encounters_{column}"), "ed_encounters", [column])

    op.create_table(
        "ed_room_assignments",
        sa.Column("id", UUID_COL, primary_key=True, default=uuid.uuid4),
        sa.Column("encounter_id", UUID_COL, nullable=False),
        sa.Column("patient_id", UUID_COL, nullable=False),
        sa.Column("room_id", UUID_COL, nullable=False),
        sa.Column("previous_room_id", UUID_COL, nullable=True),
        sa.Column("reason", sa.Text(), nullable=True),
        sa.Column("assigned_by_id", UUID_COL, nullable=True),
        sa.Column("assigned_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("released_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["assigned_by_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["encounter_id"], ["ed_encounters.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["patient_id"], ["patients.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["previous_room_id"], ["ed_rooms.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["room_id"], ["ed_rooms.id"], ondelete="RESTRICT"),
    )
    op.create_index("ix_ed_room_assignments_encounter_active", "ed_room_assignments", ["encounter_id", "is_active"])
    op.create_index("ix_ed_room_assignments_room_time", "ed_room_assignments", ["room_id", "assigned_at"])
    for column in ("encounter_id", "patient_id", "room_id", "previous_room_id", "assigned_by_id", "assigned_at", "released_at", "is_active"):
        op.create_index(op.f(f"ix_ed_room_assignments_{column}"), "ed_room_assignments", [column])

    op.create_table(
        "ed_supply_usages",
        sa.Column("id", UUID_COL, primary_key=True, default=uuid.uuid4),
        sa.Column("encounter_id", UUID_COL, nullable=False),
        sa.Column("patient_id", UUID_COL, nullable=False),
        sa.Column("item_id", UUID_COL, nullable=False),
        sa.Column("quantity", sa.Numeric(12, 2), nullable=False),
        sa.Column("location_id", UUID_COL, nullable=True),
        sa.Column("stock_lot_id", UUID_COL, nullable=True),
        sa.Column("movement_ids", JSONB, nullable=True),
        sa.Column("reason", sa.Text(), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("used_by_id", UUID_COL, nullable=True),
        sa.Column("used_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["encounter_id"], ["ed_encounters.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["item_id"], ["inventory_items.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["location_id"], ["inventory_stock_locations.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["patient_id"], ["patients.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["stock_lot_id"], ["inventory_stock_lots.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["used_by_id"], ["users.id"], ondelete="SET NULL"),
    )
    op.create_index("ix_ed_supply_usage_encounter_time", "ed_supply_usages", ["encounter_id", "used_at"])
    op.create_index("ix_ed_supply_usage_item_time", "ed_supply_usages", ["item_id", "used_at"])
    op.create_index("ix_ed_supply_usage_location_time", "ed_supply_usages", ["location_id", "used_at"])
    for column in ("patient_id", "stock_lot_id", "used_by_id"):
        op.create_index(op.f(f"ix_ed_supply_usages_{column}"), "ed_supply_usages", [column])

    op.create_table(
        "ed_escalation_events",
        sa.Column("id", UUID_COL, primary_key=True, default=uuid.uuid4),
        sa.Column("encounter_id", UUID_COL, nullable=True),
        sa.Column("patient_id", UUID_COL, nullable=True),
        sa.Column("department_id", UUID_COL, nullable=True),
        sa.Column("alert_type", sa.String(length=80), nullable=False),
        sa.Column("priority", sa.String(length=20), nullable=False, server_default="warning"),
        sa.Column("threshold_minutes", sa.Integer(), nullable=True),
        sa.Column("observed_minutes", sa.Integer(), nullable=True),
        sa.Column("message", sa.Text(), nullable=False),
        sa.Column("status", sa.String(length=40), nullable=False, server_default="open"),
        sa.Column("dedupe_key", sa.String(length=255), nullable=False),
        sa.Column("resolved_by_id", UUID_COL, nullable=True),
        sa.Column("resolved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("metadata_json", JSONB, nullable=True),
        sa.Column("created_by_id", UUID_COL, nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["created_by_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["department_id"], ["departments.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["encounter_id"], ["ed_encounters.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["patient_id"], ["patients.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["resolved_by_id"], ["users.id"], ondelete="SET NULL"),
        sa.UniqueConstraint("dedupe_key", name="uq_ed_escalation_events_dedupe"),
    )
    op.create_index("ix_ed_escalations_encounter_status", "ed_escalation_events", ["encounter_id", "status"])
    op.create_index("ix_ed_escalations_type_status", "ed_escalation_events", ["alert_type", "status"])
    op.create_index("ix_ed_escalations_priority_created", "ed_escalation_events", ["priority", "created_at"])
    for column in ("patient_id", "department_id", "alert_type", "priority", "status", "dedupe_key", "resolved_by_id", "resolved_at", "created_by_id"):
        op.create_index(op.f(f"ix_ed_escalation_events_{column}"), "ed_escalation_events", [column])

    op.create_table(
        "ed_audit_events",
        sa.Column("id", UUID_COL, primary_key=True, default=uuid.uuid4),
        sa.Column("actor_id", UUID_COL, nullable=True),
        sa.Column("entity_type", sa.String(length=80), nullable=False),
        sa.Column("entity_id", sa.String(length=120), nullable=True),
        sa.Column("action", sa.String(length=120), nullable=False),
        sa.Column("encounter_id", UUID_COL, nullable=True),
        sa.Column("patient_id", UUID_COL, nullable=True),
        sa.Column("department_id", UUID_COL, nullable=True),
        sa.Column("details", JSONB, nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["actor_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["department_id"], ["departments.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["encounter_id"], ["ed_encounters.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["patient_id"], ["patients.id"], ondelete="SET NULL"),
    )
    op.create_index("ix_ed_audit_events_entity", "ed_audit_events", ["entity_type", "entity_id"])
    op.create_index("ix_ed_audit_events_encounter_time", "ed_audit_events", ["encounter_id", "created_at"])
    op.create_index("ix_ed_audit_events_patient_time", "ed_audit_events", ["patient_id", "created_at"])
    for column in ("actor_id", "entity_type", "entity_id", "action", "department_id", "created_at"):
        op.create_index(op.f(f"ix_ed_audit_events_{column}"), "ed_audit_events", [column])

    conn = op.get_bind()
    for level, code, name, color_token, triage, provider, escalation, critical in (
        (1, "ESI-1", "Resuscitation", "red", 0, 0, 5, True),
        (2, "ESI-2", "Emergent", "orange", 5, 10, 15, True),
        (3, "ESI-3", "Urgent", "yellow", 10, 30, 45, False),
        (4, "ESI-4", "Less urgent", "blue", 20, 60, 90, False),
        (5, "ESI-5", "Non-urgent", "green", 30, 120, 180, False),
    ):
        conn.execute(
            sa.text(
                """
                INSERT INTO ed_acuity_levels (
                    id, system, level, code, name, color_token,
                    target_triage_minutes, target_provider_minutes,
                    escalation_minutes, is_critical, is_active, created_at, updated_at
                )
                VALUES (
                    :id, 'ESI', :level, :code, :name, :color_token,
                    :triage, :provider, :escalation, :critical, TRUE, now(), now()
                )
                """
            ),
            {
                "id": uuid.uuid4(),
                "level": level,
                "code": code,
                "name": name,
                "color_token": color_token,
                "triage": triage,
                "provider": provider,
                "escalation": escalation,
                "critical": critical,
            },
        )

    er_department = conn.execute(
        sa.text("SELECT id FROM departments WHERE code = 'ER' OR care_setting = 'emergency' ORDER BY code = 'ER' DESC LIMIT 1")
    ).scalar()
    emergency_stock = None
    if er_department:
        emergency_stock = conn.execute(
            sa.text(
                """
                SELECT id
                FROM inventory_stock_locations
                WHERE department_id = :department_id
                  AND location_type IN ('emergency_stock', 'department_depot')
                ORDER BY location_type = 'emergency_stock' DESC
                LIMIT 1
                """
            ),
            {"department_id": er_department},
        ).scalar()
        for room_number, name, room_type, trauma, isolation, telemetry, hallway in (
            ("TR-1", "Trauma bay 1", "trauma_bay", True, True, True, False),
            ("TR-2", "Trauma bay 2", "trauma_bay", True, True, True, False),
            ("ED-01", "Exam room 1", "exam_room", False, True, True, False),
            ("OBS-01", "Observation bed 1", "observation_bed", False, False, True, False),
            ("HW-01", "Hallway bed 1", "hallway_bed", False, False, False, True),
        ):
            conn.execute(
                sa.text(
                    """
                    INSERT INTO ed_rooms (
                        id, department_id, stock_location_id, room_number, name, room_type,
                        status, trauma_capable, isolation_capable, telemetry_capable,
                        hallway, created_at, updated_at
                    )
                    VALUES (
                        :id, :department_id, :stock_location_id, :room_number, :name, :room_type,
                        'available', :trauma, :isolation, :telemetry, :hallway, now(), now()
                    )
                    """
                ),
                {
                    "id": uuid.uuid4(),
                    "department_id": er_department,
                    "stock_location_id": emergency_stock,
                    "room_number": room_number,
                    "name": name,
                    "room_type": room_type,
                    "trauma": trauma,
                    "isolation": isolation,
                    "telemetry": telemetry,
                    "hallway": hallway,
                },
            )

    staff_rows = conn.execute(
        sa.text(
            """
            SELECT sp.id
            FROM staff_profiles sp
            JOIN users u ON u.id = sp.user_id
            LEFT JOIN departments d ON d.id = sp.department_id
            WHERE u.role IN ('doctor', 'nurse', 'receptionist', 'department_manager')
              AND d.care_setting = 'emergency'
            """
        )
    ).mappings().all()
    for staff in staff_rows:
        existing = conn.execute(
            sa.text(
                """
                SELECT id
                FROM staff_module_assignments
                WHERE staff_profile_id = :staff_profile_id AND module_key = 'emergency'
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
                    WHERE staff_profile_id = :staff_profile_id AND module_key = 'emergency'
                    """
                ),
                {"staff_profile_id": staff["id"]},
            )
        else:
            conn.execute(
                sa.text(
                    """
                    INSERT INTO staff_module_assignments (id, staff_profile_id, module_key, is_active, created_at, updated_at)
                    VALUES (:id, :staff_profile_id, 'emergency', TRUE, now(), now())
                    """
                ),
                {"id": uuid.uuid4(), "staff_profile_id": staff["id"]},
            )


def downgrade() -> None:
    op.drop_table("ed_audit_events")
    op.drop_table("ed_escalation_events")
    op.drop_table("ed_supply_usages")
    op.drop_table("ed_room_assignments")
    op.drop_table("ed_encounters")
    op.drop_table("ed_rooms")
    op.drop_table("ed_acuity_levels")

