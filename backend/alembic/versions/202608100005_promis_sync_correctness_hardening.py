"""promis synchronization correctness hardening phase 2a1

Revision ID: 202608100005
Revises: 202608100004
Create Date: 2026-08-28
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Optional, Union

import sqlalchemy as sa
from alembic import op

revision: str = "202608100005"
down_revision: Optional[str] = "202608100004"
branch_labels: Optional[Union[str, Sequence[str]]] = None
depends_on: Optional[Union[str, Sequence[str]]] = None


def upgrade() -> None:
    op.create_index(
        "uq_integration_sync_runs_hospital_source_running",
        "integration_sync_runs",
        ["hospital_id", "source_connection_id"],
        unique=True,
        postgresql_where=sa.text("state = 'running'"),
    )


def downgrade() -> None:
    op.drop_index(
        "uq_integration_sync_runs_hospital_source_running",
        table_name="integration_sync_runs",
    )
