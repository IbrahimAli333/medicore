"""multi hospital tenancy

Revision ID: 202605270001
Revises: 202605250006
Create Date: 2026-05-27
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Optional, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "202605270001"
down_revision: Optional[str] = "202605250006"
branch_labels: Optional[Union[str, Sequence[str]]] = None
depends_on: Optional[Union[str, Sequence[str]]] = None

UUID_COL = postgresql.UUID(as_uuid=True)
DEFAULT_HOSPITAL_ID = "00000000-0000-0000-0000-000000000001"


def upgrade() -> None:
    op.create_table(
        "hospitals",
        sa.Column("id", UUID_COL, nullable=False),
        sa.Column("name", sa.String(length=255), nullable=False),
        sa.Column("short_name", sa.String(length=80), nullable=False),
        sa.Column("timezone", sa.String(length=80), nullable=False),
        sa.Column("country", sa.String(length=2), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_hospitals_is_active"), "hospitals", ["is_active"], unique=False)

    op.execute(
        sa.text(
            f"""
            insert into hospitals (id, name, short_name, timezone, country, is_active)
            values (
                '{DEFAULT_HOSPITAL_ID}'::uuid,
                'Default Hospital',
                'Default',
                'UTC',
                'US',
                true
            )
            on conflict (id) do nothing
            """
        )
    )

    op.create_table(
        "user_hospital_memberships",
        sa.Column("id", UUID_COL, nullable=False),
        sa.Column("user_id", UUID_COL, nullable=False),
        sa.Column("hospital_id", UUID_COL, nullable=False),
        sa.Column("is_default", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["hospital_id"], ["hospitals.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("user_id", "hospital_id", name="uq_user_hospital_membership_user_hospital"),
    )
    op.create_index(
        "ix_user_hospital_memberships_user_default",
        "user_hospital_memberships",
        ["user_id", "is_default"],
        unique=False,
    )
    op.create_index(op.f("ix_user_hospital_memberships_hospital_id"), "user_hospital_memberships", ["hospital_id"])
    op.create_index(op.f("ix_user_hospital_memberships_user_id"), "user_hospital_memberships", ["user_id"])
    op.execute(
        sa.text(
            f"""
            insert into user_hospital_memberships (id, user_id, hospital_id, is_default)
            select id, id, '{DEFAULT_HOSPITAL_ID}'::uuid, true
            from users
            on conflict (user_id, hospital_id) do nothing
            """
        )
    )

    op.add_column("patients", sa.Column("hospital_id", UUID_COL, nullable=True))
    op.execute(sa.text(f"update patients set hospital_id = '{DEFAULT_HOSPITAL_ID}'::uuid where hospital_id is null"))
    op.alter_column("patients", "hospital_id", nullable=False)
    op.create_foreign_key(
        "fk_patients_hospital_id_hospitals",
        "patients",
        "hospitals",
        ["hospital_id"],
        ["id"],
        ondelete="RESTRICT",
    )
    op.create_index(op.f("ix_patients_hospital_id"), "patients", ["hospital_id"], unique=False)

    op.drop_index(op.f("ix_patients_medical_record_number"), table_name="patients")
    op.create_index(op.f("ix_patients_medical_record_number"), "patients", ["medical_record_number"], unique=False)
    op.create_unique_constraint("uq_patients_hospital_mrn", "patients", ["hospital_id", "medical_record_number"])


def downgrade() -> None:
    op.drop_constraint("uq_patients_hospital_mrn", "patients", type_="unique")
    op.drop_index(op.f("ix_patients_medical_record_number"), table_name="patients")
    op.create_index(op.f("ix_patients_medical_record_number"), "patients", ["medical_record_number"], unique=True)
    op.drop_index(op.f("ix_patients_hospital_id"), table_name="patients")
    op.drop_constraint("fk_patients_hospital_id_hospitals", "patients", type_="foreignkey")
    op.drop_column("patients", "hospital_id")

    op.drop_index(op.f("ix_user_hospital_memberships_user_id"), table_name="user_hospital_memberships")
    op.drop_index(op.f("ix_user_hospital_memberships_hospital_id"), table_name="user_hospital_memberships")
    op.drop_index("ix_user_hospital_memberships_user_default", table_name="user_hospital_memberships")
    op.drop_table("user_hospital_memberships")

    op.drop_index(op.f("ix_hospitals_is_active"), table_name="hospitals")
    op.drop_table("hospitals")
