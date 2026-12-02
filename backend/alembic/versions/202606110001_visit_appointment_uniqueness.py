"""enforce one visit per appointment

Revision ID: 202606110001
Revises: 202606090001
Create Date: 2026-06-11
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Optional, Union

import sqlalchemy as sa
from alembic import op

revision: str = "202606110001"
down_revision: Optional[str] = "202606090001"
branch_labels: Optional[Union[str, Sequence[str]]] = None
depends_on: Optional[Union[str, Sequence[str]]] = None

INDEX_NAME = "uq_visits_hospital_appointment_not_null"


def upgrade() -> None:
    op.create_index(
        INDEX_NAME,
        "visits",
        ["hospital_id", "appointment_id"],
        unique=True,
        postgresql_where=sa.text("appointment_id IS NOT NULL"),
    )


def downgrade() -> None:
    op.drop_index(INDEX_NAME, table_name="visits")
