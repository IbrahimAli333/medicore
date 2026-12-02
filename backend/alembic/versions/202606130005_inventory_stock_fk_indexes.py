"""inventory stock foreign key indexes

Revision ID: 202606130005
Revises: 202606130004
Create Date: 2026-06-13

Production note: for large production tables, create the equivalent indexes
with CREATE INDEX CONCURRENTLY or the online index playbook before relying on
this transactional Alembic migration during a release window.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Optional, Union

from alembic import op

revision: str = "202606130005"
down_revision: Optional[str] = "202606130004"
branch_labels: Optional[Union[str, Sequence[str]]] = None
depends_on: Optional[Union[str, Sequence[str]]] = None

INVENTORY_STOCK_FK_INDEXES: tuple[tuple[str, str, tuple[str, ...]], ...] = (
    (
        "inventory_stock_movements",
        "ix_inventory_stock_movements_hospital_billing_line_item_id",
        ("hospital_id", "billing_line_item_id"),
    ),
    (
        "inventory_stock_movements",
        "ix_inventory_stock_movements_hospital_department_id",
        ("hospital_id", "department_id"),
    ),
    (
        "inventory_stock_movements",
        "ix_inventory_stock_movements_hospital_destination_department_id",
        ("hospital_id", "destination_department_id"),
    ),
    (
        "inventory_stock_movements",
        "ix_inventory_stock_movements_hospital_destination_location_id",
        ("hospital_id", "destination_location_id"),
    ),
    (
        "inventory_stock_movements",
        "ix_inventory_stock_movements_hospital_item_id",
        ("hospital_id", "item_id"),
    ),
    (
        "inventory_stock_movements",
        "ix_inventory_stock_movements_hospital_source_department_id",
        ("hospital_id", "source_department_id"),
    ),
    (
        "inventory_stock_movements",
        "ix_inventory_stock_movements_hospital_source_location_id",
        ("hospital_id", "source_location_id"),
    ),
    (
        "inventory_stock_movements",
        "ix_inventory_stock_movements_hospital_stock_lot_id",
        ("hospital_id", "stock_lot_id"),
    ),
    (
        "inventory_stock_lots",
        "ix_inventory_stock_lots_created_by_id",
        ("created_by_id",),
    ),
    (
        "inventory_stock_lots",
        "ix_inventory_stock_lots_hospital_department_id",
        ("hospital_id", "department_id"),
    ),
    (
        "inventory_stock_lots",
        "ix_inventory_stock_lots_hospital_location_id",
        ("hospital_id", "location_id"),
    ),
    (
        "inventory_stock_lots",
        "ix_inventory_stock_lots_hospital_purchase_order_id",
        ("hospital_id", "purchase_order_id"),
    ),
    (
        "inventory_stock_lots",
        "ix_inventory_stock_lots_hospital_purchase_order_line_id",
        ("hospital_id", "purchase_order_line_id"),
    ),
    (
        "inventory_stock_lots",
        "ix_inventory_stock_lots_hospital_vendor_id",
        ("hospital_id", "vendor_id"),
    ),
    (
        "inventory_stock_lots",
        "ix_inventory_stock_lots_updated_by_id",
        ("updated_by_id",),
    ),
)


def upgrade() -> None:
    for table_name, index_name, columns in INVENTORY_STOCK_FK_INDEXES:
        op.create_index(index_name, table_name, list(columns), unique=False)


def downgrade() -> None:
    for table_name, index_name, _columns in reversed(INVENTORY_STOCK_FK_INDEXES):
        op.drop_index(index_name, table_name=table_name)
