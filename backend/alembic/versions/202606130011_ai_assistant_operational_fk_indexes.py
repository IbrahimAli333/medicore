"""ai assistant operational foreign key indexes

Revision ID: 202606130011
Revises: 202606130010
Create Date: 2026-06-13

Production note: for large production tables, create the equivalent indexes
with CREATE INDEX CONCURRENTLY or the online index playbook before relying on
this transactional Alembic migration during a release window.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Optional, Union

from alembic import op

revision: str = "202606130011"
down_revision: Optional[str] = "202606130010"
branch_labels: Optional[Union[str, Sequence[str]]] = None
depends_on: Optional[Union[str, Sequence[str]]] = None

AI_ASSISTANT_OPERATIONAL_FK_INDEXES: tuple[tuple[str, str, tuple[str, ...]], ...] = (
    (
        "ai_assistant_sessions",
        "ix_ai_assistant_sessions_hospital_patient_id",
        ("hospital_id", "patient_id"),
    ),
    (
        "ai_assistant_sessions",
        "ix_ai_assistant_sessions_hospital_requesting_user_id",
        ("hospital_id", "requesting_user_id"),
    ),
    (
        "ai_assistant_messages",
        "ix_ai_assistant_messages_hospital_session_id",
        ("hospital_id", "session_id"),
    ),
    (
        "ai_suggestions",
        "ix_ai_suggestions_hospital_accepted_by_id",
        ("hospital_id", "accepted_by_id"),
    ),
    (
        "ai_suggestions",
        "ix_ai_suggestions_hospital_message_id",
        ("hospital_id", "message_id"),
    ),
    (
        "ai_suggestions",
        "ix_ai_suggestions_hospital_patient_id",
        ("hospital_id", "patient_id"),
    ),
    (
        "ai_suggestions",
        "ix_ai_suggestions_hospital_rejected_by_id",
        ("hospital_id", "rejected_by_id"),
    ),
    (
        "ai_suggestions",
        "ix_ai_suggestions_hospital_requesting_user_id",
        ("hospital_id", "requesting_user_id"),
    ),
    (
        "ai_suggestions",
        "ix_ai_suggestions_hospital_session_id",
        ("hospital_id", "session_id"),
    ),
)


def upgrade() -> None:
    for table_name, index_name, columns in AI_ASSISTANT_OPERATIONAL_FK_INDEXES:
        op.create_index(index_name, table_name, list(columns), unique=False)


def downgrade() -> None:
    for table_name, index_name, _columns in reversed(AI_ASSISTANT_OPERATIONAL_FK_INDEXES):
        op.drop_index(index_name, table_name=table_name)
