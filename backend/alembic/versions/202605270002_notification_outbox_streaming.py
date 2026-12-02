"""notification outbox streaming tenancy

Revision ID: 202605270002
Revises: 202605270001
Create Date: 2026-05-27
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Optional, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "202605270002"
down_revision: Optional[str] = "202605270001"
branch_labels: Optional[Union[str, Sequence[str]]] = None
depends_on: Optional[Union[str, Sequence[str]]] = None

UUID_COL = postgresql.UUID(as_uuid=True)
DEFAULT_HOSPITAL_ID = "00000000-0000-0000-0000-000000000001"


def _backfill_hospital_id(table_name: str) -> None:
    op.execute(
        sa.text(
            f"""
            update {table_name} as tenant_table
            set hospital_id = patients.hospital_id
            from patients
            where tenant_table.patient_id = patients.id
              and tenant_table.hospital_id is null
            """
        )
    )
    op.execute(
        sa.text(
            f"update {table_name} set hospital_id = '{DEFAULT_HOSPITAL_ID}'::uuid where hospital_id is null"
        )
    )


def upgrade() -> None:
    op.add_column("notifications", sa.Column("hospital_id", UUID_COL, nullable=True))
    _backfill_hospital_id("notifications")
    op.alter_column("notifications", "hospital_id", nullable=False)
    op.create_foreign_key(
        "fk_notifications_hospital_id_hospitals",
        "notifications",
        "hospitals",
        ["hospital_id"],
        ["id"],
        ondelete="RESTRICT",
    )
    op.create_index(op.f("ix_notifications_hospital_id"), "notifications", ["hospital_id"], unique=False)
    op.create_index("ix_notifications_hospital_created", "notifications", ["hospital_id", "created_at"], unique=False)

    op.add_column("activity_events", sa.Column("hospital_id", UUID_COL, nullable=True))
    _backfill_hospital_id("activity_events")
    op.alter_column("activity_events", "hospital_id", nullable=False)
    op.create_foreign_key(
        "fk_activity_events_hospital_id_hospitals",
        "activity_events",
        "hospitals",
        ["hospital_id"],
        ["id"],
        ondelete="RESTRICT",
    )
    op.create_index(op.f("ix_activity_events_hospital_id"), "activity_events", ["hospital_id"], unique=False)
    op.create_index("ix_activity_events_hospital_created", "activity_events", ["hospital_id", "created_at"], unique=False)

    op.create_table(
        "notification_outbox",
        sa.Column("id", UUID_COL, nullable=False),
        sa.Column("hospital_id", UUID_COL, nullable=False),
        sa.Column("notification_id", UUID_COL, nullable=False),
        sa.Column("delivery_id", UUID_COL, nullable=False),
        sa.Column("event_type", sa.String(length=120), nullable=False),
        sa.Column("channel", sa.String(length=40), nullable=False),
        sa.Column("status", sa.String(length=40), nullable=False),
        sa.Column("payload", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("attempts", sa.Integer(), nullable=False),
        sa.Column("max_attempts", sa.Integer(), nullable=False),
        sa.Column("next_attempt_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("locked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("locked_by", sa.String(length=120), nullable=True),
        sa.Column("provider_message_id", sa.String(length=255), nullable=True),
        sa.Column("error", sa.Text(), nullable=True),
        sa.Column("delivered_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["delivery_id"], ["notification_deliveries.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["hospital_id"], ["hospitals.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["notification_id"], ["notifications.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_notification_outbox_channel"), "notification_outbox", ["channel"], unique=False)
    op.create_index(op.f("ix_notification_outbox_delivery_id"), "notification_outbox", ["delivery_id"], unique=False)
    op.create_index(op.f("ix_notification_outbox_event_type"), "notification_outbox", ["event_type"], unique=False)
    op.create_index(op.f("ix_notification_outbox_hospital_id"), "notification_outbox", ["hospital_id"], unique=False)
    op.create_index("ix_notification_outbox_hospital_status", "notification_outbox", ["hospital_id", "status"], unique=False)
    op.create_index("ix_notification_outbox_locked", "notification_outbox", ["locked_at", "locked_by"], unique=False)
    op.create_index(op.f("ix_notification_outbox_notification_id"), "notification_outbox", ["notification_id"], unique=False)
    op.create_index(op.f("ix_notification_outbox_status"), "notification_outbox", ["status"], unique=False)
    op.create_index("ix_notification_outbox_status_next_attempt", "notification_outbox", ["status", "next_attempt_at"], unique=False)


def downgrade() -> None:
    op.drop_index("ix_notification_outbox_status_next_attempt", table_name="notification_outbox")
    op.drop_index(op.f("ix_notification_outbox_status"), table_name="notification_outbox")
    op.drop_index(op.f("ix_notification_outbox_notification_id"), table_name="notification_outbox")
    op.drop_index("ix_notification_outbox_locked", table_name="notification_outbox")
    op.drop_index("ix_notification_outbox_hospital_status", table_name="notification_outbox")
    op.drop_index(op.f("ix_notification_outbox_hospital_id"), table_name="notification_outbox")
    op.drop_index(op.f("ix_notification_outbox_event_type"), table_name="notification_outbox")
    op.drop_index(op.f("ix_notification_outbox_delivery_id"), table_name="notification_outbox")
    op.drop_index(op.f("ix_notification_outbox_channel"), table_name="notification_outbox")
    op.drop_table("notification_outbox")

    op.drop_index("ix_activity_events_hospital_created", table_name="activity_events")
    op.drop_index(op.f("ix_activity_events_hospital_id"), table_name="activity_events")
    op.drop_constraint("fk_activity_events_hospital_id_hospitals", "activity_events", type_="foreignkey")
    op.drop_column("activity_events", "hospital_id")

    op.drop_index("ix_notifications_hospital_created", table_name="notifications")
    op.drop_index(op.f("ix_notifications_hospital_id"), table_name="notifications")
    op.drop_constraint("fk_notifications_hospital_id_hospitals", "notifications", type_="foreignkey")
    op.drop_column("notifications", "hospital_id")
