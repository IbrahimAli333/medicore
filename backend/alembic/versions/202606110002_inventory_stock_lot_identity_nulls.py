"""harden inventory stock lot identity null handling

Revision ID: 202606110002
Revises: 202606110001
Create Date: 2026-06-11
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Optional, Union

from alembic import op

revision: str = "202606110002"
down_revision: Optional[str] = "202606110001"
branch_labels: Optional[Union[str, Sequence[str]]] = None
depends_on: Optional[Union[str, Sequence[str]]] = None

CONSTRAINT_NAME = "uq_inventory_stock_lot_identity"


def upgrade() -> None:
    op.drop_constraint(CONSTRAINT_NAME, "inventory_stock_lots", type_="unique")
    op.create_unique_constraint(
        CONSTRAINT_NAME,
        "inventory_stock_lots",
        [
            "hospital_id",
            "item_id",
            "department_id",
            "location_id",
            "lot_number",
            "batch_number",
            "serial_number",
        ],
        postgresql_nulls_not_distinct=True,
    )


def downgrade() -> None:
    op.drop_constraint(CONSTRAINT_NAME, "inventory_stock_lots", type_="unique")
    op.create_unique_constraint(
        CONSTRAINT_NAME,
        "inventory_stock_lots",
        ["item_id", "location_id", "lot_number", "batch_number", "serial_number"],
    )
