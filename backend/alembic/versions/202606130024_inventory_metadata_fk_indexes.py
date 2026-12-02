"""inventory metadata foreign key indexes

Revision ID: 202606130024
Revises: 202606130023
Create Date: 2026-06-13

Production note: for large production tables, create the equivalent indexes
with CREATE INDEX CONCURRENTLY or the online index playbook before relying on
this transactional Alembic migration during a release window.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Optional, Union

from alembic import op

revision: str = "202606130024"
down_revision: Optional[str] = "202606130023"
branch_labels: Optional[Union[str, Sequence[str]]] = None
depends_on: Optional[Union[str, Sequence[str]]] = None

INVENTORY_METADATA_FK_INDEXES: tuple[tuple[str, str, tuple[str, ...]], ...] = (
    (
        "inventory_categories",
        "ix_inventory_categories_created_by_id",
        ("created_by_id",),
    ),
    (
        "inventory_categories",
        "ix_inventory_categories_updated_by_id",
        ("updated_by_id",),
    ),
    (
        "inventory_units",
        "ix_inventory_units_created_by_id",
        ("created_by_id",),
    ),
    (
        "inventory_units",
        "ix_inventory_units_updated_by_id",
        ("updated_by_id",),
    ),
    (
        "inventory_vendors",
        "ix_inventory_vendors_created_by_id",
        ("created_by_id",),
    ),
    (
        "inventory_vendors",
        "ix_inventory_vendors_updated_by_id",
        ("updated_by_id",),
    ),
    (
        "inventory_stock_locations",
        "ix_inventory_stock_locations_hospital_department_id",
        ("hospital_id", "department_id"),
    ),
    (
        "inventory_stock_locations",
        "ix_inventory_stock_locations_hospital_manager_staff_id",
        ("hospital_id", "manager_staff_id"),
    ),
)


def upgrade() -> None:
    for table_name, index_name, columns in INVENTORY_METADATA_FK_INDEXES:
        op.create_index(index_name, table_name, list(columns), unique=False)


def downgrade() -> None:
    for table_name, index_name, _columns in reversed(INVENTORY_METADATA_FK_INDEXES):
        op.drop_index(index_name, table_name=table_name)
