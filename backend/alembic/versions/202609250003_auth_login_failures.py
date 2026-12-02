"""failed sign-in attempts for per-user admin review

Revision ID: 202609250003
Revises: 202609250002
Create Date: 2026-09-25
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Optional, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import UUID

revision: str = "202609250003"
down_revision: Optional[str] = "202609250002"
branch_labels: Optional[Union[str, Sequence[str]]] = None
depends_on: Optional[Union[str, Sequence[str]]] = None


def upgrade() -> None:
    op.create_table(
        "auth_login_failures",
        sa.Column("id", UUID(as_uuid=True), nullable=False),
        sa.Column("user_id", UUID(as_uuid=True), nullable=True),
        sa.Column("email_fingerprint", sa.String(length=64), nullable=False),
        sa.Column("reason", sa.String(length=32), nullable=False),
        sa.Column("ip_address", sa.String(length=45), nullable=True),
        sa.Column("user_agent", sa.String(length=512), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint(
            "reason IN ('invalid_password', 'inactive_account', 'unknown_account', 'rate_limited')",
            name="ck_auth_login_failures_reason",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name="fk_auth_login_failures_user_id",
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_auth_login_failures"),
    )
    op.create_index("ix_auth_login_failures_user_created", "auth_login_failures", ["user_id", "created_at"])
    op.create_index("ix_auth_login_failures_email_fingerprint", "auth_login_failures", ["email_fingerprint"])
    op.create_index("ix_auth_login_failures_created_at", "auth_login_failures", ["created_at"])


def downgrade() -> None:
    op.drop_index("ix_auth_login_failures_created_at", table_name="auth_login_failures")
    op.drop_index("ix_auth_login_failures_email_fingerprint", table_name="auth_login_failures")
    op.drop_index("ix_auth_login_failures_user_created", table_name="auth_login_failures")
    op.drop_table("auth_login_failures")
