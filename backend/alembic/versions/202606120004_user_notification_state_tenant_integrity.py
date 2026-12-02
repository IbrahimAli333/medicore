"""user notification state tenant integrity

Revision ID: 202606120004
Revises: 202606120003
Create Date: 2026-06-12
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Optional, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "202606120004"
down_revision: Optional[str] = "202606120003"
branch_labels: Optional[Union[str, Sequence[str]]] = None
depends_on: Optional[Union[str, Sequence[str]]] = None

UUID_COL = postgresql.UUID(as_uuid=True)

HOSPITAL_FK = "fk_user_notification_states_hospital_id_hospitals"
NOTIFICATION_TENANT_FK = "fk_tenant_user_notification_states_notification_id"
USER_MEMBERSHIP_FK = "fk_tenant_user_notification_states_user_id"

TENANT_LEADING_INDEXES: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("ix_user_notification_states_hospital_user_read", ("hospital_id", "user_id", "read_at")),
    ("ix_user_notification_states_hospital_user_archived", ("hospital_id", "user_id", "archived_at")),
    ("ix_user_notification_states_hospital_user_dismissed", ("hospital_id", "user_id", "dismissed_at")),
    ("ix_user_notification_states_hospital_notification", ("hospital_id", "notification_id")),
)


def upgrade() -> None:
    op.add_column("user_notification_states", sa.Column("hospital_id", UUID_COL, nullable=True))
    op.execute(
        sa.text(
            """
            update user_notification_states as state
            set hospital_id = notification.hospital_id
            from notifications as notification
            where state.notification_id = notification.id
              and state.hospital_id is null
            """
        )
    )
    op.alter_column("user_notification_states", "hospital_id", existing_type=UUID_COL, nullable=False)

    op.create_foreign_key(
        HOSPITAL_FK,
        "user_notification_states",
        "hospitals",
        ["hospital_id"],
        ["id"],
        ondelete="RESTRICT",
    )
    op.create_foreign_key(
        NOTIFICATION_TENANT_FK,
        "user_notification_states",
        "notifications",
        ["hospital_id", "notification_id"],
        ["hospital_id", "id"],
        ondelete="CASCADE",
    )
    op.create_foreign_key(
        USER_MEMBERSHIP_FK,
        "user_notification_states",
        "user_hospital_memberships",
        ["hospital_id", "user_id"],
        ["hospital_id", "user_id"],
    )

    op.create_index(
        op.f("ix_user_notification_states_hospital_id"),
        "user_notification_states",
        ["hospital_id"],
        unique=False,
    )
    for index_name, columns in TENANT_LEADING_INDEXES:
        op.create_index(index_name, "user_notification_states", list(columns), unique=False)


def downgrade() -> None:
    for index_name, _columns in reversed(TENANT_LEADING_INDEXES):
        op.drop_index(index_name, table_name="user_notification_states")
    op.drop_index(op.f("ix_user_notification_states_hospital_id"), table_name="user_notification_states")

    op.drop_constraint(USER_MEMBERSHIP_FK, "user_notification_states", type_="foreignkey")
    op.drop_constraint(NOTIFICATION_TENANT_FK, "user_notification_states", type_="foreignkey")
    op.drop_constraint(HOSPITAL_FK, "user_notification_states", type_="foreignkey")
    op.drop_column("user_notification_states", "hospital_id")
