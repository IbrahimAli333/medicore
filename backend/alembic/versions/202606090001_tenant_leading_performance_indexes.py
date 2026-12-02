"""tenant-leading performance indexes

Revision ID: 202606090001
Revises: 202605310001
Create Date: 2026-06-09
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Optional, Union

from alembic import op

revision: str = "202606090001"
down_revision: Optional[str] = "202605310001"
branch_labels: Optional[Union[str, Sequence[str]]] = None
depends_on: Optional[Union[str, Sequence[str]]] = None

TENANT_LEADING_INDEXES: tuple[tuple[str, str, tuple[str, ...]], ...] = (
    (
        "patients",
        "ix_patients_hospital_deleted_created",
        ("hospital_id", "is_deleted", "created_at"),
    ),
    (
        "patients",
        "ix_patients_hospital_deleted_status_created",
        ("hospital_id", "is_deleted", "status", "created_at"),
    ),
    ("appointments", "ix_appointments_hospital_datetime", ("hospital_id", "appointment_datetime")),
    (
        "appointments",
        "ix_appointments_hospital_doctor_datetime",
        ("hospital_id", "doctor_id", "appointment_datetime"),
    ),
    (
        "appointments",
        "ix_appointments_hospital_status_datetime",
        ("hospital_id", "status", "appointment_datetime"),
    ),
    ("visits", "ix_visits_hospital_admitted_created", ("hospital_id", "admitted_at", "created_at")),
    (
        "visits",
        "ix_visits_hospital_status_admitted_created",
        ("hospital_id", "status", "admitted_at", "created_at"),
    ),
    ("visits", "ix_visits_hospital_patient_admitted", ("hospital_id", "patient_id", "admitted_at")),
    (
        "visits",
        "ix_visits_hospital_doctor_status_admitted",
        ("hospital_id", "attending_doctor_id", "status", "admitted_at"),
    ),
    (
        "visits",
        "ix_visits_hospital_department_status_admitted",
        ("hospital_id", "department_id", "status", "admitted_at"),
    ),
    ("billing_invoices", "ix_billing_invoices_hospital_created", ("hospital_id", "created_at")),
    (
        "billing_invoices",
        "ix_billing_invoices_hospital_status_created",
        ("hospital_id", "status", "created_at"),
    ),
    (
        "billing_invoices",
        "ix_billing_invoices_hospital_patient_created",
        ("hospital_id", "patient_id", "created_at"),
    ),
    (
        "patient_insurance_policies",
        "ix_patient_insurance_policies_hospital_status_created",
        ("hospital_id", "status", "created_at"),
    ),
    (
        "patient_insurance_policies",
        "ix_patient_insurance_policies_hospital_patient_created",
        ("hospital_id", "patient_id", "created_at"),
    ),
    (
        "insurance_authorizations",
        "ix_insurance_authorizations_hospital_status_created",
        ("hospital_id", "status", "created_at"),
    ),
    (
        "insurance_authorizations",
        "ix_insurance_authorizations_hospital_patient_created",
        ("hospital_id", "patient_id", "created_at"),
    ),
    (
        "insurance_claims",
        "ix_insurance_claims_hospital_status_created",
        ("hospital_id", "status", "created_at"),
    ),
    (
        "insurance_claims",
        "ix_insurance_claims_hospital_patient_created",
        ("hospital_id", "patient_id", "created_at"),
    ),
    ("audit_logs", "ix_audit_logs_hospital_created", ("hospital_id", "created_at")),
    (
        "audit_logs",
        "ix_audit_logs_hospital_entity_created",
        ("hospital_id", "entity_type", "entity_id", "created_at"),
    ),
    (
        "billing_audit_events",
        "ix_billing_audit_events_hospital_created",
        ("hospital_id", "created_at"),
    ),
    (
        "billing_audit_events",
        "ix_billing_audit_events_hospital_entity_created",
        ("hospital_id", "entity_type", "entity_id", "created_at"),
    ),
    (
        "insurance_audit_events",
        "ix_insurance_audit_events_hospital_created",
        ("hospital_id", "created_at"),
    ),
    (
        "insurance_audit_events",
        "ix_insurance_audit_events_hospital_entity_created",
        ("hospital_id", "entity_type", "entity_id", "created_at"),
    ),
    (
        "notifications",
        "ix_notifications_hospital_target_user_created",
        ("hospital_id", "target_user_id", "created_at"),
    ),
    (
        "activity_events",
        "ix_activity_events_hospital_module_created",
        ("hospital_id", "source_module", "created_at"),
    ),
    (
        "activity_events",
        "ix_activity_events_hospital_entity_created",
        ("hospital_id", "source_entity_type", "source_entity_id", "created_at"),
    ),
    (
        "notification_outbox",
        "ix_notification_outbox_hospital_status_next_attempt_created",
        ("hospital_id", "status", "next_attempt_at", "created_at"),
    ),
)


def upgrade() -> None:
    for table_name, index_name, columns in TENANT_LEADING_INDEXES:
        op.create_index(index_name, table_name, list(columns), unique=False)


def downgrade() -> None:
    for table_name, index_name, _columns in reversed(TENANT_LEADING_INDEXES):
        op.drop_index(index_name, table_name=table_name)
