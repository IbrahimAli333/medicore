"""persist visit triage and service data

Revision ID: 202605270007
Revises: 202605270006
Create Date: 2026-05-27
"""

from collections.abc import Sequence
from typing import Optional, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "202605270007"
down_revision: Optional[str] = "202605270006"
branch_labels: Optional[Union[str, Sequence[str]]] = None
depends_on: Optional[Union[str, Sequence[str]]] = None


def upgrade() -> None:
    op.alter_column("visits", "attending_doctor_id", existing_type=postgresql.UUID(as_uuid=True), nullable=True)
    op.add_column(
        "visits",
        sa.Column("service_type", sa.String(length=50), server_default="consultation", nullable=False),
    )
    op.add_column("visits", sa.Column("acuity", sa.Integer(), nullable=True))
    op.add_column("visits", sa.Column("triaged_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column("visits", sa.Column("seen_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column("visits", sa.Column("vitals_captured_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column("visits", sa.Column("temperature_c", sa.Float(), nullable=True))
    op.add_column("visits", sa.Column("heart_rate", sa.Integer(), nullable=True))
    op.add_column("visits", sa.Column("systolic_bp", sa.Integer(), nullable=True))
    op.add_column("visits", sa.Column("diastolic_bp", sa.Integer(), nullable=True))
    op.add_column("visits", sa.Column("spo2", sa.Integer(), nullable=True))
    op.add_column("visits", sa.Column("respiratory_rate", sa.Integer(), nullable=True))
    op.add_column("visits", sa.Column("pain_score", sa.Integer(), nullable=True))

    op.create_index(op.f("ix_visits_service_type"), "visits", ["service_type"], unique=False)
    op.create_index(op.f("ix_visits_acuity"), "visits", ["acuity"], unique=False)
    op.create_index(op.f("ix_visits_triaged_at"), "visits", ["triaged_at"], unique=False)
    op.create_index(op.f("ix_visits_seen_at"), "visits", ["seen_at"], unique=False)
    op.create_index("ix_visits_service_status", "visits", ["service_type", "status"], unique=False)
    op.create_index("ix_visits_acuity_arrived", "visits", ["acuity", "admitted_at"], unique=False)


def downgrade() -> None:
    op.drop_index("ix_visits_acuity_arrived", table_name="visits")
    op.drop_index("ix_visits_service_status", table_name="visits")
    op.drop_index(op.f("ix_visits_seen_at"), table_name="visits")
    op.drop_index(op.f("ix_visits_triaged_at"), table_name="visits")
    op.drop_index(op.f("ix_visits_acuity"), table_name="visits")
    op.drop_index(op.f("ix_visits_service_type"), table_name="visits")

    op.drop_column("visits", "pain_score")
    op.drop_column("visits", "respiratory_rate")
    op.drop_column("visits", "spo2")
    op.drop_column("visits", "diastolic_bp")
    op.drop_column("visits", "systolic_bp")
    op.drop_column("visits", "heart_rate")
    op.drop_column("visits", "temperature_c")
    op.drop_column("visits", "vitals_captured_at")
    op.drop_column("visits", "seen_at")
    op.drop_column("visits", "triaged_at")
    op.drop_column("visits", "acuity")
    op.drop_column("visits", "service_type")
    op.alter_column("visits", "attending_doctor_id", existing_type=postgresql.UUID(as_uuid=True), nullable=False)
