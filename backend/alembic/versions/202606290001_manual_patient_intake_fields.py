"""manual patient intake fields

Revision ID: 202606290001
Revises: 202606130034
Create Date: 2026-06-29
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Optional, Union

import sqlalchemy as sa
from alembic import op

revision: str = "202606290001"
down_revision: Optional[str] = "202606130034"
branch_labels: Optional[Union[str, Sequence[str]]] = None
depends_on: Optional[Union[str, Sequence[str]]] = None


def upgrade() -> None:
    op.add_column("patients", sa.Column("identity_number", sa.String(length=100), nullable=True))
    op.add_column("patients", sa.Column("organization", sa.String(length=255), nullable=True))
    op.add_column("patients", sa.Column("social_guarantee_number", sa.String(length=100), nullable=True))
    op.add_column("patients", sa.Column("archive_number", sa.String(length=100), nullable=True))
    op.add_column("patients", sa.Column("file_number", sa.String(length=100), nullable=True))
    op.add_column("patients", sa.Column("blood_group", sa.String(length=20), nullable=True))
    op.add_column("patients", sa.Column("workplace", sa.String(length=255), nullable=True))
    op.add_column("patients", sa.Column("priority_reason", sa.String(length=255), nullable=True))
    op.add_column("patients", sa.Column("preferred_language", sa.String(length=80), nullable=True))


def downgrade() -> None:
    op.drop_column("patients", "preferred_language")
    op.drop_column("patients", "priority_reason")
    op.drop_column("patients", "workplace")
    op.drop_column("patients", "blood_group")
    op.drop_column("patients", "file_number")
    op.drop_column("patients", "archive_number")
    op.drop_column("patients", "social_guarantee_number")
    op.drop_column("patients", "organization")
    op.drop_column("patients", "identity_number")
