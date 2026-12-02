"""audit logs tenant scope

Revision ID: 202605270005
Revises: 202605270004
Create Date: 2026-05-27
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Optional, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "202605270005"
down_revision: Optional[str] = "202605270004"
branch_labels: Optional[Union[str, Sequence[str]]] = None
depends_on: Optional[Union[str, Sequence[str]]] = None

UUID_COL = postgresql.UUID(as_uuid=True)
DEFAULT_HOSPITAL_ID = "00000000-0000-0000-0000-000000000001"


def upgrade() -> None:
    op.add_column("audit_logs", sa.Column("hospital_id", UUID_COL, nullable=True))
    op.execute(
        sa.text(
            f"""
            update audit_logs
            set hospital_id = '{DEFAULT_HOSPITAL_ID}'::uuid
            where hospital_id is null
            """
        )
    )
    op.create_foreign_key(
        "fk_audit_logs_hospital_id",
        "audit_logs",
        "hospitals",
        ["hospital_id"],
        ["id"],
        ondelete="RESTRICT",
    )
    op.create_index(op.f("ix_audit_logs_hospital_id"), "audit_logs", ["hospital_id"], unique=False)


def downgrade() -> None:
    op.drop_index(op.f("ix_audit_logs_hospital_id"), table_name="audit_logs")
    op.drop_constraint("fk_audit_logs_hospital_id", "audit_logs", type_="foreignkey")
    op.drop_column("audit_logs", "hospital_id")
