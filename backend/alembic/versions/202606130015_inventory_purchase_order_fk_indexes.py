"""inventory purchase order foreign key indexes

Revision ID: 202606130015
Revises: 202606130014
Create Date: 2026-06-13

Production note: for large production tables, create the equivalent indexes
with CREATE INDEX CONCURRENTLY or the online index playbook before relying on
this transactional Alembic migration during a release window.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Optional, Union

from alembic import op

revision: str = "202606130015"
down_revision: Optional[str] = "202606130014"
branch_labels: Optional[Union[str, Sequence[str]]] = None
depends_on: Optional[Union[str, Sequence[str]]] = None

INVENTORY_PURCHASE_ORDER_FK_INDEXES: tuple[tuple[str, str, tuple[str, ...]], ...] = (
    (
        "inventory_purchase_orders",
        "ix_inventory_purchase_orders_created_by_id",
        ("created_by_id",),
    ),
    (
        "inventory_purchase_orders",
        "ix_inventory_purchase_orders_updated_by_id",
        ("updated_by_id",),
    ),
    (
        "inventory_purchase_orders",
        "ix_inventory_purchase_orders_hospital_vendor_id",
        ("hospital_id", "vendor_id"),
    ),
    (
        "inventory_purchase_orders",
        "ix_inventory_purchase_orders_hospital_req_department_id",
        ("hospital_id", "requested_by_department_id"),
    ),
    (
        "inventory_purchase_order_lines",
        "ix_inventory_purchase_order_lines_hospital_item_id",
        ("hospital_id", "item_id"),
    ),
    (
        "inventory_purchase_order_lines",
        "ix_inventory_purchase_order_lines_hospital_purchase_order_id",
        ("hospital_id", "purchase_order_id"),
    ),
)


def upgrade() -> None:
    for table_name, index_name, columns in INVENTORY_PURCHASE_ORDER_FK_INDEXES:
        op.create_index(index_name, table_name, list(columns), unique=False)


def downgrade() -> None:
    for table_name, index_name, _columns in reversed(INVENTORY_PURCHASE_ORDER_FK_INDEXES):
        op.drop_index(index_name, table_name=table_name)
