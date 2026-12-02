"""inpatient topology foreign key indexes

Revision ID: 202606130020
Revises: 202606130019
Create Date: 2026-06-13

Production note: for large production tables, create the equivalent indexes
with CREATE INDEX CONCURRENTLY or the online index playbook before relying on
this transactional Alembic migration during a release window.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Optional, Union

from alembic import op

revision: str = "202606130020"
down_revision: Optional[str] = "202606130019"
branch_labels: Optional[Union[str, Sequence[str]]] = None
depends_on: Optional[Union[str, Sequence[str]]] = None

INPATIENT_TOPOLOGY_FK_INDEXES: tuple[tuple[str, str, tuple[str, ...]], ...] = (
    (
        "inpatient_wards",
        "ix_inpatient_wards_hospital_department_id",
        ("hospital_id", "department_id"),
    ),
    (
        "inpatient_wards",
        "ix_inpatient_wards_hospital_stock_location_id",
        ("hospital_id", "stock_location_id"),
    ),
    (
        "inpatient_rooms",
        "ix_inpatient_rooms_hospital_ward_id",
        ("hospital_id", "ward_id"),
    ),
    (
        "inpatient_beds",
        "ix_inpatient_beds_hospital_room_id",
        ("hospital_id", "room_id"),
    ),
    (
        "inpatient_beds",
        "ix_inpatient_beds_hospital_ward_id",
        ("hospital_id", "ward_id"),
    ),
)


def upgrade() -> None:
    for table_name, index_name, columns in INPATIENT_TOPOLOGY_FK_INDEXES:
        op.create_index(index_name, table_name, list(columns), unique=False)


def downgrade() -> None:
    for table_name, index_name, _columns in reversed(INPATIENT_TOPOLOGY_FK_INDEXES):
        op.drop_index(index_name, table_name=table_name)
