"""inventory item and stock transfer foreign key indexes

Revision ID: 202606130008
Revises: 202606130007
Create Date: 2026-06-13

Production note: for large production tables, create the equivalent indexes
with CREATE INDEX CONCURRENTLY or the online index playbook before relying on
this transactional Alembic migration during a release window.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Optional, Union

from alembic import op

revision: str = "202606130008"
down_revision: Optional[str] = "202606130007"
branch_labels: Optional[Union[str, Sequence[str]]] = None
depends_on: Optional[Union[str, Sequence[str]]] = None

INVENTORY_ITEM_TRANSFER_FK_INDEXES: tuple[tuple[str, str, tuple[str, ...]], ...] = (
    (
        "inventory_items",
        "ix_inventory_items_created_by_id",
        ("created_by_id",),
    ),
    (
        "inventory_items",
        "ix_inventory_items_hospital_category_id",
        ("hospital_id", "category_id"),
    ),
    (
        "inventory_items",
        "ix_inventory_items_hospital_medication_id",
        ("hospital_id", "medication_id"),
    ),
    (
        "inventory_items",
        "ix_inventory_items_hospital_preferred_vendor_id",
        ("hospital_id", "preferred_vendor_id"),
    ),
    (
        "inventory_items",
        "ix_inventory_items_hospital_unit_id",
        ("hospital_id", "unit_id"),
    ),
    (
        "inventory_items",
        "ix_inventory_items_updated_by_id",
        ("updated_by_id",),
    ),
    (
        "inventory_stock_transfers",
        "ix_inventory_stock_transfers_hospital_destination_stock_lot_id",
        ("hospital_id", "destination_stock_lot_id"),
    ),
    (
        "inventory_stock_transfers",
        "ix_inventory_stock_transfers_hospital_from_location_id",
        ("hospital_id", "from_location_id"),
    ),
    (
        "inventory_stock_transfers",
        "ix_inventory_stock_transfers_hospital_item_id",
        ("hospital_id", "item_id"),
    ),
    (
        "inventory_stock_transfers",
        "ix_inventory_stock_transfers_hospital_source_stock_lot_id",
        ("hospital_id", "source_stock_lot_id"),
    ),
    (
        "inventory_stock_transfers",
        "ix_inventory_stock_transfers_hospital_to_location_id",
        ("hospital_id", "to_location_id"),
    ),
)


def upgrade() -> None:
    for table_name, index_name, columns in INVENTORY_ITEM_TRANSFER_FK_INDEXES:
        op.create_index(index_name, table_name, list(columns), unique=False)


def downgrade() -> None:
    for table_name, index_name, _columns in reversed(INVENTORY_ITEM_TRANSFER_FK_INDEXES):
        op.drop_index(index_name, table_name=table_name)
