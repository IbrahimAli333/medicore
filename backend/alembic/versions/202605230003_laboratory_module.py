"""laboratory module

Revision ID: 202605230003
Revises: 202605230002
Create Date: 2026-05-23 00:00:00.000000
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "202605230003"
down_revision: Union[str, None] = "202605230002"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "lab_test_catalog",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("code", sa.String(length=50), nullable=False),
        sa.Column("name", sa.String(length=255), nullable=False),
        sa.Column("loinc", sa.String(length=50), nullable=True),
        sa.Column("panel_code", sa.String(length=50), nullable=False),
        sa.Column("panel_name", sa.String(length=255), nullable=False),
        sa.Column("specimen_type", sa.String(length=50), nullable=False),
        sa.Column("default_container", sa.String(length=100), nullable=True),
        sa.Column("unit", sa.String(length=50), nullable=True),
        sa.Column("reference_low", sa.Numeric(12, 4), nullable=True),
        sa.Column("reference_high", sa.Numeric(12, 4), nullable=True),
        sa.Column("critical_low", sa.Numeric(12, 4), nullable=True),
        sa.Column("critical_high", sa.Numeric(12, 4), nullable=True),
        sa.Column("reference_text", sa.String(length=255), nullable=True),
        sa.Column("turnaround_minutes", sa.Integer(), server_default="60", nullable=False),
        sa.Column("is_active", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        sa.Column("created_by_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("updated_by_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["created_by_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["updated_by_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_lab_test_catalog_code"), "lab_test_catalog", ["code"], unique=True)
    op.create_index(op.f("ix_lab_test_catalog_created_by_id"), "lab_test_catalog", ["created_by_id"], unique=False)
    op.create_index(op.f("ix_lab_test_catalog_is_active"), "lab_test_catalog", ["is_active"], unique=False)
    op.create_index(op.f("ix_lab_test_catalog_loinc"), "lab_test_catalog", ["loinc"], unique=False)
    op.create_index(op.f("ix_lab_test_catalog_name"), "lab_test_catalog", ["name"], unique=False)
    op.create_index(op.f("ix_lab_test_catalog_panel_code"), "lab_test_catalog", ["panel_code"], unique=False)
    op.create_index("ix_lab_test_catalog_panel_active", "lab_test_catalog", ["panel_code", "is_active"], unique=False)
    op.create_index(op.f("ix_lab_test_catalog_specimen_type"), "lab_test_catalog", ["specimen_type"], unique=False)
    op.create_index("ix_lab_test_catalog_specimen_active", "lab_test_catalog", ["specimen_type", "is_active"], unique=False)
    op.create_index(op.f("ix_lab_test_catalog_updated_by_id"), "lab_test_catalog", ["updated_by_id"], unique=False)

    op.create_table(
        "lab_orders",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("order_number", sa.String(length=64), nullable=False),
        sa.Column("patient_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("visit_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("ordering_provider_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("department_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("status", sa.String(length=50), server_default="requested", nullable=False),
        sa.Column("priority", sa.String(length=50), server_default="routine", nullable=False),
        sa.Column("panel_code", sa.String(length=50), nullable=False),
        sa.Column("panel_name", sa.String(length=255), nullable=False),
        sa.Column("clinical_note", sa.Text(), nullable=True),
        sa.Column("has_critical_result", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column("requested_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("collected_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("reported_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("cancelled_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("cancel_reason", sa.Text(), nullable=True),
        sa.Column("created_by_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("updated_by_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["created_by_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["department_id"], ["departments.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["ordering_provider_id"], ["users.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["patient_id"], ["patients.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["updated_by_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["visit_id"], ["visits.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_lab_orders_collected_at"), "lab_orders", ["collected_at"], unique=False)
    op.create_index(op.f("ix_lab_orders_created_by_id"), "lab_orders", ["created_by_id"], unique=False)
    op.create_index(op.f("ix_lab_orders_department_id"), "lab_orders", ["department_id"], unique=False)
    op.create_index("ix_lab_orders_department_status", "lab_orders", ["department_id", "status"], unique=False)
    op.create_index(op.f("ix_lab_orders_has_critical_result"), "lab_orders", ["has_critical_result"], unique=False)
    op.create_index(op.f("ix_lab_orders_order_number"), "lab_orders", ["order_number"], unique=True)
    op.create_index(op.f("ix_lab_orders_ordering_provider_id"), "lab_orders", ["ordering_provider_id"], unique=False)
    op.create_index("ix_lab_orders_provider_status", "lab_orders", ["ordering_provider_id", "status"], unique=False)
    op.create_index(op.f("ix_lab_orders_panel_code"), "lab_orders", ["panel_code"], unique=False)
    op.create_index(op.f("ix_lab_orders_patient_id"), "lab_orders", ["patient_id"], unique=False)
    op.create_index("ix_lab_orders_patient_status", "lab_orders", ["patient_id", "status"], unique=False)
    op.create_index(op.f("ix_lab_orders_priority"), "lab_orders", ["priority"], unique=False)
    op.create_index("ix_lab_orders_priority_requested", "lab_orders", ["priority", "requested_at"], unique=False)
    op.create_index(op.f("ix_lab_orders_reported_at"), "lab_orders", ["reported_at"], unique=False)
    op.create_index(op.f("ix_lab_orders_requested_at"), "lab_orders", ["requested_at"], unique=False)
    op.create_index(op.f("ix_lab_orders_status"), "lab_orders", ["status"], unique=False)
    op.create_index(op.f("ix_lab_orders_updated_by_id"), "lab_orders", ["updated_by_id"], unique=False)
    op.create_index(op.f("ix_lab_orders_visit_id"), "lab_orders", ["visit_id"], unique=False)
    op.create_index("ix_lab_orders_visit_status", "lab_orders", ["visit_id", "status"], unique=False)

    op.create_table(
        "lab_order_tests",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("order_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("catalog_test_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("test_code", sa.String(length=50), nullable=False),
        sa.Column("test_name", sa.String(length=255), nullable=False),
        sa.Column("loinc", sa.String(length=50), nullable=True),
        sa.Column("unit", sa.String(length=50), nullable=True),
        sa.Column("reference_low", sa.Numeric(12, 4), nullable=True),
        sa.Column("reference_high", sa.Numeric(12, 4), nullable=True),
        sa.Column("critical_low", sa.Numeric(12, 4), nullable=True),
        sa.Column("critical_high", sa.Numeric(12, 4), nullable=True),
        sa.Column("reference_text", sa.String(length=255), nullable=True),
        sa.Column("sort_order", sa.Integer(), server_default="0", nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["catalog_test_id"], ["lab_test_catalog.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["order_id"], ["lab_orders.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("order_id", "test_code", name="uq_lab_order_tests_order_code"),
    )
    op.create_index(op.f("ix_lab_order_tests_catalog_test_id"), "lab_order_tests", ["catalog_test_id"], unique=False)
    op.create_index(op.f("ix_lab_order_tests_order_id"), "lab_order_tests", ["order_id"], unique=False)
    op.create_index("ix_lab_order_tests_order_sort", "lab_order_tests", ["order_id", "sort_order"], unique=False)
    op.create_index(op.f("ix_lab_order_tests_test_code"), "lab_order_tests", ["test_code"], unique=False)

    op.create_table(
        "lab_specimens",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("order_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("accession_number", sa.String(length=64), nullable=False),
        sa.Column("specimen_type", sa.String(length=50), nullable=False),
        sa.Column("container", sa.String(length=100), nullable=True),
        sa.Column("source", sa.String(length=255), nullable=True),
        sa.Column("collected_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("collected_by_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("received_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("received_by_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("status", sa.String(length=50), server_default="ordered", nullable=False),
        sa.Column("conditions", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["collected_by_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["order_id"], ["lab_orders.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["received_by_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_lab_specimens_accession_number"), "lab_specimens", ["accession_number"], unique=True)
    op.create_index("ix_lab_specimens_accession_status", "lab_specimens", ["accession_number", "status"], unique=False)
    op.create_index(op.f("ix_lab_specimens_collected_at"), "lab_specimens", ["collected_at"], unique=False)
    op.create_index(op.f("ix_lab_specimens_collected_by_id"), "lab_specimens", ["collected_by_id"], unique=False)
    op.create_index(op.f("ix_lab_specimens_order_id"), "lab_specimens", ["order_id"], unique=False)
    op.create_index("ix_lab_specimens_order_status", "lab_specimens", ["order_id", "status"], unique=False)
    op.create_index(op.f("ix_lab_specimens_received_at"), "lab_specimens", ["received_at"], unique=False)
    op.create_index(op.f("ix_lab_specimens_received_by_id"), "lab_specimens", ["received_by_id"], unique=False)
    op.create_index(op.f("ix_lab_specimens_specimen_type"), "lab_specimens", ["specimen_type"], unique=False)
    op.create_index(op.f("ix_lab_specimens_status"), "lab_specimens", ["status"], unique=False)

    op.create_table(
        "lab_results",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("order_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("order_test_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("value", sa.String(length=255), nullable=False),
        sa.Column("flag", sa.String(length=50), server_default="pending", nullable=False),
        sa.Column("methodology", sa.String(length=255), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("entered_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("entered_by_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("verified_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("verified_by_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["entered_by_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["order_id"], ["lab_orders.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["order_test_id"], ["lab_order_tests.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["verified_by_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("order_test_id", name="uq_lab_results_order_test"),
    )
    op.create_index(op.f("ix_lab_results_entered_at"), "lab_results", ["entered_at"], unique=False)
    op.create_index(op.f("ix_lab_results_entered_by_id"), "lab_results", ["entered_by_id"], unique=False)
    op.create_index(op.f("ix_lab_results_flag"), "lab_results", ["flag"], unique=False)
    op.create_index(op.f("ix_lab_results_order_id"), "lab_results", ["order_id"], unique=False)
    op.create_index("ix_lab_results_order_flag", "lab_results", ["order_id", "flag"], unique=False)
    op.create_index(op.f("ix_lab_results_order_test_id"), "lab_results", ["order_test_id"], unique=False)
    op.create_index("ix_lab_results_verified", "lab_results", ["verified_at"], unique=False)
    op.create_index(op.f("ix_lab_results_verified_at"), "lab_results", ["verified_at"], unique=False)
    op.create_index(op.f("ix_lab_results_verified_by_id"), "lab_results", ["verified_by_id"], unique=False)

    op.create_table(
        "lab_critical_acknowledgements",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("result_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("acknowledged_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("acknowledged_by_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("notified_to", sa.String(length=255), nullable=False),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.ForeignKeyConstraint(["acknowledged_by_id"], ["users.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["result_id"], ["lab_results.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_lab_critical_acknowledgements_acknowledged_by_id"), "lab_critical_acknowledgements", ["acknowledged_by_id"], unique=False)
    op.create_index(op.f("ix_lab_critical_acknowledgements_result_id"), "lab_critical_acknowledgements", ["result_id"], unique=True)

    op.create_table(
        "lab_audit_events",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("actor_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("entity_type", sa.String(length=100), nullable=False),
        sa.Column("entity_id", sa.String(length=64), nullable=True),
        sa.Column("action", sa.String(length=100), nullable=False),
        sa.Column("patient_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("order_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("specimen_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("result_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("details", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["actor_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["order_id"], ["lab_orders.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["patient_id"], ["patients.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["result_id"], ["lab_results.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["specimen_id"], ["lab_specimens.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_lab_audit_events_action"), "lab_audit_events", ["action"], unique=False)
    op.create_index(op.f("ix_lab_audit_events_actor_id"), "lab_audit_events", ["actor_id"], unique=False)
    op.create_index("ix_lab_audit_events_entity", "lab_audit_events", ["entity_type", "entity_id"], unique=False)
    op.create_index(op.f("ix_lab_audit_events_entity_id"), "lab_audit_events", ["entity_id"], unique=False)
    op.create_index(op.f("ix_lab_audit_events_entity_type"), "lab_audit_events", ["entity_type"], unique=False)
    op.create_index(op.f("ix_lab_audit_events_order_id"), "lab_audit_events", ["order_id"], unique=False)
    op.create_index("ix_lab_audit_events_order_created", "lab_audit_events", ["order_id", "created_at"], unique=False)
    op.create_index(op.f("ix_lab_audit_events_patient_id"), "lab_audit_events", ["patient_id"], unique=False)
    op.create_index("ix_lab_audit_events_patient_created", "lab_audit_events", ["patient_id", "created_at"], unique=False)
    op.create_index(op.f("ix_lab_audit_events_result_id"), "lab_audit_events", ["result_id"], unique=False)
    op.create_index(op.f("ix_lab_audit_events_specimen_id"), "lab_audit_events", ["specimen_id"], unique=False)


def downgrade() -> None:
    op.drop_index(op.f("ix_lab_audit_events_specimen_id"), table_name="lab_audit_events")
    op.drop_index(op.f("ix_lab_audit_events_result_id"), table_name="lab_audit_events")
    op.drop_index("ix_lab_audit_events_patient_created", table_name="lab_audit_events")
    op.drop_index(op.f("ix_lab_audit_events_patient_id"), table_name="lab_audit_events")
    op.drop_index("ix_lab_audit_events_order_created", table_name="lab_audit_events")
    op.drop_index(op.f("ix_lab_audit_events_order_id"), table_name="lab_audit_events")
    op.drop_index(op.f("ix_lab_audit_events_entity_type"), table_name="lab_audit_events")
    op.drop_index(op.f("ix_lab_audit_events_entity_id"), table_name="lab_audit_events")
    op.drop_index("ix_lab_audit_events_entity", table_name="lab_audit_events")
    op.drop_index(op.f("ix_lab_audit_events_actor_id"), table_name="lab_audit_events")
    op.drop_index(op.f("ix_lab_audit_events_action"), table_name="lab_audit_events")
    op.drop_table("lab_audit_events")

    op.drop_index(op.f("ix_lab_critical_acknowledgements_result_id"), table_name="lab_critical_acknowledgements")
    op.drop_index(op.f("ix_lab_critical_acknowledgements_acknowledged_by_id"), table_name="lab_critical_acknowledgements")
    op.drop_table("lab_critical_acknowledgements")

    op.drop_index(op.f("ix_lab_results_verified_by_id"), table_name="lab_results")
    op.drop_index(op.f("ix_lab_results_verified_at"), table_name="lab_results")
    op.drop_index("ix_lab_results_verified", table_name="lab_results")
    op.drop_index(op.f("ix_lab_results_order_test_id"), table_name="lab_results")
    op.drop_index("ix_lab_results_order_flag", table_name="lab_results")
    op.drop_index(op.f("ix_lab_results_order_id"), table_name="lab_results")
    op.drop_index(op.f("ix_lab_results_flag"), table_name="lab_results")
    op.drop_index(op.f("ix_lab_results_entered_by_id"), table_name="lab_results")
    op.drop_index(op.f("ix_lab_results_entered_at"), table_name="lab_results")
    op.drop_table("lab_results")

    op.drop_index(op.f("ix_lab_specimens_status"), table_name="lab_specimens")
    op.drop_index(op.f("ix_lab_specimens_specimen_type"), table_name="lab_specimens")
    op.drop_index(op.f("ix_lab_specimens_received_by_id"), table_name="lab_specimens")
    op.drop_index(op.f("ix_lab_specimens_received_at"), table_name="lab_specimens")
    op.drop_index("ix_lab_specimens_order_status", table_name="lab_specimens")
    op.drop_index(op.f("ix_lab_specimens_order_id"), table_name="lab_specimens")
    op.drop_index(op.f("ix_lab_specimens_collected_by_id"), table_name="lab_specimens")
    op.drop_index(op.f("ix_lab_specimens_collected_at"), table_name="lab_specimens")
    op.drop_index("ix_lab_specimens_accession_status", table_name="lab_specimens")
    op.drop_index(op.f("ix_lab_specimens_accession_number"), table_name="lab_specimens")
    op.drop_table("lab_specimens")

    op.drop_index(op.f("ix_lab_order_tests_test_code"), table_name="lab_order_tests")
    op.drop_index("ix_lab_order_tests_order_sort", table_name="lab_order_tests")
    op.drop_index(op.f("ix_lab_order_tests_order_id"), table_name="lab_order_tests")
    op.drop_index(op.f("ix_lab_order_tests_catalog_test_id"), table_name="lab_order_tests")
    op.drop_table("lab_order_tests")

    op.drop_index("ix_lab_orders_visit_status", table_name="lab_orders")
    op.drop_index(op.f("ix_lab_orders_visit_id"), table_name="lab_orders")
    op.drop_index(op.f("ix_lab_orders_updated_by_id"), table_name="lab_orders")
    op.drop_index(op.f("ix_lab_orders_status"), table_name="lab_orders")
    op.drop_index(op.f("ix_lab_orders_requested_at"), table_name="lab_orders")
    op.drop_index(op.f("ix_lab_orders_reported_at"), table_name="lab_orders")
    op.drop_index("ix_lab_orders_priority_requested", table_name="lab_orders")
    op.drop_index(op.f("ix_lab_orders_priority"), table_name="lab_orders")
    op.drop_index("ix_lab_orders_patient_status", table_name="lab_orders")
    op.drop_index(op.f("ix_lab_orders_patient_id"), table_name="lab_orders")
    op.drop_index(op.f("ix_lab_orders_panel_code"), table_name="lab_orders")
    op.drop_index("ix_lab_orders_provider_status", table_name="lab_orders")
    op.drop_index(op.f("ix_lab_orders_ordering_provider_id"), table_name="lab_orders")
    op.drop_index(op.f("ix_lab_orders_order_number"), table_name="lab_orders")
    op.drop_index(op.f("ix_lab_orders_has_critical_result"), table_name="lab_orders")
    op.drop_index("ix_lab_orders_department_status", table_name="lab_orders")
    op.drop_index(op.f("ix_lab_orders_department_id"), table_name="lab_orders")
    op.drop_index(op.f("ix_lab_orders_created_by_id"), table_name="lab_orders")
    op.drop_index(op.f("ix_lab_orders_collected_at"), table_name="lab_orders")
    op.drop_table("lab_orders")

    op.drop_index(op.f("ix_lab_test_catalog_updated_by_id"), table_name="lab_test_catalog")
    op.drop_index("ix_lab_test_catalog_specimen_active", table_name="lab_test_catalog")
    op.drop_index(op.f("ix_lab_test_catalog_specimen_type"), table_name="lab_test_catalog")
    op.drop_index("ix_lab_test_catalog_panel_active", table_name="lab_test_catalog")
    op.drop_index(op.f("ix_lab_test_catalog_panel_code"), table_name="lab_test_catalog")
    op.drop_index(op.f("ix_lab_test_catalog_name"), table_name="lab_test_catalog")
    op.drop_index(op.f("ix_lab_test_catalog_loinc"), table_name="lab_test_catalog")
    op.drop_index(op.f("ix_lab_test_catalog_is_active"), table_name="lab_test_catalog")
    op.drop_index(op.f("ix_lab_test_catalog_created_by_id"), table_name="lab_test_catalog")
    op.drop_index(op.f("ix_lab_test_catalog_code"), table_name="lab_test_catalog")
    op.drop_table("lab_test_catalog")

