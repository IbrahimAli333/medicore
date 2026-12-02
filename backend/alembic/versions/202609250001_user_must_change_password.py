"""user must change password flag

Revision ID: 202609250001
Revises: 202608100005
Create Date: 2026-09-25
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Optional, Union

import sqlalchemy as sa
from alembic import op

revision: str = "202609250001"
down_revision: Optional[str] = "202608100005"
branch_labels: Optional[Union[str, Sequence[str]]] = None
depends_on: Optional[Union[str, Sequence[str]]] = None


def upgrade() -> None:
    # Existing accounts are not forced to rotate; the flag applies to accounts
    # created or reset from this revision on.
    op.add_column(
        "users",
        sa.Column("must_change_password", sa.Boolean(), nullable=False, server_default=sa.false()),
    )


def downgrade() -> None:
    op.drop_column("users", "must_change_password")
