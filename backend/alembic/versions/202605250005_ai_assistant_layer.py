"""ai assistant layer

Revision ID: 202605250005
Revises: 202605250004
Create Date: 2026-05-25
"""

from __future__ import annotations

import uuid
from collections.abc import Sequence
from typing import Optional, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "202605250005"
down_revision: Optional[str] = "202605250004"
branch_labels: Optional[Union[str, Sequence[str]]] = None
depends_on: Optional[Union[str, Sequence[str]]] = None

UUID_COL = postgresql.UUID(as_uuid=True)
JSONB = postgresql.JSONB(astext_type=sa.Text())


def _timestamps() -> list[sa.Column]:
    return [
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
    ]


def _index_columns(table: str, columns: tuple[str, ...]) -> None:
    for column in columns:
        op.create_index(op.f(f"ix_{table}_{column}"), table, [column])


def upgrade() -> None:
    op.create_table(
        "ai_assistant_sessions",
        sa.Column("id", UUID_COL, primary_key=True, default=uuid.uuid4),
        sa.Column("requesting_user_id", UUID_COL, nullable=False),
        sa.Column("patient_id", UUID_COL, nullable=True),
        sa.Column("module_context", sa.String(length=80), nullable=False, server_default="clinical"),
        sa.Column("title", sa.String(length=255), nullable=True),
        sa.Column("status", sa.String(length=40), nullable=False, server_default="active"),
        sa.Column("safety_scope_json", JSONB, nullable=True),
        *_timestamps(),
        sa.ForeignKeyConstraint(["patient_id"], ["patients.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["requesting_user_id"], ["users.id"], ondelete="CASCADE"),
    )
    op.create_index("ix_ai_sessions_user_created", "ai_assistant_sessions", ["requesting_user_id", "created_at"])
    op.create_index("ix_ai_sessions_patient_module", "ai_assistant_sessions", ["patient_id", "module_context"])
    op.create_index("ix_ai_sessions_status_updated", "ai_assistant_sessions", ["status", "updated_at"])
    _index_columns("ai_assistant_sessions", ("requesting_user_id", "patient_id", "module_context", "status"))

    op.create_table(
        "ai_assistant_messages",
        sa.Column("id", UUID_COL, primary_key=True, default=uuid.uuid4),
        sa.Column("session_id", UUID_COL, nullable=False),
        sa.Column("sender", sa.String(length=40), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("is_ai_generated", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("metadata_json", JSONB, nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["session_id"], ["ai_assistant_sessions.id"], ondelete="CASCADE"),
    )
    op.create_index("ix_ai_messages_session_created", "ai_assistant_messages", ["session_id", "created_at"])
    op.create_index("ix_ai_messages_sender_created", "ai_assistant_messages", ["sender", "created_at"])
    _index_columns("ai_assistant_messages", ("session_id", "sender", "is_ai_generated"))

    op.create_table(
        "ai_suggestions",
        sa.Column("id", UUID_COL, primary_key=True, default=uuid.uuid4),
        sa.Column("session_id", UUID_COL, nullable=True),
        sa.Column("message_id", UUID_COL, nullable=True),
        sa.Column("requesting_user_id", UUID_COL, nullable=False),
        sa.Column("patient_id", UUID_COL, nullable=True),
        sa.Column("module_context", sa.String(length=80), nullable=False),
        sa.Column("suggestion_type", sa.String(length=80), nullable=False),
        sa.Column("title", sa.String(length=255), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("status", sa.String(length=40), nullable=False, server_default="pending"),
        sa.Column("accepted_by_id", UUID_COL, nullable=True),
        sa.Column("accepted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("rejected_by_id", UUID_COL, nullable=True),
        sa.Column("rejected_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("review_note", sa.Text(), nullable=True),
        sa.Column("safety_flags_json", JSONB, nullable=True),
        sa.Column("source_context_json", JSONB, nullable=True),
        *_timestamps(),
        sa.ForeignKeyConstraint(["accepted_by_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["message_id"], ["ai_assistant_messages.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["patient_id"], ["patients.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["rejected_by_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["requesting_user_id"], ["users.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["session_id"], ["ai_assistant_sessions.id"], ondelete="SET NULL"),
    )
    op.create_index("ix_ai_suggestions_user_status", "ai_suggestions", ["requesting_user_id", "status"])
    op.create_index("ix_ai_suggestions_patient_type", "ai_suggestions", ["patient_id", "suggestion_type"])
    op.create_index("ix_ai_suggestions_module_status", "ai_suggestions", ["module_context", "status"])
    op.create_index("ix_ai_suggestions_created", "ai_suggestions", ["created_at"])
    _index_columns(
        "ai_suggestions",
        (
            "session_id",
            "message_id",
            "requesting_user_id",
            "patient_id",
            "module_context",
            "suggestion_type",
            "status",
            "accepted_by_id",
            "accepted_at",
            "rejected_by_id",
            "rejected_at",
        ),
    )

    op.create_table(
        "ai_audit_events",
        sa.Column("id", UUID_COL, primary_key=True, default=uuid.uuid4),
        sa.Column("actor_id", UUID_COL, nullable=True),
        sa.Column("session_id", UUID_COL, nullable=True),
        sa.Column("suggestion_id", UUID_COL, nullable=True),
        sa.Column("patient_id", UUID_COL, nullable=True),
        sa.Column("module_context", sa.String(length=80), nullable=False),
        sa.Column("action", sa.String(length=100), nullable=False),
        sa.Column("details_json", JSONB, nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["actor_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["patient_id"], ["patients.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["session_id"], ["ai_assistant_sessions.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["suggestion_id"], ["ai_suggestions.id"], ondelete="SET NULL"),
    )
    op.create_index("ix_ai_audit_events_action_created", "ai_audit_events", ["action", "created_at"])
    op.create_index("ix_ai_audit_events_actor_created", "ai_audit_events", ["actor_id", "created_at"])
    op.create_index("ix_ai_audit_events_session_created", "ai_audit_events", ["session_id", "created_at"])
    op.create_index("ix_ai_audit_events_suggestion_created", "ai_audit_events", ["suggestion_id", "created_at"])
    op.create_index("ix_ai_audit_events_patient_created", "ai_audit_events", ["patient_id", "created_at"])
    _index_columns("ai_audit_events", ("actor_id", "session_id", "suggestion_id", "patient_id", "module_context", "action"))

    op.execute(
        """
        INSERT INTO staff_module_assignments (id, staff_profile_id, module_key, is_active, created_at, updated_at)
        SELECT gen_random_uuid(), sp.id, 'ai', TRUE, now(), now()
        FROM staff_profiles sp
        JOIN users u ON u.id = sp.user_id
        WHERE sp.is_active IS TRUE
          AND sp.status = 'active'
          AND u.role IN (
            'doctor',
            'nurse',
            'finance_staff',
            'billing_officer',
            'insurance_officer',
            'inventory_manager',
            'department_manager'
          )
          AND NOT EXISTS (
            SELECT 1
            FROM staff_module_assignments sma
            WHERE sma.staff_profile_id = sp.id
              AND sma.module_key = 'ai'
          )
        """
    )


def downgrade() -> None:
    op.execute("DELETE FROM staff_module_assignments WHERE module_key = 'ai'")
    op.drop_table("ai_audit_events")
    op.drop_table("ai_suggestions")
    op.drop_table("ai_assistant_messages")
    op.drop_table("ai_assistant_sessions")
