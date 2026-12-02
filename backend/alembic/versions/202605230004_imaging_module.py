"""imaging module

Revision ID: 202605230004
Revises: 202605230003
Create Date: 2026-05-23 00:00:00.000000
"""

import uuid
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "202605230004"
down_revision: Union[str, None] = "202605230003"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "imaging_modality_catalog",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("code", sa.String(length=50), nullable=False),
        sa.Column("name", sa.String(length=100), nullable=False),
        sa.Column("description", sa.String(length=255), nullable=True),
        sa.Column("is_active", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        sa.Column("created_by_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("updated_by_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["created_by_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["updated_by_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_imaging_modality_catalog_code"), "imaging_modality_catalog", ["code"], unique=True)
    op.create_index(op.f("ix_imaging_modality_catalog_created_by_id"), "imaging_modality_catalog", ["created_by_id"], unique=False)
    op.create_index(op.f("ix_imaging_modality_catalog_is_active"), "imaging_modality_catalog", ["is_active"], unique=False)
    op.create_index(op.f("ix_imaging_modality_catalog_name"), "imaging_modality_catalog", ["name"], unique=False)
    op.create_index(op.f("ix_imaging_modality_catalog_updated_by_id"), "imaging_modality_catalog", ["updated_by_id"], unique=False)
    op.create_index("ix_imaging_modality_catalog_active_code", "imaging_modality_catalog", ["is_active", "code"], unique=False)

    modality_table = sa.table(
        "imaging_modality_catalog",
        sa.column("id", postgresql.UUID(as_uuid=True)),
        sa.column("code", sa.String()),
        sa.column("name", sa.String()),
        sa.column("description", sa.String()),
        sa.column("is_active", sa.Boolean()),
    )
    op.bulk_insert(
        modality_table,
        [
            {
                "id": uuid.UUID("11111111-2300-4004-8000-000000000001"),
                "code": "XRAY",
                "name": "XRAY",
                "description": "Plain radiography modality",
                "is_active": True,
            },
            {
                "id": uuid.UUID("11111111-2300-4004-8000-000000000002"),
                "code": "CT",
                "name": "CT",
                "description": "Computed tomography modality",
                "is_active": True,
            },
            {
                "id": uuid.UUID("11111111-2300-4004-8000-000000000003"),
                "code": "MRI",
                "name": "MRI",
                "description": "Magnetic resonance imaging modality",
                "is_active": True,
            },
            {
                "id": uuid.UUID("11111111-2300-4004-8000-000000000004"),
                "code": "Ultrasound",
                "name": "Ultrasound",
                "description": "Diagnostic ultrasound modality",
                "is_active": True,
            },
            {
                "id": uuid.UUID("11111111-2300-4004-8000-000000000005"),
                "code": "Mammography",
                "name": "Mammography",
                "description": "Breast imaging modality",
                "is_active": True,
            },
            {
                "id": uuid.UUID("11111111-2300-4004-8000-000000000006"),
                "code": "Nuclear medicine",
                "name": "Nuclear medicine",
                "description": "Nuclear medicine imaging modality",
                "is_active": True,
            },
        ],
    )

    op.create_table(
        "imaging_orders",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("order_number", sa.String(length=64), nullable=False),
        sa.Column("patient_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("visit_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("ordering_provider_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("department_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("modality_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("modality_code", sa.String(length=50), nullable=False),
        sa.Column("modality_name", sa.String(length=100), nullable=False),
        sa.Column("assigned_radiologist_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("technologist_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("status", sa.String(length=50), server_default="ordered", nullable=False),
        sa.Column("priority", sa.String(length=50), server_default="routine", nullable=False),
        sa.Column("body_part", sa.String(length=120), nullable=False),
        sa.Column("study_description", sa.String(length=255), nullable=False),
        sa.Column("clinical_indication", sa.Text(), nullable=True),
        sa.Column("has_critical_finding", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column("ordered_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("scheduled_start_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("scheduled_end_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("checked_in_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("cancelled_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("cancel_reason", sa.Text(), nullable=True),
        sa.Column("created_by_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("updated_by_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["assigned_radiologist_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["created_by_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["department_id"], ["departments.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["modality_id"], ["imaging_modality_catalog.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["ordering_provider_id"], ["users.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["patient_id"], ["patients.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["technologist_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["updated_by_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["visit_id"], ["visits.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_imaging_orders_assigned_radiologist_id"), "imaging_orders", ["assigned_radiologist_id"], unique=False)
    op.create_index(op.f("ix_imaging_orders_body_part"), "imaging_orders", ["body_part"], unique=False)
    op.create_index(op.f("ix_imaging_orders_checked_in_at"), "imaging_orders", ["checked_in_at"], unique=False)
    op.create_index(op.f("ix_imaging_orders_completed_at"), "imaging_orders", ["completed_at"], unique=False)
    op.create_index(op.f("ix_imaging_orders_created_by_id"), "imaging_orders", ["created_by_id"], unique=False)
    op.create_index(op.f("ix_imaging_orders_department_id"), "imaging_orders", ["department_id"], unique=False)
    op.create_index(op.f("ix_imaging_orders_has_critical_finding"), "imaging_orders", ["has_critical_finding"], unique=False)
    op.create_index(op.f("ix_imaging_orders_modality_code"), "imaging_orders", ["modality_code"], unique=False)
    op.create_index("ix_imaging_orders_modality_status", "imaging_orders", ["modality_code", "status"], unique=False)
    op.create_index(op.f("ix_imaging_orders_modality_id"), "imaging_orders", ["modality_id"], unique=False)
    op.create_index(op.f("ix_imaging_orders_order_number"), "imaging_orders", ["order_number"], unique=True)
    op.create_index(op.f("ix_imaging_orders_ordered_at"), "imaging_orders", ["ordered_at"], unique=False)
    op.create_index(op.f("ix_imaging_orders_ordering_provider_id"), "imaging_orders", ["ordering_provider_id"], unique=False)
    op.create_index("ix_imaging_orders_provider_status", "imaging_orders", ["ordering_provider_id", "status"], unique=False)
    op.create_index(op.f("ix_imaging_orders_patient_id"), "imaging_orders", ["patient_id"], unique=False)
    op.create_index("ix_imaging_orders_patient_status", "imaging_orders", ["patient_id", "status"], unique=False)
    op.create_index(op.f("ix_imaging_orders_priority"), "imaging_orders", ["priority"], unique=False)
    op.create_index(op.f("ix_imaging_orders_scheduled_end_at"), "imaging_orders", ["scheduled_end_at"], unique=False)
    op.create_index(op.f("ix_imaging_orders_scheduled_start_at"), "imaging_orders", ["scheduled_start_at"], unique=False)
    op.create_index("ix_imaging_orders_schedule_status", "imaging_orders", ["scheduled_start_at", "status"], unique=False)
    op.create_index(op.f("ix_imaging_orders_started_at"), "imaging_orders", ["started_at"], unique=False)
    op.create_index(op.f("ix_imaging_orders_status"), "imaging_orders", ["status"], unique=False)
    op.create_index(op.f("ix_imaging_orders_technologist_id"), "imaging_orders", ["technologist_id"], unique=False)
    op.create_index(op.f("ix_imaging_orders_updated_by_id"), "imaging_orders", ["updated_by_id"], unique=False)
    op.create_index(op.f("ix_imaging_orders_visit_id"), "imaging_orders", ["visit_id"], unique=False)
    op.create_index("ix_imaging_orders_visit_status", "imaging_orders", ["visit_id", "status"], unique=False)

    op.create_table(
        "imaging_reports",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("order_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("status", sa.String(length=50), server_default="draft", nullable=False),
        sa.Column("radiologist_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("technique", sa.Text(), nullable=True),
        sa.Column("findings", sa.Text(), nullable=True),
        sa.Column("impression", sa.Text(), nullable=True),
        sa.Column("recommendation", sa.Text(), nullable=True),
        sa.Column("dictated_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("finalized_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_by_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("updated_by_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["created_by_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["order_id"], ["imaging_orders.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["radiologist_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["updated_by_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("order_id", name="uq_imaging_reports_order"),
    )
    op.create_index(op.f("ix_imaging_reports_created_by_id"), "imaging_reports", ["created_by_id"], unique=False)
    op.create_index(op.f("ix_imaging_reports_dictated_at"), "imaging_reports", ["dictated_at"], unique=False)
    op.create_index(op.f("ix_imaging_reports_finalized_at"), "imaging_reports", ["finalized_at"], unique=False)
    op.create_index(op.f("ix_imaging_reports_order_id"), "imaging_reports", ["order_id"], unique=False)
    op.create_index(op.f("ix_imaging_reports_radiologist_id"), "imaging_reports", ["radiologist_id"], unique=False)
    op.create_index("ix_imaging_reports_radiologist_status", "imaging_reports", ["radiologist_id", "status"], unique=False)
    op.create_index(op.f("ix_imaging_reports_status"), "imaging_reports", ["status"], unique=False)
    op.create_index(op.f("ix_imaging_reports_updated_by_id"), "imaging_reports", ["updated_by_id"], unique=False)

    op.create_table(
        "imaging_critical_findings",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("order_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("report_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("patient_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("severity", sa.String(length=50), server_default="critical", nullable=False),
        sa.Column("finding", sa.Text(), nullable=False),
        sa.Column("notified_to", sa.String(length=255), nullable=False),
        sa.Column("notification_method", sa.String(length=50), server_default="phone", nullable=False),
        sa.Column("read_back_confirmed", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column("communicated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("communicated_by_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("acknowledged_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("acknowledged_by_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["acknowledged_by_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["communicated_by_id"], ["users.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["order_id"], ["imaging_orders.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["patient_id"], ["patients.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["report_id"], ["imaging_reports.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_imaging_critical_findings_acknowledged_at"), "imaging_critical_findings", ["acknowledged_at"], unique=False)
    op.create_index(op.f("ix_imaging_critical_findings_acknowledged_by_id"), "imaging_critical_findings", ["acknowledged_by_id"], unique=False)
    op.create_index(op.f("ix_imaging_critical_findings_communicated_at"), "imaging_critical_findings", ["communicated_at"], unique=False)
    op.create_index(op.f("ix_imaging_critical_findings_communicated_by_id"), "imaging_critical_findings", ["communicated_by_id"], unique=False)
    op.create_index(op.f("ix_imaging_critical_findings_order_id"), "imaging_critical_findings", ["order_id"], unique=False)
    op.create_index("ix_imaging_critical_findings_order_ack", "imaging_critical_findings", ["order_id", "acknowledged_at"], unique=False)
    op.create_index(op.f("ix_imaging_critical_findings_patient_id"), "imaging_critical_findings", ["patient_id"], unique=False)
    op.create_index("ix_imaging_critical_findings_patient_ack", "imaging_critical_findings", ["patient_id", "acknowledged_at"], unique=False)
    op.create_index(op.f("ix_imaging_critical_findings_read_back_confirmed"), "imaging_critical_findings", ["read_back_confirmed"], unique=False)
    op.create_index(op.f("ix_imaging_critical_findings_report_id"), "imaging_critical_findings", ["report_id"], unique=False)
    op.create_index(op.f("ix_imaging_critical_findings_severity"), "imaging_critical_findings", ["severity"], unique=False)

    op.create_table(
        "imaging_audit_events",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("actor_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("entity_type", sa.String(length=100), nullable=False),
        sa.Column("entity_id", sa.String(length=64), nullable=True),
        sa.Column("action", sa.String(length=100), nullable=False),
        sa.Column("patient_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("order_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("report_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("critical_finding_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("details", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["actor_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["critical_finding_id"], ["imaging_critical_findings.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["order_id"], ["imaging_orders.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["patient_id"], ["patients.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["report_id"], ["imaging_reports.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_imaging_audit_events_action"), "imaging_audit_events", ["action"], unique=False)
    op.create_index(op.f("ix_imaging_audit_events_actor_id"), "imaging_audit_events", ["actor_id"], unique=False)
    op.create_index(op.f("ix_imaging_audit_events_critical_finding_id"), "imaging_audit_events", ["critical_finding_id"], unique=False)
    op.create_index("ix_imaging_audit_events_entity", "imaging_audit_events", ["entity_type", "entity_id"], unique=False)
    op.create_index(op.f("ix_imaging_audit_events_entity_id"), "imaging_audit_events", ["entity_id"], unique=False)
    op.create_index(op.f("ix_imaging_audit_events_entity_type"), "imaging_audit_events", ["entity_type"], unique=False)
    op.create_index(op.f("ix_imaging_audit_events_order_id"), "imaging_audit_events", ["order_id"], unique=False)
    op.create_index("ix_imaging_audit_events_order_created", "imaging_audit_events", ["order_id", "created_at"], unique=False)
    op.create_index(op.f("ix_imaging_audit_events_patient_id"), "imaging_audit_events", ["patient_id"], unique=False)
    op.create_index("ix_imaging_audit_events_patient_created", "imaging_audit_events", ["patient_id", "created_at"], unique=False)
    op.create_index(op.f("ix_imaging_audit_events_report_id"), "imaging_audit_events", ["report_id"], unique=False)


def downgrade() -> None:
    op.drop_index(op.f("ix_imaging_audit_events_report_id"), table_name="imaging_audit_events")
    op.drop_index("ix_imaging_audit_events_patient_created", table_name="imaging_audit_events")
    op.drop_index(op.f("ix_imaging_audit_events_patient_id"), table_name="imaging_audit_events")
    op.drop_index("ix_imaging_audit_events_order_created", table_name="imaging_audit_events")
    op.drop_index(op.f("ix_imaging_audit_events_order_id"), table_name="imaging_audit_events")
    op.drop_index(op.f("ix_imaging_audit_events_entity_type"), table_name="imaging_audit_events")
    op.drop_index(op.f("ix_imaging_audit_events_entity_id"), table_name="imaging_audit_events")
    op.drop_index("ix_imaging_audit_events_entity", table_name="imaging_audit_events")
    op.drop_index(op.f("ix_imaging_audit_events_critical_finding_id"), table_name="imaging_audit_events")
    op.drop_index(op.f("ix_imaging_audit_events_actor_id"), table_name="imaging_audit_events")
    op.drop_index(op.f("ix_imaging_audit_events_action"), table_name="imaging_audit_events")
    op.drop_table("imaging_audit_events")

    op.drop_index(op.f("ix_imaging_critical_findings_severity"), table_name="imaging_critical_findings")
    op.drop_index(op.f("ix_imaging_critical_findings_report_id"), table_name="imaging_critical_findings")
    op.drop_index(op.f("ix_imaging_critical_findings_read_back_confirmed"), table_name="imaging_critical_findings")
    op.drop_index("ix_imaging_critical_findings_patient_ack", table_name="imaging_critical_findings")
    op.drop_index(op.f("ix_imaging_critical_findings_patient_id"), table_name="imaging_critical_findings")
    op.drop_index("ix_imaging_critical_findings_order_ack", table_name="imaging_critical_findings")
    op.drop_index(op.f("ix_imaging_critical_findings_order_id"), table_name="imaging_critical_findings")
    op.drop_index(op.f("ix_imaging_critical_findings_communicated_by_id"), table_name="imaging_critical_findings")
    op.drop_index(op.f("ix_imaging_critical_findings_communicated_at"), table_name="imaging_critical_findings")
    op.drop_index(op.f("ix_imaging_critical_findings_acknowledged_by_id"), table_name="imaging_critical_findings")
    op.drop_index(op.f("ix_imaging_critical_findings_acknowledged_at"), table_name="imaging_critical_findings")
    op.drop_table("imaging_critical_findings")

    op.drop_index(op.f("ix_imaging_reports_updated_by_id"), table_name="imaging_reports")
    op.drop_index(op.f("ix_imaging_reports_status"), table_name="imaging_reports")
    op.drop_index("ix_imaging_reports_radiologist_status", table_name="imaging_reports")
    op.drop_index(op.f("ix_imaging_reports_radiologist_id"), table_name="imaging_reports")
    op.drop_index(op.f("ix_imaging_reports_order_id"), table_name="imaging_reports")
    op.drop_index(op.f("ix_imaging_reports_finalized_at"), table_name="imaging_reports")
    op.drop_index(op.f("ix_imaging_reports_dictated_at"), table_name="imaging_reports")
    op.drop_index(op.f("ix_imaging_reports_created_by_id"), table_name="imaging_reports")
    op.drop_table("imaging_reports")

    op.drop_index("ix_imaging_orders_visit_status", table_name="imaging_orders")
    op.drop_index(op.f("ix_imaging_orders_visit_id"), table_name="imaging_orders")
    op.drop_index(op.f("ix_imaging_orders_updated_by_id"), table_name="imaging_orders")
    op.drop_index(op.f("ix_imaging_orders_technologist_id"), table_name="imaging_orders")
    op.drop_index(op.f("ix_imaging_orders_status"), table_name="imaging_orders")
    op.drop_index(op.f("ix_imaging_orders_started_at"), table_name="imaging_orders")
    op.drop_index("ix_imaging_orders_schedule_status", table_name="imaging_orders")
    op.drop_index(op.f("ix_imaging_orders_scheduled_start_at"), table_name="imaging_orders")
    op.drop_index(op.f("ix_imaging_orders_scheduled_end_at"), table_name="imaging_orders")
    op.drop_index(op.f("ix_imaging_orders_priority"), table_name="imaging_orders")
    op.drop_index("ix_imaging_orders_patient_status", table_name="imaging_orders")
    op.drop_index(op.f("ix_imaging_orders_patient_id"), table_name="imaging_orders")
    op.drop_index("ix_imaging_orders_provider_status", table_name="imaging_orders")
    op.drop_index(op.f("ix_imaging_orders_ordering_provider_id"), table_name="imaging_orders")
    op.drop_index(op.f("ix_imaging_orders_ordered_at"), table_name="imaging_orders")
    op.drop_index(op.f("ix_imaging_orders_order_number"), table_name="imaging_orders")
    op.drop_index(op.f("ix_imaging_orders_modality_id"), table_name="imaging_orders")
    op.drop_index("ix_imaging_orders_modality_status", table_name="imaging_orders")
    op.drop_index(op.f("ix_imaging_orders_modality_code"), table_name="imaging_orders")
    op.drop_index(op.f("ix_imaging_orders_has_critical_finding"), table_name="imaging_orders")
    op.drop_index(op.f("ix_imaging_orders_department_id"), table_name="imaging_orders")
    op.drop_index(op.f("ix_imaging_orders_created_by_id"), table_name="imaging_orders")
    op.drop_index(op.f("ix_imaging_orders_completed_at"), table_name="imaging_orders")
    op.drop_index(op.f("ix_imaging_orders_checked_in_at"), table_name="imaging_orders")
    op.drop_index(op.f("ix_imaging_orders_body_part"), table_name="imaging_orders")
    op.drop_index(op.f("ix_imaging_orders_assigned_radiologist_id"), table_name="imaging_orders")
    op.drop_table("imaging_orders")

    op.drop_index("ix_imaging_modality_catalog_active_code", table_name="imaging_modality_catalog")
    op.drop_index(op.f("ix_imaging_modality_catalog_updated_by_id"), table_name="imaging_modality_catalog")
    op.drop_index(op.f("ix_imaging_modality_catalog_name"), table_name="imaging_modality_catalog")
    op.drop_index(op.f("ix_imaging_modality_catalog_is_active"), table_name="imaging_modality_catalog")
    op.drop_index(op.f("ix_imaging_modality_catalog_created_by_id"), table_name="imaging_modality_catalog")
    op.drop_index(op.f("ix_imaging_modality_catalog_code"), table_name="imaging_modality_catalog")
    op.drop_table("imaging_modality_catalog")
