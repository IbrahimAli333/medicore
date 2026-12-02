"""notification dedupe tenant scope

Revision ID: 202605270003
Revises: 202605270002
Create Date: 2026-05-27
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Optional, Union

from alembic import op

revision: str = "202605270003"
down_revision: Optional[str] = "202605270002"
branch_labels: Optional[Union[str, Sequence[str]]] = None
depends_on: Optional[Union[str, Sequence[str]]] = None


def upgrade() -> None:
    op.drop_index(op.f("ix_notifications_dedupe_key"), table_name="notifications")
    op.create_index(op.f("ix_notifications_dedupe_key"), "notifications", ["dedupe_key"], unique=False)
    op.create_unique_constraint(
        "uq_notifications_hospital_dedupe_key",
        "notifications",
        ["hospital_id", "dedupe_key"],
    )


def downgrade() -> None:
    op.drop_constraint("uq_notifications_hospital_dedupe_key", "notifications", type_="unique")
    op.drop_index(op.f("ix_notifications_dedupe_key"), table_name="notifications")
    op.create_index(op.f("ix_notifications_dedupe_key"), "notifications", ["dedupe_key"], unique=True)
