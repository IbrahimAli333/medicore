"""pharmacy module

Revision ID: 202605230005
Revises: 202605230004
Create Date: 2026-05-23 00:00:00.000000
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "202605230005"
down_revision: Union[str, None] = "202605230004"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "pharmacy_medication_catalog",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("code", sa.String(length=64), nullable=False),
        sa.Column("name", sa.String(length=255), nullable=False),
        sa.Column("generic_name", sa.String(length=255), nullable=True),
        sa.Column("brand_name", sa.String(length=255), nullable=True),
        sa.Column("rxnorm_code", sa.String(length=64), nullable=True),
        sa.Column("form", sa.String(length=80), nullable=False),
        sa.Column("strength", sa.String(length=80), nullable=False),
        sa.Column("route", sa.String(length=80), nullable=False),
        sa.Column("therapeutic_class", sa.String(length=120), nullable=True),
        sa.Column("interaction_group", sa.String(length=120), nullable=True),
        sa.Column("allergy_terms", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("controlled_substance", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column("controlled_schedule", sa.String(length=20), nullable=True),
        sa.Column("high_alert", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column("is_active", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        sa.Column("created_by_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("updated_by_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["created_by_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["updated_by_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_pharmacy_medication_catalog_brand_name"), "pharmacy_medication_catalog", ["brand_name"], unique=False)
    op.create_index(op.f("ix_pharmacy_medication_catalog_code"), "pharmacy_medication_catalog", ["code"], unique=True)
    op.create_index(op.f("ix_pharmacy_medication_catalog_controlled_schedule"), "pharmacy_medication_catalog", ["controlled_schedule"], unique=False)
    op.create_index(op.f("ix_pharmacy_medication_catalog_controlled_substance"), "pharmacy_medication_catalog", ["controlled_substance"], unique=False)
    op.create_index(op.f("ix_pharmacy_medication_catalog_created_by_id"), "pharmacy_medication_catalog", ["created_by_id"], unique=False)
    op.create_index(op.f("ix_pharmacy_medication_catalog_form"), "pharmacy_medication_catalog", ["form"], unique=False)
    op.create_index(op.f("ix_pharmacy_medication_catalog_generic_name"), "pharmacy_medication_catalog", ["generic_name"], unique=False)
    op.create_index(op.f("ix_pharmacy_medication_catalog_high_alert"), "pharmacy_medication_catalog", ["high_alert"], unique=False)
    op.create_index(op.f("ix_pharmacy_medication_catalog_interaction_group"), "pharmacy_medication_catalog", ["interaction_group"], unique=False)
    op.create_index(op.f("ix_pharmacy_medication_catalog_is_active"), "pharmacy_medication_catalog", ["is_active"], unique=False)
    op.create_index(op.f("ix_pharmacy_medication_catalog_name"), "pharmacy_medication_catalog", ["name"], unique=False)
    op.create_index(op.f("ix_pharmacy_medication_catalog_route"), "pharmacy_medication_catalog", ["route"], unique=False)
    op.create_index(op.f("ix_pharmacy_medication_catalog_rxnorm_code"), "pharmacy_medication_catalog", ["rxnorm_code"], unique=False)
    op.create_index(op.f("ix_pharmacy_medication_catalog_therapeutic_class"), "pharmacy_medication_catalog", ["therapeutic_class"], unique=False)
    op.create_index(op.f("ix_pharmacy_medication_catalog_updated_by_id"), "pharmacy_medication_catalog", ["updated_by_id"], unique=False)
    op.create_index("ix_pharmacy_medication_catalog_active_name", "pharmacy_medication_catalog", ["is_active", "name"], unique=False)
    op.create_index("ix_pharmacy_medication_catalog_class_active", "pharmacy_medication_catalog", ["therapeutic_class", "is_active"], unique=False)

    op.create_table(
        "pharmacy_medication_orders",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("order_number", sa.String(length=64), nullable=False),
        sa.Column("patient_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("visit_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("prescribing_provider_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("department_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("medication_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("medication_code", sa.String(length=64), nullable=False),
        sa.Column("medication_name", sa.String(length=255), nullable=False),
        sa.Column("generic_name", sa.String(length=255), nullable=True),
        sa.Column("status", sa.String(length=50), server_default="ordered", nullable=False),
        sa.Column("priority", sa.String(length=50), server_default="routine", nullable=False),
        sa.Column("dose", sa.String(length=80), nullable=False),
        sa.Column("dose_unit", sa.String(length=40), nullable=True),
        sa.Column("route", sa.String(length=80), nullable=False),
        sa.Column("frequency", sa.String(length=120), nullable=False),
        sa.Column("quantity", sa.String(length=80), nullable=True),
        sa.Column("days_supply", sa.Integer(), nullable=True),
        sa.Column("refills_allowed", sa.Integer(), server_default="0", nullable=False),
        sa.Column("refills_remaining", sa.Integer(), server_default="0", nullable=False),
        sa.Column("instructions", sa.Text(), nullable=True),
        sa.Column("diagnosis", sa.String(length=255), nullable=True),
        sa.Column("controlled_substance", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column("controlled_schedule", sa.String(length=20), nullable=True),
        sa.Column("high_alert", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column("has_warnings", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column("ordered_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("start_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("next_due_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("verified_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("verified_by_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("dispensing_started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("dispensing_started_by_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("dispensed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("dispensed_by_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("administered_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("administered_by_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("cancelled_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("cancel_reason", sa.Text(), nullable=True),
        sa.Column("created_by_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("updated_by_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["administered_by_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["created_by_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["department_id"], ["departments.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["dispensed_by_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["dispensing_started_by_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["medication_id"], ["pharmacy_medication_catalog.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["patient_id"], ["patients.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["prescribing_provider_id"], ["users.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["updated_by_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["verified_by_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["visit_id"], ["visits.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    order_indexes = [
        ("administered_at",),
        ("administered_by_id",),
        ("cancelled_at",),
        ("controlled_schedule",),
        ("controlled_substance",),
        ("created_by_id",),
        ("department_id",),
        ("dispensed_at",),
        ("dispensed_by_id",),
        ("dispensing_started_at",),
        ("dispensing_started_by_id",),
        ("expires_at",),
        ("has_warnings",),
        ("high_alert",),
        ("medication_code",),
        ("medication_id",),
        ("next_due_at",),
        ("order_number",),
        ("ordered_at",),
        ("patient_id",),
        ("prescribing_provider_id",),
        ("priority",),
        ("route",),
        ("start_at",),
        ("status",),
        ("updated_by_id",),
        ("verified_at",),
        ("verified_by_id",),
        ("visit_id",),
    ]
    for columns in order_indexes:
        op.create_index(op.f(f"ix_pharmacy_medication_orders_{columns[0]}"), "pharmacy_medication_orders", list(columns), unique=columns[0] == "order_number")
    op.create_index("ix_pharmacy_medication_orders_due_status", "pharmacy_medication_orders", ["next_due_at", "status"], unique=False)
    op.create_index("ix_pharmacy_medication_orders_medication_status", "pharmacy_medication_orders", ["medication_id", "status"], unique=False)
    op.create_index("ix_pharmacy_medication_orders_patient_status", "pharmacy_medication_orders", ["patient_id", "status"], unique=False)
    op.create_index("ix_pharmacy_medication_orders_provider_status", "pharmacy_medication_orders", ["prescribing_provider_id", "status"], unique=False)
    op.create_index("ix_pharmacy_medication_orders_visit_status", "pharmacy_medication_orders", ["visit_id", "status"], unique=False)

    op.create_table(
        "pharmacy_medication_warnings",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("order_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("patient_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("warning_type", sa.String(length=50), nullable=False),
        sa.Column("severity", sa.String(length=50), server_default="warning", nullable=False),
        sa.Column("message", sa.Text(), nullable=False),
        sa.Column("related_medication_order_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("acknowledged_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("acknowledged_by_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["acknowledged_by_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["order_id"], ["pharmacy_medication_orders.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["patient_id"], ["patients.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["related_medication_order_id"], ["pharmacy_medication_orders.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_pharmacy_medication_warnings_acknowledged_at"), "pharmacy_medication_warnings", ["acknowledged_at"], unique=False)
    op.create_index(op.f("ix_pharmacy_medication_warnings_acknowledged_by_id"), "pharmacy_medication_warnings", ["acknowledged_by_id"], unique=False)
    op.create_index(op.f("ix_pharmacy_medication_warnings_order_id"), "pharmacy_medication_warnings", ["order_id"], unique=False)
    op.create_index("ix_pharmacy_medication_warnings_order_ack", "pharmacy_medication_warnings", ["order_id", "acknowledged_at"], unique=False)
    op.create_index(op.f("ix_pharmacy_medication_warnings_patient_id"), "pharmacy_medication_warnings", ["patient_id"], unique=False)
    op.create_index("ix_pharmacy_medication_warnings_patient_type", "pharmacy_medication_warnings", ["patient_id", "warning_type"], unique=False)
    op.create_index(op.f("ix_pharmacy_medication_warnings_related_medication_order_id"), "pharmacy_medication_warnings", ["related_medication_order_id"], unique=False)
    op.create_index(op.f("ix_pharmacy_medication_warnings_severity"), "pharmacy_medication_warnings", ["severity"], unique=False)
    op.create_index(op.f("ix_pharmacy_medication_warnings_warning_type"), "pharmacy_medication_warnings", ["warning_type"], unique=False)

    op.create_table(
        "pharmacy_medication_dispenses",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("order_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("fill_number", sa.Integer(), server_default="0", nullable=False),
        sa.Column("status", sa.String(length=50), server_default="dispensed", nullable=False),
        sa.Column("quantity_dispensed", sa.String(length=80), nullable=False),
        sa.Column("days_supply", sa.Integer(), nullable=True),
        sa.Column("lot_number", sa.String(length=80), nullable=True),
        sa.Column("expiration_date", sa.DateTime(timezone=True), nullable=True),
        sa.Column("dispensed_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("dispensed_by_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["dispensed_by_id"], ["users.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["order_id"], ["pharmacy_medication_orders.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("order_id", "fill_number", name="uq_pharmacy_dispenses_order_fill"),
    )
    op.create_index(op.f("ix_pharmacy_medication_dispenses_dispensed_at"), "pharmacy_medication_dispenses", ["dispensed_at"], unique=False)
    op.create_index(op.f("ix_pharmacy_medication_dispenses_dispensed_by_id"), "pharmacy_medication_dispenses", ["dispensed_by_id"], unique=False)
    op.create_index(op.f("ix_pharmacy_medication_dispenses_fill_number"), "pharmacy_medication_dispenses", ["fill_number"], unique=False)
    op.create_index(op.f("ix_pharmacy_medication_dispenses_order_id"), "pharmacy_medication_dispenses", ["order_id"], unique=False)
    op.create_index("ix_pharmacy_medication_dispenses_order_status", "pharmacy_medication_dispenses", ["order_id", "status"], unique=False)
    op.create_index(op.f("ix_pharmacy_medication_dispenses_status"), "pharmacy_medication_dispenses", ["status"], unique=False)

    op.create_table(
        "pharmacy_medication_administrations",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("order_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("patient_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("status", sa.String(length=50), server_default="administered", nullable=False),
        sa.Column("scheduled_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("administered_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("administered_by_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("dose_given", sa.String(length=80), nullable=False),
        sa.Column("route", sa.String(length=80), nullable=False),
        sa.Column("site", sa.String(length=120), nullable=True),
        sa.Column("patient_response", sa.Text(), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["administered_by_id"], ["users.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["order_id"], ["pharmacy_medication_orders.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["patient_id"], ["patients.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_pharmacy_medication_administrations_administered_at"), "pharmacy_medication_administrations", ["administered_at"], unique=False)
    op.create_index(op.f("ix_pharmacy_medication_administrations_administered_by_id"), "pharmacy_medication_administrations", ["administered_by_id"], unique=False)
    op.create_index(op.f("ix_pharmacy_medication_administrations_order_id"), "pharmacy_medication_administrations", ["order_id"], unique=False)
    op.create_index("ix_pharmacy_medication_administrations_order_status", "pharmacy_medication_administrations", ["order_id", "status"], unique=False)
    op.create_index(op.f("ix_pharmacy_medication_administrations_patient_id"), "pharmacy_medication_administrations", ["patient_id"], unique=False)
    op.create_index("ix_pharmacy_medication_administrations_patient_time", "pharmacy_medication_administrations", ["patient_id", "administered_at"], unique=False)
    op.create_index(op.f("ix_pharmacy_medication_administrations_scheduled_at"), "pharmacy_medication_administrations", ["scheduled_at"], unique=False)
    op.create_index(op.f("ix_pharmacy_medication_administrations_status"), "pharmacy_medication_administrations", ["status"], unique=False)

    op.create_table(
        "pharmacy_audit_events",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("actor_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("entity_type", sa.String(length=100), nullable=False),
        sa.Column("entity_id", sa.String(length=64), nullable=True),
        sa.Column("action", sa.String(length=100), nullable=False),
        sa.Column("patient_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("order_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("medication_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("warning_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("dispense_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("administration_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("details", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["actor_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["administration_id"], ["pharmacy_medication_administrations.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["dispense_id"], ["pharmacy_medication_dispenses.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["medication_id"], ["pharmacy_medication_catalog.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["order_id"], ["pharmacy_medication_orders.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["patient_id"], ["patients.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["warning_id"], ["pharmacy_medication_warnings.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_pharmacy_audit_events_action"), "pharmacy_audit_events", ["action"], unique=False)
    op.create_index(op.f("ix_pharmacy_audit_events_actor_id"), "pharmacy_audit_events", ["actor_id"], unique=False)
    op.create_index(op.f("ix_pharmacy_audit_events_administration_id"), "pharmacy_audit_events", ["administration_id"], unique=False)
    op.create_index(op.f("ix_pharmacy_audit_events_dispense_id"), "pharmacy_audit_events", ["dispense_id"], unique=False)
    op.create_index("ix_pharmacy_audit_events_entity", "pharmacy_audit_events", ["entity_type", "entity_id"], unique=False)
    op.create_index(op.f("ix_pharmacy_audit_events_entity_id"), "pharmacy_audit_events", ["entity_id"], unique=False)
    op.create_index(op.f("ix_pharmacy_audit_events_entity_type"), "pharmacy_audit_events", ["entity_type"], unique=False)
    op.create_index(op.f("ix_pharmacy_audit_events_medication_id"), "pharmacy_audit_events", ["medication_id"], unique=False)
    op.create_index(op.f("ix_pharmacy_audit_events_order_id"), "pharmacy_audit_events", ["order_id"], unique=False)
    op.create_index("ix_pharmacy_audit_events_order_created", "pharmacy_audit_events", ["order_id", "created_at"], unique=False)
    op.create_index(op.f("ix_pharmacy_audit_events_patient_id"), "pharmacy_audit_events", ["patient_id"], unique=False)
    op.create_index("ix_pharmacy_audit_events_patient_created", "pharmacy_audit_events", ["patient_id", "created_at"], unique=False)
    op.create_index(op.f("ix_pharmacy_audit_events_warning_id"), "pharmacy_audit_events", ["warning_id"], unique=False)


def downgrade() -> None:
    op.drop_index(op.f("ix_pharmacy_audit_events_warning_id"), table_name="pharmacy_audit_events")
    op.drop_index("ix_pharmacy_audit_events_patient_created", table_name="pharmacy_audit_events")
    op.drop_index(op.f("ix_pharmacy_audit_events_patient_id"), table_name="pharmacy_audit_events")
    op.drop_index("ix_pharmacy_audit_events_order_created", table_name="pharmacy_audit_events")
    op.drop_index(op.f("ix_pharmacy_audit_events_order_id"), table_name="pharmacy_audit_events")
    op.drop_index(op.f("ix_pharmacy_audit_events_medication_id"), table_name="pharmacy_audit_events")
    op.drop_index(op.f("ix_pharmacy_audit_events_entity_type"), table_name="pharmacy_audit_events")
    op.drop_index(op.f("ix_pharmacy_audit_events_entity_id"), table_name="pharmacy_audit_events")
    op.drop_index("ix_pharmacy_audit_events_entity", table_name="pharmacy_audit_events")
    op.drop_index(op.f("ix_pharmacy_audit_events_dispense_id"), table_name="pharmacy_audit_events")
    op.drop_index(op.f("ix_pharmacy_audit_events_administration_id"), table_name="pharmacy_audit_events")
    op.drop_index(op.f("ix_pharmacy_audit_events_actor_id"), table_name="pharmacy_audit_events")
    op.drop_index(op.f("ix_pharmacy_audit_events_action"), table_name="pharmacy_audit_events")
    op.drop_table("pharmacy_audit_events")

    op.drop_index(op.f("ix_pharmacy_medication_administrations_status"), table_name="pharmacy_medication_administrations")
    op.drop_index(op.f("ix_pharmacy_medication_administrations_scheduled_at"), table_name="pharmacy_medication_administrations")
    op.drop_index("ix_pharmacy_medication_administrations_patient_time", table_name="pharmacy_medication_administrations")
    op.drop_index(op.f("ix_pharmacy_medication_administrations_patient_id"), table_name="pharmacy_medication_administrations")
    op.drop_index("ix_pharmacy_medication_administrations_order_status", table_name="pharmacy_medication_administrations")
    op.drop_index(op.f("ix_pharmacy_medication_administrations_order_id"), table_name="pharmacy_medication_administrations")
    op.drop_index(op.f("ix_pharmacy_medication_administrations_administered_by_id"), table_name="pharmacy_medication_administrations")
    op.drop_index(op.f("ix_pharmacy_medication_administrations_administered_at"), table_name="pharmacy_medication_administrations")
    op.drop_table("pharmacy_medication_administrations")

    op.drop_index(op.f("ix_pharmacy_medication_dispenses_status"), table_name="pharmacy_medication_dispenses")
    op.drop_index("ix_pharmacy_medication_dispenses_order_status", table_name="pharmacy_medication_dispenses")
    op.drop_index(op.f("ix_pharmacy_medication_dispenses_order_id"), table_name="pharmacy_medication_dispenses")
    op.drop_index(op.f("ix_pharmacy_medication_dispenses_fill_number"), table_name="pharmacy_medication_dispenses")
    op.drop_index(op.f("ix_pharmacy_medication_dispenses_dispensed_by_id"), table_name="pharmacy_medication_dispenses")
    op.drop_index(op.f("ix_pharmacy_medication_dispenses_dispensed_at"), table_name="pharmacy_medication_dispenses")
    op.drop_table("pharmacy_medication_dispenses")

    op.drop_index(op.f("ix_pharmacy_medication_warnings_warning_type"), table_name="pharmacy_medication_warnings")
    op.drop_index(op.f("ix_pharmacy_medication_warnings_severity"), table_name="pharmacy_medication_warnings")
    op.drop_index(op.f("ix_pharmacy_medication_warnings_related_medication_order_id"), table_name="pharmacy_medication_warnings")
    op.drop_index("ix_pharmacy_medication_warnings_patient_type", table_name="pharmacy_medication_warnings")
    op.drop_index(op.f("ix_pharmacy_medication_warnings_patient_id"), table_name="pharmacy_medication_warnings")
    op.drop_index("ix_pharmacy_medication_warnings_order_ack", table_name="pharmacy_medication_warnings")
    op.drop_index(op.f("ix_pharmacy_medication_warnings_order_id"), table_name="pharmacy_medication_warnings")
    op.drop_index(op.f("ix_pharmacy_medication_warnings_acknowledged_by_id"), table_name="pharmacy_medication_warnings")
    op.drop_index(op.f("ix_pharmacy_medication_warnings_acknowledged_at"), table_name="pharmacy_medication_warnings")
    op.drop_table("pharmacy_medication_warnings")

    for name in [
        "ix_pharmacy_medication_orders_visit_status",
        "ix_pharmacy_medication_orders_provider_status",
        "ix_pharmacy_medication_orders_patient_status",
        "ix_pharmacy_medication_orders_medication_status",
        "ix_pharmacy_medication_orders_due_status",
    ]:
        op.drop_index(name, table_name="pharmacy_medication_orders")
    for column in [
        "visit_id",
        "verified_by_id",
        "verified_at",
        "updated_by_id",
        "status",
        "start_at",
        "route",
        "priority",
        "prescribing_provider_id",
        "patient_id",
        "ordered_at",
        "order_number",
        "next_due_at",
        "medication_id",
        "medication_code",
        "high_alert",
        "has_warnings",
        "expires_at",
        "dispensing_started_by_id",
        "dispensing_started_at",
        "dispensed_by_id",
        "dispensed_at",
        "department_id",
        "created_by_id",
        "controlled_substance",
        "controlled_schedule",
        "cancelled_at",
        "administered_by_id",
        "administered_at",
    ]:
        op.drop_index(op.f(f"ix_pharmacy_medication_orders_{column}"), table_name="pharmacy_medication_orders")
    op.drop_table("pharmacy_medication_orders")

    op.drop_index("ix_pharmacy_medication_catalog_class_active", table_name="pharmacy_medication_catalog")
    op.drop_index("ix_pharmacy_medication_catalog_active_name", table_name="pharmacy_medication_catalog")
    op.drop_index(op.f("ix_pharmacy_medication_catalog_updated_by_id"), table_name="pharmacy_medication_catalog")
    op.drop_index(op.f("ix_pharmacy_medication_catalog_therapeutic_class"), table_name="pharmacy_medication_catalog")
    op.drop_index(op.f("ix_pharmacy_medication_catalog_rxnorm_code"), table_name="pharmacy_medication_catalog")
    op.drop_index(op.f("ix_pharmacy_medication_catalog_route"), table_name="pharmacy_medication_catalog")
    op.drop_index(op.f("ix_pharmacy_medication_catalog_name"), table_name="pharmacy_medication_catalog")
    op.drop_index(op.f("ix_pharmacy_medication_catalog_is_active"), table_name="pharmacy_medication_catalog")
    op.drop_index(op.f("ix_pharmacy_medication_catalog_interaction_group"), table_name="pharmacy_medication_catalog")
    op.drop_index(op.f("ix_pharmacy_medication_catalog_high_alert"), table_name="pharmacy_medication_catalog")
    op.drop_index(op.f("ix_pharmacy_medication_catalog_generic_name"), table_name="pharmacy_medication_catalog")
    op.drop_index(op.f("ix_pharmacy_medication_catalog_form"), table_name="pharmacy_medication_catalog")
    op.drop_index(op.f("ix_pharmacy_medication_catalog_created_by_id"), table_name="pharmacy_medication_catalog")
    op.drop_index(op.f("ix_pharmacy_medication_catalog_controlled_substance"), table_name="pharmacy_medication_catalog")
    op.drop_index(op.f("ix_pharmacy_medication_catalog_controlled_schedule"), table_name="pharmacy_medication_catalog")
    op.drop_index(op.f("ix_pharmacy_medication_catalog_code"), table_name="pharmacy_medication_catalog")
    op.drop_index(op.f("ix_pharmacy_medication_catalog_brand_name"), table_name="pharmacy_medication_catalog")
    op.drop_table("pharmacy_medication_catalog")
