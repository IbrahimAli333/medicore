"""system setup state for one-time first-admin setup

Revision ID: 202609250002
Revises: 202609250001
Create Date: 2026-09-25
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Optional, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import UUID

revision: str = "202609250002"
down_revision: Optional[str] = "202609250001"
branch_labels: Optional[Union[str, Sequence[str]]] = None
depends_on: Optional[Union[str, Sequence[str]]] = None


def upgrade() -> None:
    op.create_table(
        "system_setup_state",
        sa.Column("id", sa.SmallInteger(), nullable=False),
        sa.Column(
            "first_admin_completed_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("first_admin_user_id", UUID(as_uuid=True), nullable=True),
        sa.CheckConstraint("id = 1", name="ck_system_setup_state_singleton"),
        sa.ForeignKeyConstraint(
            ["first_admin_user_id"],
            ["users.id"],
            name="fk_system_setup_state_first_admin_user_id",
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_system_setup_state"),
    )
    op.create_index(
        "ix_system_setup_state_first_admin_user_id",
        "system_setup_state",
        ["first_admin_user_id"],
    )
    # Installs that already have an admin, or already ran the bootstrap, are
    # past setup: close the bootstrap endpoint for them from this revision on.
    op.execute(
        """
        INSERT INTO system_setup_state (id, first_admin_completed_at, first_admin_user_id)
        SELECT 1, now(), (
            SELECT u.id
            FROM users u
            WHERE u.role = 'admin'
               OR EXISTS (
                   SELECT 1 FROM user_hospital_memberships m
                   WHERE m.user_id = u.id AND m.role = 'admin'
               )
            ORDER BY u.created_at, u.id
            LIMIT 1
        )
        WHERE EXISTS (SELECT 1 FROM users WHERE role = 'admin')
           OR EXISTS (SELECT 1 FROM user_hospital_memberships WHERE role = 'admin')
           OR EXISTS (SELECT 1 FROM audit_logs WHERE action = 'bootstrap_admin')
        """
    )


def downgrade() -> None:
    op.drop_index("ix_system_setup_state_first_admin_user_id", table_name="system_setup_state")
    op.drop_table("system_setup_state")
