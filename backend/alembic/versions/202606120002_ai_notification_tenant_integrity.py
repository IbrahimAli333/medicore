"""AI and notification tenant integrity

Revision ID: 202606120002
Revises: 202606120001
Create Date: 2026-06-12
"""

from __future__ import annotations

from collections.abc import Sequence
from hashlib import sha1
from typing import Optional, Union

from alembic import op

revision: str = "202606120002"
down_revision: Optional[str] = "202606120001"
branch_labels: Optional[Union[str, Sequence[str]]] = None
depends_on: Optional[Union[str, Sequence[str]]] = None

AI_TENANT_IDENTITY_TABLES: tuple[str, ...] = (
    "ai_assistant_sessions",
    "ai_assistant_messages",
    "ai_suggestions",
    "ai_audit_events",
)

AI_TENANT_FKS: tuple[tuple[str, str, str], ...] = (
    ("ai_assistant_sessions", "patient_id", "patients"),
    ("ai_assistant_messages", "session_id", "ai_assistant_sessions"),
    ("ai_suggestions", "session_id", "ai_assistant_sessions"),
    ("ai_suggestions", "message_id", "ai_assistant_messages"),
    ("ai_suggestions", "patient_id", "patients"),
    ("ai_audit_events", "session_id", "ai_assistant_sessions"),
    ("ai_audit_events", "suggestion_id", "ai_suggestions"),
    ("ai_audit_events", "patient_id", "patients"),
)

USER_MEMBERSHIP_FKS: tuple[tuple[str, str], ...] = (
    ("ai_assistant_sessions", "requesting_user_id"),
    ("ai_suggestions", "requesting_user_id"),
    ("ai_suggestions", "accepted_by_id"),
    ("ai_suggestions", "rejected_by_id"),
    ("ai_audit_events", "actor_id"),
    ("notifications", "target_user_id"),
    ("notifications", "created_by_id"),
)


def _fk_name(table_name: str, column_name: str) -> str:
    base = f"fk_tenant_{table_name}_{column_name}"
    if len(base) <= 60:
        return base
    digest = sha1(base.encode("utf-8")).hexdigest()[:8]
    return f"fk_tenant_{table_name[:24]}_{column_name[:18]}_{digest}"


def _tenant_identity_name(table_name: str) -> str:
    return f"uq_{table_name}_hospital_identity"


def upgrade() -> None:
    for table_name in AI_TENANT_IDENTITY_TABLES:
        op.create_unique_constraint(_tenant_identity_name(table_name), table_name, ["hospital_id", "id"])

    for child_table, child_column, parent_table in AI_TENANT_FKS:
        op.create_foreign_key(
            _fk_name(child_table, child_column),
            child_table,
            parent_table,
            ["hospital_id", child_column],
            ["hospital_id", "id"],
        )

    for child_table, child_column in USER_MEMBERSHIP_FKS:
        op.create_foreign_key(
            _fk_name(child_table, child_column),
            child_table,
            "user_hospital_memberships",
            ["hospital_id", child_column],
            ["hospital_id", "user_id"],
        )


def downgrade() -> None:
    for child_table, child_column in reversed(USER_MEMBERSHIP_FKS):
        op.drop_constraint(_fk_name(child_table, child_column), child_table, type_="foreignkey")

    for child_table, child_column, _parent_table in reversed(AI_TENANT_FKS):
        op.drop_constraint(_fk_name(child_table, child_column), child_table, type_="foreignkey")

    for table_name in reversed(AI_TENANT_IDENTITY_TABLES):
        op.drop_constraint(_tenant_identity_name(table_name), table_name, type_="unique")
