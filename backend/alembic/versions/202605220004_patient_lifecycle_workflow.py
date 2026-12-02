"""patient lifecycle workflow

Revision ID: 202605220004
Revises: 202605220003
Create Date: 2026-05-22
"""

from collections.abc import Sequence
from typing import Optional, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "202605220004"
down_revision: Optional[str] = "202605220003"
branch_labels: Optional[Union[str, Sequence[str]]] = None
depends_on: Optional[Union[str, Sequence[str]]] = None


def upgrade() -> None:
    op.add_column("patients", sa.Column("middle_name", sa.String(length=100), nullable=True))
    op.add_column("patients", sa.Column("address_line1", sa.String(length=120), nullable=True))
    op.add_column("patients", sa.Column("address_line2", sa.String(length=120), nullable=True))
    op.add_column("patients", sa.Column("city", sa.String(length=80), nullable=True))
    op.add_column("patients", sa.Column("state", sa.String(length=40), nullable=True))
    op.add_column("patients", sa.Column("postal_code", sa.String(length=20), nullable=True))
    op.add_column("patients", sa.Column("country", sa.String(length=80), nullable=True))
    op.add_column("patients", sa.Column("emergency_contact_name", sa.String(length=120), nullable=True))
    op.add_column("patients", sa.Column("emergency_contact_relationship", sa.String(length=60), nullable=True))
    op.add_column("patients", sa.Column("emergency_contact_phone", sa.String(length=50), nullable=True))
    op.add_column("patients", sa.Column("insurance_provider_name", sa.String(length=255), nullable=True))
    op.add_column("patients", sa.Column("updated_by_id", postgresql.UUID(as_uuid=True), nullable=True))
    op.add_column("patients", sa.Column("deleted_by_id", postgresql.UUID(as_uuid=True), nullable=True))
    op.add_column("patients", sa.Column("status", sa.String(length=50), server_default="active", nullable=False))
    op.add_column("patients", sa.Column("is_deleted", sa.Boolean(), server_default=sa.false(), nullable=False))
    op.add_column("patients", sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column("patients", sa.Column("allergies", sa.Text(), nullable=True))
    op.add_column("patients", sa.Column("notes", sa.Text(), nullable=True))
    op.create_foreign_key("fk_patients_updated_by_id_users", "patients", "users", ["updated_by_id"], ["id"], ondelete="SET NULL")
    op.create_foreign_key("fk_patients_deleted_by_id_users", "patients", "users", ["deleted_by_id"], ["id"], ondelete="SET NULL")
    op.create_index(op.f("ix_patients_updated_by_id"), "patients", ["updated_by_id"], unique=False)
    op.create_index(op.f("ix_patients_deleted_by_id"), "patients", ["deleted_by_id"], unique=False)
    op.create_index(op.f("ix_patients_status"), "patients", ["status"], unique=False)
    op.create_index(op.f("ix_patients_is_deleted"), "patients", ["is_deleted"], unique=False)

    op.add_column("visits", sa.Column("appointment_id", postgresql.UUID(as_uuid=True), nullable=True))
    op.add_column("visits", sa.Column("assigned_nurse_id", postgresql.UUID(as_uuid=True), nullable=True))
    op.create_foreign_key("fk_visits_appointment_id_appointments", "visits", "appointments", ["appointment_id"], ["id"], ondelete="SET NULL")
    op.create_foreign_key("fk_visits_assigned_nurse_id_users", "visits", "users", ["assigned_nurse_id"], ["id"], ondelete="SET NULL")
    op.create_index(op.f("ix_visits_appointment_id"), "visits", ["appointment_id"], unique=False)
    op.create_index(op.f("ix_visits_assigned_nurse_id"), "visits", ["assigned_nurse_id"], unique=False)


def downgrade() -> None:
    op.drop_index(op.f("ix_visits_assigned_nurse_id"), table_name="visits")
    op.drop_index(op.f("ix_visits_appointment_id"), table_name="visits")
    op.drop_constraint("fk_visits_assigned_nurse_id_users", "visits", type_="foreignkey")
    op.drop_constraint("fk_visits_appointment_id_appointments", "visits", type_="foreignkey")
    op.drop_column("visits", "assigned_nurse_id")
    op.drop_column("visits", "appointment_id")

    op.drop_index(op.f("ix_patients_is_deleted"), table_name="patients")
    op.drop_index(op.f("ix_patients_status"), table_name="patients")
    op.drop_index(op.f("ix_patients_deleted_by_id"), table_name="patients")
    op.drop_index(op.f("ix_patients_updated_by_id"), table_name="patients")
    op.drop_constraint("fk_patients_deleted_by_id_users", "patients", type_="foreignkey")
    op.drop_constraint("fk_patients_updated_by_id_users", "patients", type_="foreignkey")
    op.drop_column("patients", "notes")
    op.drop_column("patients", "allergies")
    op.drop_column("patients", "deleted_at")
    op.drop_column("patients", "is_deleted")
    op.drop_column("patients", "status")
    op.drop_column("patients", "deleted_by_id")
    op.drop_column("patients", "updated_by_id")
    op.drop_column("patients", "insurance_provider_name")
    op.drop_column("patients", "emergency_contact_phone")
    op.drop_column("patients", "emergency_contact_relationship")
    op.drop_column("patients", "emergency_contact_name")
    op.drop_column("patients", "country")
    op.drop_column("patients", "postal_code")
    op.drop_column("patients", "state")
    op.drop_column("patients", "city")
    op.drop_column("patients", "address_line2")
    op.drop_column("patients", "address_line1")
    op.drop_column("patients", "middle_name")
