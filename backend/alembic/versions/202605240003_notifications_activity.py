"""notifications and activity event stream

Revision ID: 202605240003
Revises: 202605240002
Create Date: 2026-05-24 00:00:00.000000
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "202605240003"
down_revision: Union[str, None] = "202605240002"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "notifications",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("event_type", sa.String(length=120), nullable=False),
        sa.Column("priority", sa.String(length=20), server_default="info", nullable=False),
        sa.Column("category", sa.String(length=80), server_default="operational", nullable=False),
        sa.Column("title", sa.String(length=255), nullable=False),
        sa.Column("message", sa.Text(), nullable=False),
        sa.Column("title_i18n", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("message_i18n", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("source_module", sa.String(length=80), nullable=True),
        sa.Column("source_entity_type", sa.String(length=120), nullable=True),
        sa.Column("source_entity_id", sa.String(length=120), nullable=True),
        sa.Column("patient_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("department_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("target_user_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("target_staff_profile_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("target_department_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("target_roles", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("broadcast", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column("delivery_channels", postgresql.JSONB(astext_type=sa.Text()), server_default=sa.text("'[\"in_app\"]'::jsonb"), nullable=False),
        sa.Column("dedupe_key", sa.String(length=255), nullable=True),
        sa.Column("metadata_json", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_by_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["created_by_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["department_id"], ["departments.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["patient_id"], ["patients.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["target_department_id"], ["departments.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["target_staff_profile_id"], ["staff_profiles.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["target_user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    for column in (
        "event_type",
        "priority",
        "category",
        "source_module",
        "source_entity_type",
        "source_entity_id",
        "patient_id",
        "department_id",
        "target_user_id",
        "target_staff_profile_id",
        "target_department_id",
        "broadcast",
        "dedupe_key",
        "expires_at",
        "created_by_id",
        "created_at",
    ):
        op.create_index(op.f(f"ix_notifications_{column}"), "notifications", [column], unique=column == "dedupe_key")
    op.create_index("ix_notifications_priority_created", "notifications", ["priority", "created_at"], unique=False)
    op.create_index("ix_notifications_patient_created", "notifications", ["patient_id", "created_at"], unique=False)
    op.create_index("ix_notifications_module_created", "notifications", ["source_module", "created_at"], unique=False)
    op.create_index("ix_notifications_target_user_created", "notifications", ["target_user_id", "created_at"], unique=False)
    op.create_index("ix_notifications_target_department_created", "notifications", ["target_department_id", "created_at"], unique=False)

    op.create_table(
        "user_notification_states",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("notification_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("read_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("dismissed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("archived_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["notification_id"], ["notifications.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("notification_id", "user_id", name="uq_user_notification_state_notification_user"),
    )
    for column in ("notification_id", "user_id", "read_at", "dismissed_at", "archived_at"):
        op.create_index(op.f(f"ix_user_notification_states_{column}"), "user_notification_states", [column], unique=False)
    op.create_index("ix_user_notification_states_user_read", "user_notification_states", ["user_id", "read_at"], unique=False)
    op.create_index("ix_user_notification_states_user_archived", "user_notification_states", ["user_id", "archived_at"], unique=False)
    op.create_index("ix_user_notification_states_user_dismissed", "user_notification_states", ["user_id", "dismissed_at"], unique=False)

    op.create_table(
        "notification_deliveries",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("notification_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("channel", sa.String(length=40), nullable=False),
        sa.Column("status", sa.String(length=40), server_default="queued", nullable=False),
        sa.Column("destination", sa.String(length=255), nullable=True),
        sa.Column("provider_message_id", sa.String(length=255), nullable=True),
        sa.Column("error", sa.Text(), nullable=True),
        sa.Column("attempted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("delivered_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["notification_id"], ["notifications.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    for column in ("notification_id", "channel", "status"):
        op.create_index(op.f(f"ix_notification_deliveries_{column}"), "notification_deliveries", [column], unique=False)
    op.create_index("ix_notification_deliveries_notification_channel", "notification_deliveries", ["notification_id", "channel"], unique=False)
    op.create_index("ix_notification_deliveries_channel_status", "notification_deliveries", ["channel", "status"], unique=False)

    op.create_table(
        "activity_events",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("event_type", sa.String(length=120), nullable=False),
        sa.Column("priority", sa.String(length=20), server_default="info", nullable=False),
        sa.Column("category", sa.String(length=80), server_default="operational", nullable=False),
        sa.Column("source_module", sa.String(length=80), nullable=False),
        sa.Column("source_entity_type", sa.String(length=120), nullable=True),
        sa.Column("source_entity_id", sa.String(length=120), nullable=True),
        sa.Column("title", sa.String(length=255), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("title_i18n", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("description_i18n", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("actor_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("patient_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("department_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("metadata_json", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["actor_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["department_id"], ["departments.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["patient_id"], ["patients.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    for column in (
        "event_type",
        "priority",
        "category",
        "source_module",
        "source_entity_type",
        "source_entity_id",
        "actor_id",
        "patient_id",
        "department_id",
        "created_at",
    ):
        op.create_index(op.f(f"ix_activity_events_{column}"), "activity_events", [column], unique=False)
    op.create_index("ix_activity_events_module_created", "activity_events", ["source_module", "created_at"], unique=False)
    op.create_index("ix_activity_events_patient_created", "activity_events", ["patient_id", "created_at"], unique=False)
    op.create_index("ix_activity_events_department_created", "activity_events", ["department_id", "created_at"], unique=False)
    op.create_index("ix_activity_events_priority_created", "activity_events", ["priority", "created_at"], unique=False)


def downgrade() -> None:
    op.drop_index("ix_activity_events_priority_created", table_name="activity_events")
    op.drop_index("ix_activity_events_department_created", table_name="activity_events")
    op.drop_index("ix_activity_events_patient_created", table_name="activity_events")
    op.drop_index("ix_activity_events_module_created", table_name="activity_events")
    for column in (
        "created_at",
        "department_id",
        "patient_id",
        "actor_id",
        "source_entity_id",
        "source_entity_type",
        "source_module",
        "category",
        "priority",
        "event_type",
    ):
        op.drop_index(op.f(f"ix_activity_events_{column}"), table_name="activity_events")
    op.drop_table("activity_events")

    op.drop_index("ix_notification_deliveries_channel_status", table_name="notification_deliveries")
    op.drop_index("ix_notification_deliveries_notification_channel", table_name="notification_deliveries")
    for column in ("status", "channel", "notification_id"):
        op.drop_index(op.f(f"ix_notification_deliveries_{column}"), table_name="notification_deliveries")
    op.drop_table("notification_deliveries")

    op.drop_index("ix_user_notification_states_user_dismissed", table_name="user_notification_states")
    op.drop_index("ix_user_notification_states_user_archived", table_name="user_notification_states")
    op.drop_index("ix_user_notification_states_user_read", table_name="user_notification_states")
    for column in ("archived_at", "dismissed_at", "read_at", "user_id", "notification_id"):
        op.drop_index(op.f(f"ix_user_notification_states_{column}"), table_name="user_notification_states")
    op.drop_table("user_notification_states")

    op.drop_index("ix_notifications_target_department_created", table_name="notifications")
    op.drop_index("ix_notifications_target_user_created", table_name="notifications")
    op.drop_index("ix_notifications_module_created", table_name="notifications")
    op.drop_index("ix_notifications_patient_created", table_name="notifications")
    op.drop_index("ix_notifications_priority_created", table_name="notifications")
    for column in (
        "created_at",
        "created_by_id",
        "expires_at",
        "dedupe_key",
        "broadcast",
        "target_department_id",
        "target_staff_profile_id",
        "target_user_id",
        "department_id",
        "patient_id",
        "source_entity_id",
        "source_entity_type",
        "source_module",
        "category",
        "priority",
        "event_type",
    ):
        op.drop_index(op.f(f"ix_notifications_{column}"), table_name="notifications")
    op.drop_table("notifications")

