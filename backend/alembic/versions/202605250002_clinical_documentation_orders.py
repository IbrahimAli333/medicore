"""clinical documentation and physician orders

Revision ID: 202605250002
Revises: 202605250001
Create Date: 2026-05-25
"""

from __future__ import annotations

import uuid
from collections.abc import Sequence
from typing import Optional, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "202605250002"
down_revision: Optional[str] = "202605250001"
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
        "clinical_notes",
        sa.Column("id", UUID_COL, nullable=False),
        sa.Column("note_number", sa.String(length=80), nullable=False),
        sa.Column("patient_id", UUID_COL, nullable=False),
        sa.Column("visit_id", UUID_COL, nullable=True),
        sa.Column("admission_id", UUID_COL, nullable=True),
        sa.Column("ward_id", UUID_COL, nullable=True),
        sa.Column("bed_id", UUID_COL, nullable=True),
        sa.Column("author_id", UUID_COL, nullable=False),
        sa.Column("author_staff_profile_id", UUID_COL, nullable=True),
        sa.Column("note_type", sa.String(length=80), nullable=False),
        sa.Column("status", sa.String(length=40), nullable=False),
        sa.Column("title", sa.String(length=255), nullable=False),
        sa.Column("body", sa.Text(), nullable=True),
        sa.Column("subjective", sa.Text(), nullable=True),
        sa.Column("objective", sa.Text(), nullable=True),
        sa.Column("assessment", sa.Text(), nullable=True),
        sa.Column("plan", sa.Text(), nullable=True),
        sa.Column("is_critical", sa.Boolean(), nullable=False),
        sa.Column("attachments_json", JSONB, nullable=True),
        sa.Column("references_json", JSONB, nullable=True),
        sa.Column("signed_by_id", UUID_COL, nullable=True),
        sa.Column("signed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("amended_by_id", UUID_COL, nullable=True),
        sa.Column("amended_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("archived_by_id", UUID_COL, nullable=True),
        sa.Column("archived_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("metadata_json", JSONB, nullable=True),
        sa.Column("created_by_id", UUID_COL, nullable=True),
        sa.Column("updated_by_id", UUID_COL, nullable=True),
        *_timestamps(),
        sa.ForeignKeyConstraint(["admission_id"], ["inpatient_admissions.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["amended_by_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["archived_by_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["author_id"], ["users.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["author_staff_profile_id"], ["staff_profiles.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["bed_id"], ["inpatient_beds.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["created_by_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["patient_id"], ["patients.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["signed_by_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["updated_by_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["visit_id"], ["visits.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["ward_id"], ["inpatient_wards.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("note_number", name="uq_clinical_notes_number"),
    )
    op.create_index("ix_clinical_notes_patient_status", "clinical_notes", ["patient_id", "status"])
    op.create_index("ix_clinical_notes_visit_type", "clinical_notes", ["visit_id", "note_type"])
    op.create_index("ix_clinical_notes_admission_type", "clinical_notes", ["admission_id", "note_type"])
    op.create_index("ix_clinical_notes_author_status", "clinical_notes", ["author_id", "status"])
    op.create_index("ix_clinical_notes_signed_status", "clinical_notes", ["signed_at", "status"])
    for column in ("note_number", "ward_id", "bed_id", "author_staff_profile_id", "note_type", "status", "is_critical", "signed_by_id", "amended_by_id", "archived_by_id", "created_by_id", "updated_by_id"):
        op.create_index(op.f(f"ix_clinical_notes_{column}"), "clinical_notes", [column])

    op.create_table(
        "clinical_note_addenda",
        sa.Column("id", UUID_COL, nullable=False),
        sa.Column("note_id", UUID_COL, nullable=False),
        sa.Column("author_id", UUID_COL, nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("signed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("metadata_json", JSONB, nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["author_id"], ["users.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["note_id"], ["clinical_notes.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_clinical_note_addenda_note_time", "clinical_note_addenda", ["note_id", "created_at"])
    op.create_index("ix_clinical_note_addenda_author_time", "clinical_note_addenda", ["author_id", "created_at"])
    op.create_index(op.f("ix_clinical_note_addenda_signed_at"), "clinical_note_addenda", ["signed_at"])

    op.create_table(
        "clinical_note_revisions",
        sa.Column("id", UUID_COL, nullable=False),
        sa.Column("note_id", UUID_COL, nullable=False),
        sa.Column("actor_id", UUID_COL, nullable=True),
        sa.Column("action", sa.String(length=80), nullable=False),
        sa.Column("previous_status", sa.String(length=40), nullable=True),
        sa.Column("new_status", sa.String(length=40), nullable=True),
        sa.Column("reason", sa.Text(), nullable=True),
        sa.Column("snapshot_json", JSONB, nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["actor_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["note_id"], ["clinical_notes.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_clinical_note_revisions_note_time", "clinical_note_revisions", ["note_id", "created_at"])
    op.create_index("ix_clinical_note_revisions_action_time", "clinical_note_revisions", ["action", "created_at"])
    op.create_index(op.f("ix_clinical_note_revisions_actor_id"), "clinical_note_revisions", ["actor_id"])

    op.create_table(
        "clinical_orders",
        sa.Column("id", UUID_COL, nullable=False),
        sa.Column("order_number", sa.String(length=80), nullable=False),
        sa.Column("patient_id", UUID_COL, nullable=False),
        sa.Column("visit_id", UUID_COL, nullable=True),
        sa.Column("admission_id", UUID_COL, nullable=True),
        sa.Column("ordering_provider_id", UUID_COL, nullable=False),
        sa.Column("order_type", sa.String(length=80), nullable=False),
        sa.Column("status", sa.String(length=40), nullable=False),
        sa.Column("priority", sa.String(length=40), nullable=False),
        sa.Column("title", sa.String(length=255), nullable=False),
        sa.Column("instructions", sa.Text(), nullable=True),
        sa.Column("clinical_indication", sa.Text(), nullable=True),
        sa.Column("target_department_id", UUID_COL, nullable=True),
        sa.Column("assigned_to_id", UUID_COL, nullable=True),
        sa.Column("assigned_staff_profile_id", UUID_COL, nullable=True),
        sa.Column("due_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("acknowledged_by_id", UUID_COL, nullable=True),
        sa.Column("acknowledged_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("started_by_id", UUID_COL, nullable=True),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completed_by_id", UUID_COL, nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("cancelled_by_id", UUID_COL, nullable=True),
        sa.Column("cancelled_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("cancel_reason", sa.Text(), nullable=True),
        sa.Column("linked_medication_order_id", UUID_COL, nullable=True),
        sa.Column("linked_lab_order_id", UUID_COL, nullable=True),
        sa.Column("linked_imaging_order_id", UUID_COL, nullable=True),
        sa.Column("linked_inpatient_task_id", UUID_COL, nullable=True),
        sa.Column("references_json", JSONB, nullable=True),
        sa.Column("metadata_json", JSONB, nullable=True),
        sa.Column("created_by_id", UUID_COL, nullable=True),
        sa.Column("updated_by_id", UUID_COL, nullable=True),
        *_timestamps(),
        sa.ForeignKeyConstraint(["acknowledged_by_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["admission_id"], ["inpatient_admissions.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["assigned_staff_profile_id"], ["staff_profiles.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["assigned_to_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["cancelled_by_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["completed_by_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["created_by_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["linked_imaging_order_id"], ["imaging_orders.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["linked_inpatient_task_id"], ["inpatient_tasks.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["linked_lab_order_id"], ["lab_orders.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["linked_medication_order_id"], ["pharmacy_medication_orders.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["ordering_provider_id"], ["users.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["patient_id"], ["patients.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["started_by_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["target_department_id"], ["departments.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["updated_by_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["visit_id"], ["visits.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("order_number", name="uq_clinical_orders_number"),
    )
    op.create_index("ix_clinical_orders_patient_status", "clinical_orders", ["patient_id", "status"])
    op.create_index("ix_clinical_orders_admission_status", "clinical_orders", ["admission_id", "status"])
    op.create_index("ix_clinical_orders_visit_status", "clinical_orders", ["visit_id", "status"])
    op.create_index("ix_clinical_orders_type_status", "clinical_orders", ["order_type", "status"])
    op.create_index("ix_clinical_orders_provider_status", "clinical_orders", ["ordering_provider_id", "status"])
    op.create_index("ix_clinical_orders_due_status", "clinical_orders", ["due_at", "status"])
    for column in ("order_number", "priority", "target_department_id", "assigned_to_id", "assigned_staff_profile_id", "acknowledged_by_id", "started_by_id", "completed_by_id", "cancelled_by_id", "linked_medication_order_id", "linked_lab_order_id", "linked_imaging_order_id", "linked_inpatient_task_id", "created_by_id", "updated_by_id"):
        op.create_index(op.f(f"ix_clinical_orders_{column}"), "clinical_orders", [column])

    op.create_table(
        "clinical_care_plans",
        sa.Column("id", UUID_COL, nullable=False),
        sa.Column("patient_id", UUID_COL, nullable=False),
        sa.Column("visit_id", UUID_COL, nullable=True),
        sa.Column("admission_id", UUID_COL, nullable=True),
        sa.Column("title", sa.String(length=255), nullable=False),
        sa.Column("diagnosis", sa.String(length=255), nullable=True),
        sa.Column("summary", sa.Text(), nullable=True),
        sa.Column("status", sa.String(length=40), nullable=False),
        sa.Column("assigned_to_id", UUID_COL, nullable=True),
        sa.Column("assigned_staff_profile_id", UUID_COL, nullable=True),
        sa.Column("next_reassessment_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_reassessed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("metadata_json", JSONB, nullable=True),
        sa.Column("created_by_id", UUID_COL, nullable=True),
        sa.Column("updated_by_id", UUID_COL, nullable=True),
        *_timestamps(),
        sa.ForeignKeyConstraint(["admission_id"], ["inpatient_admissions.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["assigned_staff_profile_id"], ["staff_profiles.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["assigned_to_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["created_by_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["patient_id"], ["patients.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["updated_by_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["visit_id"], ["visits.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_clinical_care_plans_patient_status", "clinical_care_plans", ["patient_id", "status"])
    op.create_index("ix_clinical_care_plans_admission_status", "clinical_care_plans", ["admission_id", "status"])
    op.create_index("ix_clinical_care_plans_reassessment", "clinical_care_plans", ["next_reassessment_at", "status"])
    for column in ("visit_id", "assigned_to_id", "assigned_staff_profile_id", "last_reassessed_at", "completed_at", "created_by_id", "updated_by_id"):
        op.create_index(op.f(f"ix_clinical_care_plans_{column}"), "clinical_care_plans", [column])

    op.create_table(
        "clinical_care_plan_goals",
        sa.Column("id", UUID_COL, nullable=False),
        sa.Column("care_plan_id", UUID_COL, nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("target_date", sa.DateTime(timezone=True), nullable=True),
        sa.Column("status", sa.String(length=40), nullable=False),
        sa.Column("created_by_id", UUID_COL, nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["care_plan_id"], ["clinical_care_plans.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["created_by_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_clinical_care_plan_goals_plan_status", "clinical_care_plan_goals", ["care_plan_id", "status"])
    op.create_index(op.f("ix_clinical_care_plan_goals_target_date"), "clinical_care_plan_goals", ["target_date"])
    op.create_index(op.f("ix_clinical_care_plan_goals_created_by_id"), "clinical_care_plan_goals", ["created_by_id"])

    op.create_table(
        "clinical_care_plan_interventions",
        sa.Column("id", UUID_COL, nullable=False),
        sa.Column("care_plan_id", UUID_COL, nullable=False),
        sa.Column("goal_id", UUID_COL, nullable=True),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("frequency", sa.String(length=120), nullable=True),
        sa.Column("assigned_to_id", UUID_COL, nullable=True),
        sa.Column("status", sa.String(length=40), nullable=False),
        sa.Column("due_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_by_id", UUID_COL, nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["assigned_to_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["care_plan_id"], ["clinical_care_plans.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["created_by_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["goal_id"], ["clinical_care_plan_goals.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_clinical_care_plan_interventions_plan_status", "clinical_care_plan_interventions", ["care_plan_id", "status"])
    op.create_index("ix_clinical_care_plan_interventions_assignee", "clinical_care_plan_interventions", ["assigned_to_id", "status"])
    op.create_index(op.f("ix_clinical_care_plan_interventions_goal_id"), "clinical_care_plan_interventions", ["goal_id"])
    op.create_index(op.f("ix_clinical_care_plan_interventions_due_at"), "clinical_care_plan_interventions", ["due_at"])
    op.create_index(op.f("ix_clinical_care_plan_interventions_created_by_id"), "clinical_care_plan_interventions", ["created_by_id"])

    op.create_table(
        "clinical_care_plan_progress",
        sa.Column("id", UUID_COL, nullable=False),
        sa.Column("care_plan_id", UUID_COL, nullable=False),
        sa.Column("goal_id", UUID_COL, nullable=True),
        sa.Column("intervention_id", UUID_COL, nullable=True),
        sa.Column("author_id", UUID_COL, nullable=False),
        sa.Column("progress_note", sa.Text(), nullable=False),
        sa.Column("status", sa.String(length=40), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["author_id"], ["users.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["care_plan_id"], ["clinical_care_plans.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["goal_id"], ["clinical_care_plan_goals.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["intervention_id"], ["clinical_care_plan_interventions.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_clinical_care_plan_progress_plan_time", "clinical_care_plan_progress", ["care_plan_id", "created_at"])
    op.create_index(op.f("ix_clinical_care_plan_progress_goal_id"), "clinical_care_plan_progress", ["goal_id"])
    op.create_index(op.f("ix_clinical_care_plan_progress_intervention_id"), "clinical_care_plan_progress", ["intervention_id"])
    op.create_index(op.f("ix_clinical_care_plan_progress_author_id"), "clinical_care_plan_progress", ["author_id"])
    op.create_index(op.f("ix_clinical_care_plan_progress_status"), "clinical_care_plan_progress", ["status"])

    op.create_table(
        "clinical_discharge_summaries",
        sa.Column("id", UUID_COL, nullable=False),
        sa.Column("patient_id", UUID_COL, nullable=False),
        sa.Column("visit_id", UUID_COL, nullable=True),
        sa.Column("admission_id", UUID_COL, nullable=True),
        sa.Column("note_id", UUID_COL, nullable=True),
        sa.Column("status", sa.String(length=40), nullable=False),
        sa.Column("disposition", sa.String(length=60), nullable=False),
        sa.Column("summary", sa.Text(), nullable=False),
        sa.Column("discharge_instructions", sa.Text(), nullable=True),
        sa.Column("follow_up_plan", sa.Text(), nullable=True),
        sa.Column("medication_reconciliation", JSONB, nullable=True),
        sa.Column("prepared_by_id", UUID_COL, nullable=False),
        sa.Column("signed_by_id", UUID_COL, nullable=True),
        sa.Column("signed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("archived_by_id", UUID_COL, nullable=True),
        sa.Column("archived_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_by_id", UUID_COL, nullable=True),
        sa.Column("updated_by_id", UUID_COL, nullable=True),
        *_timestamps(),
        sa.ForeignKeyConstraint(["admission_id"], ["inpatient_admissions.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["archived_by_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["created_by_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["note_id"], ["clinical_notes.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["patient_id"], ["patients.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["prepared_by_id"], ["users.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["signed_by_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["updated_by_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["visit_id"], ["visits.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_clinical_discharge_summaries_patient_status", "clinical_discharge_summaries", ["patient_id", "status"])
    op.create_index("ix_clinical_discharge_summaries_admission_status", "clinical_discharge_summaries", ["admission_id", "status"])
    op.create_index("ix_clinical_discharge_summaries_disposition", "clinical_discharge_summaries", ["disposition", "created_at"])
    for column in ("visit_id", "note_id", "prepared_by_id", "signed_by_id", "signed_at", "archived_by_id", "archived_at", "created_by_id", "updated_by_id"):
        op.create_index(op.f(f"ix_clinical_discharge_summaries_{column}"), "clinical_discharge_summaries", [column])

    op.create_table(
        "clinical_audit_events",
        sa.Column("id", UUID_COL, nullable=False),
        sa.Column("actor_id", UUID_COL, nullable=True),
        sa.Column("entity_type", sa.String(length=100), nullable=False),
        sa.Column("entity_id", sa.String(length=80), nullable=True),
        sa.Column("action", sa.String(length=100), nullable=False),
        sa.Column("patient_id", UUID_COL, nullable=True),
        sa.Column("visit_id", UUID_COL, nullable=True),
        sa.Column("admission_id", UUID_COL, nullable=True),
        sa.Column("details", JSONB, nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["actor_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["admission_id"], ["inpatient_admissions.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["patient_id"], ["patients.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["visit_id"], ["visits.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_clinical_audit_events_entity", "clinical_audit_events", ["entity_type", "entity_id"])
    op.create_index("ix_clinical_audit_events_patient_time", "clinical_audit_events", ["patient_id", "created_at"])
    op.create_index("ix_clinical_audit_events_admission_time", "clinical_audit_events", ["admission_id", "created_at"])
    for column in ("actor_id", "action", "visit_id"):
        op.create_index(op.f(f"ix_clinical_audit_events_{column}"), "clinical_audit_events", [column])

    conn = op.get_bind()
    staff_rows = conn.execute(
        sa.text(
            """
            SELECT sp.id
            FROM staff_profiles sp
            JOIN users u ON u.id = sp.user_id
            WHERE u.role::text IN (
                'doctor', 'nurse', 'lab_technician', 'radiology_technician',
                'radiologist', 'pharmacist', 'department_manager'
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
                WHERE staff_profile_id = :staff_profile_id AND module_key = 'clinical'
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
                    WHERE staff_profile_id = :staff_profile_id AND module_key = 'clinical'
                    """
                ),
                {"staff_profile_id": staff["id"]},
            )
        else:
            conn.execute(
                sa.text(
                    """
                    INSERT INTO staff_module_assignments (id, staff_profile_id, module_key, is_active, created_at, updated_at)
                    VALUES (:id, :staff_profile_id, 'clinical', TRUE, now(), now())
                    """
                ),
                {"id": uuid.uuid4(), "staff_profile_id": staff["id"]},
            )


def downgrade() -> None:
    op.drop_table("clinical_audit_events")
    op.drop_table("clinical_discharge_summaries")
    op.drop_table("clinical_care_plan_progress")
    op.drop_table("clinical_care_plan_interventions")
    op.drop_table("clinical_care_plan_goals")
    op.drop_table("clinical_care_plans")
    op.drop_table("clinical_orders")
    op.drop_table("clinical_note_revisions")
    op.drop_table("clinical_note_addenda")
    op.drop_table("clinical_notes")
