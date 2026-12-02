"""scoped access staff assignments

Revision ID: 202605240001
Revises: 202605230005
Create Date: 2026-05-24 00:00:00.000000
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "202605240001"
down_revision: Union[str, None] = "202605230005"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.get_context().autocommit_block():
        op.execute("ALTER TYPE user_role ADD VALUE IF NOT EXISTS 'radiologist'")

    op.add_column("staff_profiles", sa.Column("title", sa.String(length=120), nullable=True))
    op.add_column(
        "staff_profiles",
        sa.Column("is_active", sa.Boolean(), server_default=sa.text("true"), nullable=False),
    )
    op.create_index(op.f("ix_staff_profiles_title"), "staff_profiles", ["title"], unique=False)
    op.create_index(op.f("ix_staff_profiles_is_active"), "staff_profiles", ["is_active"], unique=False)
    op.execute("UPDATE staff_profiles SET is_active = (status = 'active')")

    op.create_table(
        "staff_module_assignments",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("staff_profile_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("module_key", sa.String(length=80), nullable=False),
        sa.Column("is_active", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        sa.Column("assigned_by_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["assigned_by_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["staff_profile_id"], ["staff_profiles.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("staff_profile_id", "module_key", name="uq_staff_module_assignment"),
    )
    op.create_index(op.f("ix_staff_module_assignments_assigned_by_id"), "staff_module_assignments", ["assigned_by_id"], unique=False)
    op.create_index(op.f("ix_staff_module_assignments_is_active"), "staff_module_assignments", ["is_active"], unique=False)
    op.create_index(op.f("ix_staff_module_assignments_module_key"), "staff_module_assignments", ["module_key"], unique=False)
    op.create_index(op.f("ix_staff_module_assignments_staff_profile_id"), "staff_module_assignments", ["staff_profile_id"], unique=False)
    op.create_index(
        "ix_staff_module_assignments_module_active",
        "staff_module_assignments",
        ["module_key", "is_active"],
        unique=False,
    )

    op.create_table(
        "staff_patient_assignments",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("staff_profile_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("patient_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("relationship_type", sa.String(length=80), server_default="care_team", nullable=False),
        sa.Column("is_active", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        sa.Column("starts_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("ends_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_by_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("updated_by_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["created_by_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["patient_id"], ["patients.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["staff_profile_id"], ["staff_profiles.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["updated_by_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("staff_profile_id", "patient_id", "relationship_type", name="uq_staff_patient_assignment"),
    )
    op.create_index(op.f("ix_staff_patient_assignments_created_by_id"), "staff_patient_assignments", ["created_by_id"], unique=False)
    op.create_index(op.f("ix_staff_patient_assignments_ends_at"), "staff_patient_assignments", ["ends_at"], unique=False)
    op.create_index(op.f("ix_staff_patient_assignments_is_active"), "staff_patient_assignments", ["is_active"], unique=False)
    op.create_index(op.f("ix_staff_patient_assignments_patient_id"), "staff_patient_assignments", ["patient_id"], unique=False)
    op.create_index(op.f("ix_staff_patient_assignments_relationship_type"), "staff_patient_assignments", ["relationship_type"], unique=False)
    op.create_index(op.f("ix_staff_patient_assignments_staff_profile_id"), "staff_patient_assignments", ["staff_profile_id"], unique=False)
    op.create_index(op.f("ix_staff_patient_assignments_starts_at"), "staff_patient_assignments", ["starts_at"], unique=False)
    op.create_index(op.f("ix_staff_patient_assignments_updated_by_id"), "staff_patient_assignments", ["updated_by_id"], unique=False)
    op.create_index(
        "ix_staff_patient_assignments_patient_active",
        "staff_patient_assignments",
        ["patient_id", "is_active"],
        unique=False,
    )
    op.create_index(
        "ix_staff_patient_assignments_staff_active",
        "staff_patient_assignments",
        ["staff_profile_id", "is_active"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index("ix_staff_patient_assignments_staff_active", table_name="staff_patient_assignments")
    op.drop_index("ix_staff_patient_assignments_patient_active", table_name="staff_patient_assignments")
    op.drop_index(op.f("ix_staff_patient_assignments_updated_by_id"), table_name="staff_patient_assignments")
    op.drop_index(op.f("ix_staff_patient_assignments_starts_at"), table_name="staff_patient_assignments")
    op.drop_index(op.f("ix_staff_patient_assignments_staff_profile_id"), table_name="staff_patient_assignments")
    op.drop_index(op.f("ix_staff_patient_assignments_relationship_type"), table_name="staff_patient_assignments")
    op.drop_index(op.f("ix_staff_patient_assignments_patient_id"), table_name="staff_patient_assignments")
    op.drop_index(op.f("ix_staff_patient_assignments_is_active"), table_name="staff_patient_assignments")
    op.drop_index(op.f("ix_staff_patient_assignments_ends_at"), table_name="staff_patient_assignments")
    op.drop_index(op.f("ix_staff_patient_assignments_created_by_id"), table_name="staff_patient_assignments")
    op.drop_table("staff_patient_assignments")
    op.drop_index("ix_staff_module_assignments_module_active", table_name="staff_module_assignments")
    op.drop_index(op.f("ix_staff_module_assignments_staff_profile_id"), table_name="staff_module_assignments")
    op.drop_index(op.f("ix_staff_module_assignments_module_key"), table_name="staff_module_assignments")
    op.drop_index(op.f("ix_staff_module_assignments_is_active"), table_name="staff_module_assignments")
    op.drop_index(op.f("ix_staff_module_assignments_assigned_by_id"), table_name="staff_module_assignments")
    op.drop_table("staff_module_assignments")
    op.drop_index(op.f("ix_staff_profiles_is_active"), table_name="staff_profiles")
    op.drop_index(op.f("ix_staff_profiles_title"), table_name="staff_profiles")
    op.drop_column("staff_profiles", "is_active")
    op.drop_column("staff_profiles", "title")
