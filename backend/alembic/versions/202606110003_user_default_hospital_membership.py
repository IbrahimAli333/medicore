"""enforce one default hospital membership per user

Revision ID: 202606110003
Revises: 202606110002
Create Date: 2026-06-11
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Optional, Union

import sqlalchemy as sa
from alembic import op

revision: str = "202606110003"
down_revision: Optional[str] = "202606110002"
branch_labels: Optional[Union[str, Sequence[str]]] = None
depends_on: Optional[Union[str, Sequence[str]]] = None

INDEX_NAME = "uq_user_hospital_memberships_one_default"


def upgrade() -> None:
    op.create_index(
        INDEX_NAME,
        "user_hospital_memberships",
        ["user_id"],
        unique=True,
        postgresql_where=sa.text("is_default IS TRUE"),
    )


def downgrade() -> None:
    op.drop_index(INDEX_NAME, table_name="user_hospital_memberships")
