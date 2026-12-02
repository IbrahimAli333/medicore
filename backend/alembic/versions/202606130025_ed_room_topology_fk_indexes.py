"""ED room topology foreign key indexes

Revision ID: 202606130025
Revises: 202606130024
Create Date: 2026-06-13

Production note: for large production tables, create the equivalent indexes
with CREATE INDEX CONCURRENTLY or the online index playbook before relying on
this transactional Alembic migration during a release window.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Optional, Union

from alembic import op

revision: str = "202606130025"
down_revision: Optional[str] = "202606130024"
branch_labels: Optional[Union[str, Sequence[str]]] = None
depends_on: Optional[Union[str, Sequence[str]]] = None

ED_ROOM_TOPOLOGY_FK_INDEXES: tuple[tuple[str, str, tuple[str, ...]], ...] = (
    (
        "ed_rooms",
        "ix_ed_rooms_hospital_department_id",
        ("hospital_id", "department_id"),
    ),
    (
        "ed_rooms",
        "ix_ed_rooms_hospital_stock_location_id",
        ("hospital_id", "stock_location_id"),
    ),
)


def upgrade() -> None:
    for table_name, index_name, columns in ED_ROOM_TOPOLOGY_FK_INDEXES:
        op.create_index(index_name, table_name, list(columns), unique=False)


def downgrade() -> None:
    for table_name, index_name, _columns in reversed(ED_ROOM_TOPOLOGY_FK_INDEXES):
        op.drop_index(index_name, table_name=table_name)
