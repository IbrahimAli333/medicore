"""operational healthcare core

Revision ID: 202605220002
Revises: 202605220001
Create Date: 2026-05-22
"""

from collections.abc import Sequence
from typing import Optional, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "202605220002"
down_revision: Optional[str] = "202605220001"
branch_labels: Optional[Union[str, Sequence[str]]] = None
depends_on: Optional[Union[str, Sequence[str]]] = None


def upgrade() -> None:
    op.create_table(
        "departments",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("name", sa.String(length=255), nullable=False),
        sa.Column("code", sa.String(length=50), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("is_active", sa.Boolean(), server_default=sa.true(), nullable=False),
        sa.Column("is_deleted", sa.Boolean(), server_default=sa.false(), nullable=False),
        sa.Column("created_by_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("updated_by_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("deleted_by_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["created_by_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["deleted_by_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["updated_by_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_departments_code"), "departments", ["code"], unique=True)
    op.create_index(op.f("ix_departments_created_by_id"), "departments", ["created_by_id"], unique=False)
    op.create_index(op.f("ix_departments_deleted_by_id"), "departments", ["deleted_by_id"], unique=False)
    op.create_index(op.f("ix_departments_is_active"), "departments", ["is_active"], unique=False)
    op.create_index(op.f("ix_departments_is_deleted"), "departments", ["is_deleted"], unique=False)
    op.create_index(op.f("ix_departments_name"), "departments", ["name"], unique=False)
    op.create_index(op.f("ix_departments_updated_by_id"), "departments", ["updated_by_id"], unique=False)

    op.create_table(
        "staff_profiles",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("department_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("specialization", sa.String(length=255), nullable=True),
        sa.Column("employee_id", sa.String(length=100), nullable=False),
        sa.Column("phone", sa.String(length=50), nullable=True),
        sa.Column("emergency_contact", sa.Text(), nullable=True),
        sa.Column("hire_date", sa.Date(), nullable=True),
        sa.Column("status", sa.String(length=50), server_default="active", nullable=False),
        sa.Column("created_by_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("updated_by_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["created_by_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["department_id"], ["departments.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["updated_by_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_staff_profiles_created_by_id"), "staff_profiles", ["created_by_id"], unique=False)
    op.create_index(op.f("ix_staff_profiles_department_id"), "staff_profiles", ["department_id"], unique=False)
    op.create_index(op.f("ix_staff_profiles_employee_id"), "staff_profiles", ["employee_id"], unique=True)
    op.create_index(op.f("ix_staff_profiles_specialization"), "staff_profiles", ["specialization"], unique=False)
    op.create_index(op.f("ix_staff_profiles_status"), "staff_profiles", ["status"], unique=False)
    op.create_index(op.f("ix_staff_profiles_updated_by_id"), "staff_profiles", ["updated_by_id"], unique=False)
    op.create_index(op.f("ix_staff_profiles_user_id"), "staff_profiles", ["user_id"], unique=True)
    op.create_index("ix_staff_profiles_department_status", "staff_profiles", ["department_id", "status"], unique=False)

    op.create_table(
        "visits",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("patient_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("attending_doctor_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("department_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("visit_type", sa.String(length=50), nullable=False),
        sa.Column("reason_for_visit", sa.Text(), nullable=False),
        sa.Column("status", sa.String(length=50), server_default="scheduled", nullable=False),
        sa.Column("admitted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("discharged_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("created_by_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("updated_by_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["attending_doctor_id"], ["users.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["created_by_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["department_id"], ["departments.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["patient_id"], ["patients.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["updated_by_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_visits_admitted_at"), "visits", ["admitted_at"], unique=False)
    op.create_index(op.f("ix_visits_attending_doctor_id"), "visits", ["attending_doctor_id"], unique=False)
    op.create_index(op.f("ix_visits_created_by_id"), "visits", ["created_by_id"], unique=False)
    op.create_index(op.f("ix_visits_department_id"), "visits", ["department_id"], unique=False)
    op.create_index(op.f("ix_visits_patient_id"), "visits", ["patient_id"], unique=False)
    op.create_index(op.f("ix_visits_status"), "visits", ["status"], unique=False)
    op.create_index(op.f("ix_visits_updated_by_id"), "visits", ["updated_by_id"], unique=False)
    op.create_index(op.f("ix_visits_visit_type"), "visits", ["visit_type"], unique=False)
    op.create_index("ix_visits_department_status", "visits", ["department_id", "status"], unique=False)
    op.create_index("ix_visits_doctor_status", "visits", ["attending_doctor_id", "status"], unique=False)
    op.create_index("ix_visits_patient_status", "visits", ["patient_id", "status"], unique=False)

    op.create_table(
        "appointments",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("patient_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("doctor_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("department_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("appointment_datetime", sa.DateTime(timezone=True), nullable=False),
        sa.Column("status", sa.String(length=50), server_default="scheduled", nullable=False),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("created_by_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("updated_by_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["created_by_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["department_id"], ["departments.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["doctor_id"], ["users.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["patient_id"], ["patients.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["updated_by_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_appointments_appointment_datetime"), "appointments", ["appointment_datetime"], unique=False)
    op.create_index(op.f("ix_appointments_created_by_id"), "appointments", ["created_by_id"], unique=False)
    op.create_index(op.f("ix_appointments_department_id"), "appointments", ["department_id"], unique=False)
    op.create_index(op.f("ix_appointments_doctor_id"), "appointments", ["doctor_id"], unique=False)
    op.create_index(op.f("ix_appointments_patient_id"), "appointments", ["patient_id"], unique=False)
    op.create_index(op.f("ix_appointments_status"), "appointments", ["status"], unique=False)
    op.create_index(op.f("ix_appointments_updated_by_id"), "appointments", ["updated_by_id"], unique=False)
    op.create_index("ix_appointments_department_datetime", "appointments", ["department_id", "appointment_datetime"], unique=False)
    op.create_index("ix_appointments_doctor_datetime", "appointments", ["doctor_id", "appointment_datetime"], unique=False)
    op.create_index("ix_appointments_patient_datetime", "appointments", ["patient_id", "appointment_datetime"], unique=False)
    op.create_index("ix_appointments_status_datetime", "appointments", ["status", "appointment_datetime"], unique=False)


def downgrade() -> None:
    op.drop_index("ix_appointments_status_datetime", table_name="appointments")
    op.drop_index("ix_appointments_patient_datetime", table_name="appointments")
    op.drop_index("ix_appointments_doctor_datetime", table_name="appointments")
    op.drop_index("ix_appointments_department_datetime", table_name="appointments")
    op.drop_index(op.f("ix_appointments_updated_by_id"), table_name="appointments")
    op.drop_index(op.f("ix_appointments_status"), table_name="appointments")
    op.drop_index(op.f("ix_appointments_patient_id"), table_name="appointments")
    op.drop_index(op.f("ix_appointments_doctor_id"), table_name="appointments")
    op.drop_index(op.f("ix_appointments_department_id"), table_name="appointments")
    op.drop_index(op.f("ix_appointments_created_by_id"), table_name="appointments")
    op.drop_index(op.f("ix_appointments_appointment_datetime"), table_name="appointments")
    op.drop_table("appointments")

    op.drop_index("ix_visits_patient_status", table_name="visits")
    op.drop_index("ix_visits_doctor_status", table_name="visits")
    op.drop_index("ix_visits_department_status", table_name="visits")
    op.drop_index(op.f("ix_visits_visit_type"), table_name="visits")
    op.drop_index(op.f("ix_visits_updated_by_id"), table_name="visits")
    op.drop_index(op.f("ix_visits_status"), table_name="visits")
    op.drop_index(op.f("ix_visits_patient_id"), table_name="visits")
    op.drop_index(op.f("ix_visits_department_id"), table_name="visits")
    op.drop_index(op.f("ix_visits_created_by_id"), table_name="visits")
    op.drop_index(op.f("ix_visits_attending_doctor_id"), table_name="visits")
    op.drop_index(op.f("ix_visits_admitted_at"), table_name="visits")
    op.drop_table("visits")

    op.drop_index("ix_staff_profiles_department_status", table_name="staff_profiles")
    op.drop_index(op.f("ix_staff_profiles_user_id"), table_name="staff_profiles")
    op.drop_index(op.f("ix_staff_profiles_updated_by_id"), table_name="staff_profiles")
    op.drop_index(op.f("ix_staff_profiles_status"), table_name="staff_profiles")
    op.drop_index(op.f("ix_staff_profiles_specialization"), table_name="staff_profiles")
    op.drop_index(op.f("ix_staff_profiles_employee_id"), table_name="staff_profiles")
    op.drop_index(op.f("ix_staff_profiles_department_id"), table_name="staff_profiles")
    op.drop_index(op.f("ix_staff_profiles_created_by_id"), table_name="staff_profiles")
    op.drop_table("staff_profiles")

    op.drop_index(op.f("ix_departments_updated_by_id"), table_name="departments")
    op.drop_index(op.f("ix_departments_name"), table_name="departments")
    op.drop_index(op.f("ix_departments_is_deleted"), table_name="departments")
    op.drop_index(op.f("ix_departments_is_active"), table_name="departments")
    op.drop_index(op.f("ix_departments_deleted_by_id"), table_name="departments")
    op.drop_index(op.f("ix_departments_created_by_id"), table_name="departments")
    op.drop_index(op.f("ix_departments_code"), table_name="departments")
    op.drop_table("departments")
