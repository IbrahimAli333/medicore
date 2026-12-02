"""inventory audit event foreign key indexes

Revision ID: 202606130034
Revises: 202606130033
Create Date: 2026-06-13

Production note: for large production audit-event tables, create the
equivalent indexes with CREATE INDEX CONCURRENTLY or the online index playbook
before relying on this transactional Alembic migration during a release window.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Optional, Union

from alembic import op

revision: str = "202606130034"
down_revision: Optional[str] = "202606130033"
branch_labels: Optional[Union[str, Sequence[str]]] = None
depends_on: Optional[Union[str, Sequence[str]]] = None

INVENTORY_AUDIT_EVENT_FK_INDEXES: tuple[tuple[str, str, tuple[str, ...]], ...] = (
    (
        "inventory_audit_events",
        "ix_inventory_audit_events_hospital_item_created_at",
        ("hospital_id", "item_id", "created_at"),
    ),
    (
        "inventory_audit_events",
        "ix_inventory_audit_events_hospital_stock_lot_created_at",
        ("hospital_id", "stock_lot_id", "created_at"),
    ),
    (
        "inventory_audit_events",
        "ix_inventory_audit_events_hospital_purchase_order_created_at",
        ("hospital_id", "purchase_order_id", "created_at"),
    ),
    (
        "inventory_audit_events",
        "ix_inventory_audit_events_hospital_vendor_created_at",
        ("hospital_id", "vendor_id", "created_at"),
    ),
    (
        "inventory_audit_events",
        "ix_inventory_audit_events_hospital_actor_id",
        ("hospital_id", "actor_id"),
    ),
    (
        "inventory_audit_events",
        "ix_inventory_audit_events_hospital_movement_id",
        ("hospital_id", "movement_id"),
    ),
    (
        "inventory_audit_events",
        "ix_inventory_audit_events_hospital_transfer_id",
        ("hospital_id", "transfer_id"),
    ),
)


def upgrade() -> None:
    for table_name, index_name, columns in INVENTORY_AUDIT_EVENT_FK_INDEXES:
        op.create_index(index_name, table_name, list(columns), unique=False)


def downgrade() -> None:
    for table_name, index_name, _columns in reversed(INVENTORY_AUDIT_EVENT_FK_INDEXES):
        op.drop_index(index_name, table_name=table_name)
