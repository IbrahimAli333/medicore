"""inventory supply chain module

Revision ID: 202605240002
Revises: 202605240001
Create Date: 2026-05-24 00:00:00.000000
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "202605240002"
down_revision: Union[str, None] = "202605240001"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "inventory_categories",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("code", sa.String(length=64), nullable=False),
        sa.Column("name", sa.String(length=255), nullable=False),
        sa.Column("item_type", sa.String(length=50), nullable=True),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("is_active", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        sa.Column("created_by_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("updated_by_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["created_by_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["updated_by_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_inventory_categories_code"), "inventory_categories", ["code"], unique=True)
    op.create_index(op.f("ix_inventory_categories_name"), "inventory_categories", ["name"], unique=False)
    op.create_index(op.f("ix_inventory_categories_item_type"), "inventory_categories", ["item_type"], unique=False)
    op.create_index(op.f("ix_inventory_categories_is_active"), "inventory_categories", ["is_active"], unique=False)
    op.create_index("ix_inventory_categories_active_name", "inventory_categories", ["is_active", "name"], unique=False)
    op.create_index("ix_inventory_categories_type_active", "inventory_categories", ["item_type", "is_active"], unique=False)

    op.create_table(
        "inventory_units",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("code", sa.String(length=32), nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("abbreviation", sa.String(length=32), nullable=False),
        sa.Column("is_active", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        sa.Column("created_by_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("updated_by_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["created_by_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["updated_by_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_inventory_units_code"), "inventory_units", ["code"], unique=True)
    op.create_index(op.f("ix_inventory_units_name"), "inventory_units", ["name"], unique=False)
    op.create_index(op.f("ix_inventory_units_is_active"), "inventory_units", ["is_active"], unique=False)
    op.create_index("ix_inventory_units_active_name", "inventory_units", ["is_active", "name"], unique=False)

    op.create_table(
        "inventory_vendors",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("code", sa.String(length=64), nullable=False),
        sa.Column("name", sa.String(length=255), nullable=False),
        sa.Column("contact_name", sa.String(length=255), nullable=True),
        sa.Column("email", sa.String(length=255), nullable=True),
        sa.Column("phone", sa.String(length=80), nullable=True),
        sa.Column("address", sa.Text(), nullable=True),
        sa.Column("payment_terms", sa.String(length=120), nullable=True),
        sa.Column("lead_time_days", sa.Integer(), server_default="0", nullable=False),
        sa.Column("quality_rating", sa.String(length=50), nullable=True),
        sa.Column("is_active", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        sa.Column("created_by_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("updated_by_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["created_by_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["updated_by_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_inventory_vendors_code"), "inventory_vendors", ["code"], unique=True)
    op.create_index(op.f("ix_inventory_vendors_name"), "inventory_vendors", ["name"], unique=False)
    op.create_index(op.f("ix_inventory_vendors_email"), "inventory_vendors", ["email"], unique=False)
    op.create_index(op.f("ix_inventory_vendors_quality_rating"), "inventory_vendors", ["quality_rating"], unique=False)
    op.create_index(op.f("ix_inventory_vendors_is_active"), "inventory_vendors", ["is_active"], unique=False)
    op.create_index("ix_inventory_vendors_active_name", "inventory_vendors", ["is_active", "name"], unique=False)
    op.create_index("ix_inventory_vendors_rating_active", "inventory_vendors", ["quality_rating", "is_active"], unique=False)

    op.create_table(
        "inventory_items",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("item_code", sa.String(length=64), nullable=False),
        sa.Column("name", sa.String(length=255), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("item_type", sa.String(length=50), nullable=False),
        sa.Column("category_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("unit_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("preferred_vendor_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("medication_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("sku", sa.String(length=100), nullable=True),
        sa.Column("barcode", sa.String(length=128), nullable=True),
        sa.Column("manufacturer", sa.String(length=255), nullable=True),
        sa.Column("model_number", sa.String(length=120), nullable=True),
        sa.Column("track_lot", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        sa.Column("track_expiration", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column("reusable", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column("chargeable", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column("billing_code", sa.String(length=80), nullable=True),
        sa.Column("low_stock_threshold", sa.Numeric(12, 2), server_default="0.00", nullable=False),
        sa.Column("reorder_quantity", sa.Numeric(12, 2), server_default="0.00", nullable=False),
        sa.Column("standard_unit_cost", sa.Numeric(12, 2), server_default="0.00", nullable=False),
        sa.Column("metadata_json", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("is_active", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        sa.Column("created_by_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("updated_by_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["category_id"], ["inventory_categories.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["created_by_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["medication_id"], ["pharmacy_medication_catalog.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["preferred_vendor_id"], ["inventory_vendors.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["unit_id"], ["inventory_units.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["updated_by_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    for column in (
        "item_code",
        "name",
        "item_type",
        "category_id",
        "unit_id",
        "preferred_vendor_id",
        "medication_id",
        "sku",
        "manufacturer",
        "model_number",
        "track_expiration",
        "reusable",
        "chargeable",
        "billing_code",
        "is_active",
    ):
        op.create_index(op.f(f"ix_inventory_items_{column}"), "inventory_items", [column], unique=column == "item_code")
    op.create_index(op.f("ix_inventory_items_barcode"), "inventory_items", ["barcode"], unique=True)
    op.create_index("ix_inventory_items_type_active_name", "inventory_items", ["item_type", "is_active", "name"], unique=False)
    op.create_index("ix_inventory_items_category_active", "inventory_items", ["category_id", "is_active"], unique=False)
    op.create_index("ix_inventory_items_vendor_active", "inventory_items", ["preferred_vendor_id", "is_active"], unique=False)
    op.create_index("ix_inventory_items_medication_active", "inventory_items", ["medication_id", "is_active"], unique=False)

    op.create_table(
        "inventory_purchase_orders",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("po_number", sa.String(length=64), nullable=False),
        sa.Column("vendor_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("status", sa.String(length=50), server_default="draft", nullable=False),
        sa.Column("requested_by_department_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("ordered_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("expected_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("submitted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("approved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("approved_by_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("cancelled_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("cancel_reason", sa.Text(), nullable=True),
        sa.Column("subtotal_amount", sa.Numeric(12, 2), server_default="0.00", nullable=False),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("created_by_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("updated_by_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["approved_by_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["created_by_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["requested_by_department_id"], ["departments.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["updated_by_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["vendor_id"], ["inventory_vendors.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
    )
    for column in ("po_number", "vendor_id", "status", "requested_by_department_id", "ordered_at", "expected_at", "submitted_at", "approved_at", "approved_by_id", "completed_at", "cancelled_at"):
        op.create_index(op.f(f"ix_inventory_purchase_orders_{column}"), "inventory_purchase_orders", [column], unique=column == "po_number")
    op.create_index("ix_inventory_purchase_orders_vendor_status", "inventory_purchase_orders", ["vendor_id", "status"], unique=False)
    op.create_index("ix_inventory_purchase_orders_status_ordered", "inventory_purchase_orders", ["status", "ordered_at"], unique=False)
    op.create_index("ix_inventory_purchase_orders_expected_status", "inventory_purchase_orders", ["expected_at", "status"], unique=False)

    op.create_table(
        "inventory_purchase_order_lines",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("purchase_order_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("item_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("description", sa.String(length=255), nullable=False),
        sa.Column("quantity_ordered", sa.Numeric(12, 2), nullable=False),
        sa.Column("quantity_received", sa.Numeric(12, 2), server_default="0.00", nullable=False),
        sa.Column("unit_cost", sa.Numeric(12, 2), server_default="0.00", nullable=False),
        sa.Column("line_total", sa.Numeric(12, 2), server_default="0.00", nullable=False),
        sa.Column("status", sa.String(length=50), server_default="open", nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["item_id"], ["inventory_items.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["purchase_order_id"], ["inventory_purchase_orders.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_inventory_purchase_order_lines_purchase_order_id"), "inventory_purchase_order_lines", ["purchase_order_id"], unique=False)
    op.create_index(op.f("ix_inventory_purchase_order_lines_item_id"), "inventory_purchase_order_lines", ["item_id"], unique=False)
    op.create_index(op.f("ix_inventory_purchase_order_lines_status"), "inventory_purchase_order_lines", ["status"], unique=False)
    op.create_index("ix_inventory_purchase_order_lines_po_status", "inventory_purchase_order_lines", ["purchase_order_id", "status"], unique=False)
    op.create_index("ix_inventory_purchase_order_lines_item_status", "inventory_purchase_order_lines", ["item_id", "status"], unique=False)

    op.create_table(
        "inventory_stock_lots",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("item_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("department_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("vendor_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("purchase_order_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("purchase_order_line_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("lot_number", sa.String(length=120), nullable=True),
        sa.Column("batch_number", sa.String(length=120), nullable=True),
        sa.Column("serial_number", sa.String(length=120), nullable=True),
        sa.Column("expiration_date", sa.Date(), nullable=True),
        sa.Column("received_date", sa.Date(), nullable=False),
        sa.Column("quantity_on_hand", sa.Numeric(12, 2), server_default="0.00", nullable=False),
        sa.Column("quantity_reserved", sa.Numeric(12, 2), server_default="0.00", nullable=False),
        sa.Column("unit_cost", sa.Numeric(12, 2), server_default="0.00", nullable=False),
        sa.Column("status", sa.String(length=50), server_default="available", nullable=False),
        sa.Column("quarantine_reason", sa.Text(), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("created_by_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("updated_by_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["created_by_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["department_id"], ["departments.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["item_id"], ["inventory_items.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["purchase_order_id"], ["inventory_purchase_orders.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["purchase_order_line_id"], ["inventory_purchase_order_lines.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["updated_by_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["vendor_id"], ["inventory_vendors.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("item_id", "department_id", "lot_number", "batch_number", "serial_number", name="uq_inventory_stock_lot_identity"),
    )
    for column in ("item_id", "department_id", "vendor_id", "purchase_order_id", "purchase_order_line_id", "lot_number", "batch_number", "serial_number", "expiration_date", "received_date", "status"):
        op.create_index(op.f(f"ix_inventory_stock_lots_{column}"), "inventory_stock_lots", [column], unique=False)
    op.create_index("ix_inventory_stock_lots_item_status", "inventory_stock_lots", ["item_id", "status"], unique=False)
    op.create_index("ix_inventory_stock_lots_department_status", "inventory_stock_lots", ["department_id", "status"], unique=False)
    op.create_index("ix_inventory_stock_lots_expiration_status", "inventory_stock_lots", ["expiration_date", "status"], unique=False)

    op.create_table(
        "inventory_stock_movements",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("item_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("stock_lot_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("movement_type", sa.String(length=50), nullable=False),
        sa.Column("quantity", sa.Numeric(12, 2), nullable=False),
        sa.Column("unit_cost", sa.Numeric(12, 2), server_default="0.00", nullable=False),
        sa.Column("department_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("source_department_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("destination_department_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("lot_number", sa.String(length=120), nullable=True),
        sa.Column("batch_number", sa.String(length=120), nullable=True),
        sa.Column("expiration_date", sa.Date(), nullable=True),
        sa.Column("reference_type", sa.String(length=80), nullable=True),
        sa.Column("reference_id", sa.String(length=80), nullable=True),
        sa.Column("billing_line_item_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("reason", sa.Text(), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("performed_by_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("performed_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["billing_line_item_id"], ["billing_line_items.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["department_id"], ["departments.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["destination_department_id"], ["departments.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["item_id"], ["inventory_items.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["performed_by_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["source_department_id"], ["departments.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["stock_lot_id"], ["inventory_stock_lots.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    for column in ("item_id", "stock_lot_id", "movement_type", "department_id", "source_department_id", "destination_department_id", "lot_number", "batch_number", "expiration_date", "reference_type", "reference_id", "billing_line_item_id", "performed_by_id", "performed_at"):
        op.create_index(op.f(f"ix_inventory_stock_movements_{column}"), "inventory_stock_movements", [column], unique=False)
    op.create_index("ix_inventory_stock_movements_item_time", "inventory_stock_movements", ["item_id", "performed_at"], unique=False)
    op.create_index("ix_inventory_stock_movements_lot_time", "inventory_stock_movements", ["stock_lot_id", "performed_at"], unique=False)
    op.create_index("ix_inventory_stock_movements_type_time", "inventory_stock_movements", ["movement_type", "performed_at"], unique=False)
    op.create_index("ix_inventory_stock_movements_reference", "inventory_stock_movements", ["reference_type", "reference_id"], unique=False)
    op.create_index("ix_inventory_stock_movements_department_time", "inventory_stock_movements", ["department_id", "performed_at"], unique=False)

    op.create_table(
        "inventory_audit_events",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("actor_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("entity_type", sa.String(length=100), nullable=False),
        sa.Column("entity_id", sa.String(length=80), nullable=True),
        sa.Column("action", sa.String(length=100), nullable=False),
        sa.Column("item_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("stock_lot_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("movement_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("purchase_order_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("vendor_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("details", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["actor_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["item_id"], ["inventory_items.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["movement_id"], ["inventory_stock_movements.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["purchase_order_id"], ["inventory_purchase_orders.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["stock_lot_id"], ["inventory_stock_lots.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["vendor_id"], ["inventory_vendors.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    for column in ("actor_id", "entity_type", "entity_id", "action", "item_id", "stock_lot_id", "movement_id", "purchase_order_id", "vendor_id"):
        op.create_index(op.f(f"ix_inventory_audit_events_{column}"), "inventory_audit_events", [column], unique=False)
    op.create_index("ix_inventory_audit_events_entity", "inventory_audit_events", ["entity_type", "entity_id"], unique=False)
    op.create_index("ix_inventory_audit_events_item_created", "inventory_audit_events", ["item_id", "created_at"], unique=False)
    op.create_index("ix_inventory_audit_events_stock_created", "inventory_audit_events", ["stock_lot_id", "created_at"], unique=False)
    op.create_index("ix_inventory_audit_events_po_created", "inventory_audit_events", ["purchase_order_id", "created_at"], unique=False)


def downgrade() -> None:
    op.drop_table("inventory_audit_events")
    op.drop_table("inventory_stock_movements")
    op.drop_table("inventory_stock_lots")
    op.drop_table("inventory_purchase_order_lines")
    op.drop_table("inventory_purchase_orders")
    op.drop_table("inventory_items")
    op.drop_table("inventory_vendors")
    op.drop_table("inventory_units")
    op.drop_table("inventory_categories")
