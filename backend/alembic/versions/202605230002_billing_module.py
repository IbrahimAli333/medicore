"""billing module

Revision ID: 202605230002
Revises: 202605230001
Create Date: 2026-05-23 00:00:00.000000
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "202605230002"
down_revision: Union[str, None] = "202605230001"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "billing_invoices",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("invoice_number", sa.String(length=64), nullable=False),
        sa.Column("patient_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("visit_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("appointment_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("insurance_claim_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("status", sa.String(length=50), server_default="draft", nullable=False),
        sa.Column("issue_date", sa.Date(), nullable=False),
        sa.Column("due_date", sa.Date(), nullable=True),
        sa.Column("subtotal_amount", sa.Numeric(12, 2), server_default="0.00", nullable=False),
        sa.Column("insurance_responsibility_amount", sa.Numeric(12, 2), server_default="0.00", nullable=False),
        sa.Column("patient_responsibility_amount", sa.Numeric(12, 2), server_default="0.00", nullable=False),
        sa.Column("paid_amount", sa.Numeric(12, 2), server_default="0.00", nullable=False),
        sa.Column("refunded_amount", sa.Numeric(12, 2), server_default="0.00", nullable=False),
        sa.Column("balance_amount", sa.Numeric(12, 2), server_default="0.00", nullable=False),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("created_by_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("updated_by_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["appointment_id"], ["appointments.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["created_by_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["insurance_claim_id"], ["insurance_claims.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["patient_id"], ["patients.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["updated_by_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["visit_id"], ["visits.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_billing_invoices_appointment_id"), "billing_invoices", ["appointment_id"], unique=False)
    op.create_index(op.f("ix_billing_invoices_balance_amount"), "billing_invoices", ["balance_amount"], unique=False)
    op.create_index("ix_billing_invoices_claim_status", "billing_invoices", ["insurance_claim_id", "status"], unique=False)
    op.create_index(op.f("ix_billing_invoices_created_by_id"), "billing_invoices", ["created_by_id"], unique=False)
    op.create_index("ix_billing_invoices_due_status", "billing_invoices", ["due_date", "status"], unique=False)
    op.create_index(op.f("ix_billing_invoices_due_date"), "billing_invoices", ["due_date"], unique=False)
    op.create_index(op.f("ix_billing_invoices_insurance_claim_id"), "billing_invoices", ["insurance_claim_id"], unique=False)
    op.create_index(op.f("ix_billing_invoices_invoice_number"), "billing_invoices", ["invoice_number"], unique=True)
    op.create_index(op.f("ix_billing_invoices_issue_date"), "billing_invoices", ["issue_date"], unique=False)
    op.create_index(op.f("ix_billing_invoices_patient_id"), "billing_invoices", ["patient_id"], unique=False)
    op.create_index("ix_billing_invoices_patient_status", "billing_invoices", ["patient_id", "status"], unique=False)
    op.create_index(op.f("ix_billing_invoices_status"), "billing_invoices", ["status"], unique=False)
    op.create_index(op.f("ix_billing_invoices_updated_by_id"), "billing_invoices", ["updated_by_id"], unique=False)
    op.create_index(op.f("ix_billing_invoices_visit_id"), "billing_invoices", ["visit_id"], unique=False)
    op.create_index("ix_billing_invoices_visit_status", "billing_invoices", ["visit_id", "status"], unique=False)

    op.create_table(
        "billing_line_items",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("invoice_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("visit_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("service_date", sa.Date(), nullable=False),
        sa.Column("service_code", sa.String(length=50), nullable=False),
        sa.Column("cpt_code", sa.String(length=50), nullable=True),
        sa.Column("description", sa.String(length=255), nullable=False),
        sa.Column("revenue_category", sa.String(length=100), nullable=True),
        sa.Column("quantity", sa.Numeric(10, 2), server_default="1.00", nullable=False),
        sa.Column("unit_price", sa.Numeric(12, 2), server_default="0.00", nullable=False),
        sa.Column("total_amount", sa.Numeric(12, 2), server_default="0.00", nullable=False),
        sa.Column("insurance_responsibility_amount", sa.Numeric(12, 2), server_default="0.00", nullable=False),
        sa.Column("patient_responsibility_amount", sa.Numeric(12, 2), server_default="0.00", nullable=False),
        sa.Column("status", sa.String(length=50), server_default="active", nullable=False),
        sa.Column("is_void", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column("created_by_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("updated_by_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["created_by_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["invoice_id"], ["billing_invoices.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["updated_by_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["visit_id"], ["visits.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_billing_line_items_created_by_id"), "billing_line_items", ["created_by_id"], unique=False)
    op.create_index(op.f("ix_billing_line_items_cpt_code"), "billing_line_items", ["cpt_code"], unique=False)
    op.create_index(op.f("ix_billing_line_items_invoice_id"), "billing_line_items", ["invoice_id"], unique=False)
    op.create_index("ix_billing_line_items_invoice_status", "billing_line_items", ["invoice_id", "status"], unique=False)
    op.create_index(op.f("ix_billing_line_items_is_void"), "billing_line_items", ["is_void"], unique=False)
    op.create_index(op.f("ix_billing_line_items_revenue_category"), "billing_line_items", ["revenue_category"], unique=False)
    op.create_index(op.f("ix_billing_line_items_service_code"), "billing_line_items", ["service_code"], unique=False)
    op.create_index(op.f("ix_billing_line_items_service_date"), "billing_line_items", ["service_date"], unique=False)
    op.create_index(op.f("ix_billing_line_items_status"), "billing_line_items", ["status"], unique=False)
    op.create_index(op.f("ix_billing_line_items_updated_by_id"), "billing_line_items", ["updated_by_id"], unique=False)
    op.create_index(op.f("ix_billing_line_items_visit_id"), "billing_line_items", ["visit_id"], unique=False)
    op.create_index("ix_billing_line_items_visit_service", "billing_line_items", ["visit_id", "service_code"], unique=False)

    op.create_table(
        "billing_payments",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("invoice_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("patient_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("amount", sa.Numeric(12, 2), nullable=False),
        sa.Column("refunded_amount", sa.Numeric(12, 2), server_default="0.00", nullable=False),
        sa.Column("payment_method", sa.String(length=50), nullable=False),
        sa.Column("payment_reference", sa.String(length=100), nullable=True),
        sa.Column("status", sa.String(length=50), server_default="posted", nullable=False),
        sa.Column("paid_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("voided_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("voided_by_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("created_by_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("updated_by_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["created_by_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["invoice_id"], ["billing_invoices.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["patient_id"], ["patients.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["updated_by_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["voided_by_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_billing_payments_created_by_id"), "billing_payments", ["created_by_id"], unique=False)
    op.create_index(op.f("ix_billing_payments_invoice_id"), "billing_payments", ["invoice_id"], unique=False)
    op.create_index("ix_billing_payments_invoice_status", "billing_payments", ["invoice_id", "status"], unique=False)
    op.create_index(op.f("ix_billing_payments_paid_at"), "billing_payments", ["paid_at"], unique=False)
    op.create_index(op.f("ix_billing_payments_patient_id"), "billing_payments", ["patient_id"], unique=False)
    op.create_index("ix_billing_payments_patient_paid", "billing_payments", ["patient_id", "paid_at"], unique=False)
    op.create_index(op.f("ix_billing_payments_payment_method"), "billing_payments", ["payment_method"], unique=False)
    op.create_index(op.f("ix_billing_payments_payment_reference"), "billing_payments", ["payment_reference"], unique=False)
    op.create_index(op.f("ix_billing_payments_status"), "billing_payments", ["status"], unique=False)
    op.create_index(op.f("ix_billing_payments_updated_by_id"), "billing_payments", ["updated_by_id"], unique=False)
    op.create_index(op.f("ix_billing_payments_voided_by_id"), "billing_payments", ["voided_by_id"], unique=False)

    op.create_table(
        "billing_audit_events",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("actor_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("entity_type", sa.String(length=100), nullable=False),
        sa.Column("entity_id", sa.String(length=64), nullable=True),
        sa.Column("action", sa.String(length=100), nullable=False),
        sa.Column("patient_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("invoice_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("payment_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("details", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["actor_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["invoice_id"], ["billing_invoices.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["patient_id"], ["patients.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["payment_id"], ["billing_payments.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_billing_audit_events_action"), "billing_audit_events", ["action"], unique=False)
    op.create_index(op.f("ix_billing_audit_events_actor_id"), "billing_audit_events", ["actor_id"], unique=False)
    op.create_index("ix_billing_audit_events_entity", "billing_audit_events", ["entity_type", "entity_id"], unique=False)
    op.create_index(op.f("ix_billing_audit_events_entity_id"), "billing_audit_events", ["entity_id"], unique=False)
    op.create_index(op.f("ix_billing_audit_events_entity_type"), "billing_audit_events", ["entity_type"], unique=False)
    op.create_index(op.f("ix_billing_audit_events_invoice_id"), "billing_audit_events", ["invoice_id"], unique=False)
    op.create_index("ix_billing_audit_events_invoice_created", "billing_audit_events", ["invoice_id", "created_at"], unique=False)
    op.create_index(op.f("ix_billing_audit_events_patient_id"), "billing_audit_events", ["patient_id"], unique=False)
    op.create_index("ix_billing_audit_events_patient_created", "billing_audit_events", ["patient_id", "created_at"], unique=False)
    op.create_index(op.f("ix_billing_audit_events_payment_id"), "billing_audit_events", ["payment_id"], unique=False)


def downgrade() -> None:
    op.drop_index(op.f("ix_billing_audit_events_payment_id"), table_name="billing_audit_events")
    op.drop_index("ix_billing_audit_events_patient_created", table_name="billing_audit_events")
    op.drop_index(op.f("ix_billing_audit_events_patient_id"), table_name="billing_audit_events")
    op.drop_index("ix_billing_audit_events_invoice_created", table_name="billing_audit_events")
    op.drop_index(op.f("ix_billing_audit_events_invoice_id"), table_name="billing_audit_events")
    op.drop_index(op.f("ix_billing_audit_events_entity_type"), table_name="billing_audit_events")
    op.drop_index(op.f("ix_billing_audit_events_entity_id"), table_name="billing_audit_events")
    op.drop_index("ix_billing_audit_events_entity", table_name="billing_audit_events")
    op.drop_index(op.f("ix_billing_audit_events_actor_id"), table_name="billing_audit_events")
    op.drop_index(op.f("ix_billing_audit_events_action"), table_name="billing_audit_events")
    op.drop_table("billing_audit_events")

    op.drop_index(op.f("ix_billing_payments_voided_by_id"), table_name="billing_payments")
    op.drop_index(op.f("ix_billing_payments_updated_by_id"), table_name="billing_payments")
    op.drop_index(op.f("ix_billing_payments_status"), table_name="billing_payments")
    op.drop_index(op.f("ix_billing_payments_payment_reference"), table_name="billing_payments")
    op.drop_index(op.f("ix_billing_payments_payment_method"), table_name="billing_payments")
    op.drop_index("ix_billing_payments_patient_paid", table_name="billing_payments")
    op.drop_index(op.f("ix_billing_payments_patient_id"), table_name="billing_payments")
    op.drop_index(op.f("ix_billing_payments_paid_at"), table_name="billing_payments")
    op.drop_index("ix_billing_payments_invoice_status", table_name="billing_payments")
    op.drop_index(op.f("ix_billing_payments_invoice_id"), table_name="billing_payments")
    op.drop_index(op.f("ix_billing_payments_created_by_id"), table_name="billing_payments")
    op.drop_table("billing_payments")

    op.drop_index("ix_billing_line_items_visit_service", table_name="billing_line_items")
    op.drop_index(op.f("ix_billing_line_items_visit_id"), table_name="billing_line_items")
    op.drop_index(op.f("ix_billing_line_items_updated_by_id"), table_name="billing_line_items")
    op.drop_index(op.f("ix_billing_line_items_status"), table_name="billing_line_items")
    op.drop_index(op.f("ix_billing_line_items_service_date"), table_name="billing_line_items")
    op.drop_index(op.f("ix_billing_line_items_service_code"), table_name="billing_line_items")
    op.drop_index(op.f("ix_billing_line_items_revenue_category"), table_name="billing_line_items")
    op.drop_index(op.f("ix_billing_line_items_is_void"), table_name="billing_line_items")
    op.drop_index("ix_billing_line_items_invoice_status", table_name="billing_line_items")
    op.drop_index(op.f("ix_billing_line_items_invoice_id"), table_name="billing_line_items")
    op.drop_index(op.f("ix_billing_line_items_cpt_code"), table_name="billing_line_items")
    op.drop_index(op.f("ix_billing_line_items_created_by_id"), table_name="billing_line_items")
    op.drop_table("billing_line_items")

    op.drop_index("ix_billing_invoices_visit_status", table_name="billing_invoices")
    op.drop_index(op.f("ix_billing_invoices_visit_id"), table_name="billing_invoices")
    op.drop_index(op.f("ix_billing_invoices_updated_by_id"), table_name="billing_invoices")
    op.drop_index(op.f("ix_billing_invoices_status"), table_name="billing_invoices")
    op.drop_index("ix_billing_invoices_patient_status", table_name="billing_invoices")
    op.drop_index(op.f("ix_billing_invoices_patient_id"), table_name="billing_invoices")
    op.drop_index(op.f("ix_billing_invoices_issue_date"), table_name="billing_invoices")
    op.drop_index(op.f("ix_billing_invoices_invoice_number"), table_name="billing_invoices")
    op.drop_index(op.f("ix_billing_invoices_insurance_claim_id"), table_name="billing_invoices")
    op.drop_index(op.f("ix_billing_invoices_due_date"), table_name="billing_invoices")
    op.drop_index("ix_billing_invoices_due_status", table_name="billing_invoices")
    op.drop_index(op.f("ix_billing_invoices_created_by_id"), table_name="billing_invoices")
    op.drop_index("ix_billing_invoices_claim_status", table_name="billing_invoices")
    op.drop_index(op.f("ix_billing_invoices_balance_amount"), table_name="billing_invoices")
    op.drop_index(op.f("ix_billing_invoices_appointment_id"), table_name="billing_invoices")
    op.drop_table("billing_invoices")
