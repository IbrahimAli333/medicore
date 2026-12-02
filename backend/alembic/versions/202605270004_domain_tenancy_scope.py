"""domain tenancy scope

Revision ID: 202605270004
Revises: 202605270003
Create Date: 2026-05-27
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Optional, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "202605270004"
down_revision: Optional[str] = "202605270003"
branch_labels: Optional[Union[str, Sequence[str]]] = None
depends_on: Optional[Union[str, Sequence[str]]] = None

UUID_COL = postgresql.UUID(as_uuid=True)
DEFAULT_HOSPITAL_ID = "00000000-0000-0000-0000-000000000001"

TENANT_TABLES: tuple[str, ...] = (
    "insurance_companies",
    "departments",
    "appointments",
    "visits",
    "staff_profiles",
    "staff_module_assignments",
    "staff_patient_assignments",
    "inpatient_wards",
    "inpatient_rooms",
    "inpatient_beds",
    "inpatient_admissions",
    "inpatient_bed_assignments",
    "inpatient_movements",
    "inpatient_care_team_assignments",
    "inpatient_transfer_requests",
    "inpatient_tasks",
    "inpatient_vital_signs",
    "inpatient_supply_usages",
    "inpatient_audit_events",
    "ed_acuity_levels",
    "ed_rooms",
    "ed_encounters",
    "ed_room_assignments",
    "ed_supply_usages",
    "ed_escalation_events",
    "ed_audit_events",
    "or_rooms",
    "surgical_cases",
    "surgical_checklists",
    "surgical_supply_usages",
    "anesthesia_events",
    "surgical_complications",
    "surgery_audit_events",
    "billing_invoices",
    "billing_line_items",
    "billing_payments",
    "billing_audit_events",
    "insurance_providers",
    "patient_insurance_policies",
    "insurance_authorizations",
    "insurance_claims",
    "insurance_audit_events",
    "lab_test_catalog",
    "lab_orders",
    "lab_order_tests",
    "lab_specimens",
    "lab_results",
    "lab_critical_acknowledgements",
    "lab_audit_events",
    "imaging_modality_catalog",
    "imaging_orders",
    "imaging_reports",
    "imaging_critical_findings",
    "imaging_audit_events",
    "pharmacy_medication_catalog",
    "pharmacy_medication_orders",
    "pharmacy_medication_warnings",
    "pharmacy_medication_dispenses",
    "pharmacy_medication_administrations",
    "pharmacy_audit_events",
    "inventory_categories",
    "inventory_units",
    "inventory_vendors",
    "inventory_items",
    "inventory_stock_locations",
    "inventory_stock_lots",
    "inventory_stock_movements",
    "inventory_stock_transfers",
    "inventory_purchase_orders",
    "inventory_purchase_order_lines",
    "inventory_audit_events",
    "clinical_notes",
    "clinical_note_addenda",
    "clinical_note_revisions",
    "clinical_orders",
    "clinical_care_plans",
    "clinical_care_plan_goals",
    "clinical_care_plan_interventions",
    "clinical_care_plan_progress",
    "clinical_discharge_summaries",
    "clinical_audit_events",
    "ai_assistant_sessions",
    "ai_assistant_messages",
    "ai_suggestions",
    "ai_audit_events",
)

PATIENT_BACKFILL_TABLES: frozenset[str] = frozenset(
    {
        "appointments",
        "visits",
        "staff_patient_assignments",
        "inpatient_admissions",
        "inpatient_bed_assignments",
        "inpatient_movements",
        "inpatient_transfer_requests",
        "inpatient_tasks",
        "inpatient_vital_signs",
        "inpatient_supply_usages",
        "inpatient_audit_events",
        "ed_encounters",
        "ed_room_assignments",
        "ed_supply_usages",
        "ed_escalation_events",
        "ed_audit_events",
        "surgical_cases",
        "surgical_supply_usages",
        "surgery_audit_events",
        "billing_invoices",
        "billing_payments",
        "billing_audit_events",
        "patient_insurance_policies",
        "insurance_authorizations",
        "insurance_claims",
        "insurance_audit_events",
        "lab_orders",
        "lab_audit_events",
        "imaging_orders",
        "imaging_critical_findings",
        "imaging_audit_events",
        "pharmacy_medication_orders",
        "pharmacy_medication_warnings",
        "pharmacy_medication_administrations",
        "pharmacy_audit_events",
        "clinical_notes",
        "clinical_orders",
        "clinical_care_plans",
        "clinical_discharge_summaries",
        "clinical_audit_events",
        "ai_assistant_sessions",
        "ai_suggestions",
        "ai_audit_events",
    }
)

PARENT_BACKFILLS: dict[str, tuple[str, str, str]] = {
    "staff_module_assignments": ("staff_profiles", "staff_profile_id", "id"),
    "inpatient_rooms": ("inpatient_wards", "ward_id", "id"),
    "inpatient_beds": ("inpatient_wards", "ward_id", "id"),
    "inpatient_care_team_assignments": ("inpatient_admissions", "admission_id", "id"),
    "surgical_checklists": ("surgical_cases", "case_id", "id"),
    "anesthesia_events": ("surgical_cases", "case_id", "id"),
    "surgical_complications": ("surgical_cases", "case_id", "id"),
    "billing_line_items": ("billing_invoices", "invoice_id", "id"),
    "lab_order_tests": ("lab_orders", "order_id", "id"),
    "lab_specimens": ("lab_orders", "order_id", "id"),
    "lab_results": ("lab_orders", "order_id", "id"),
    "lab_critical_acknowledgements": ("lab_results", "result_id", "id"),
    "imaging_reports": ("imaging_orders", "order_id", "id"),
    "pharmacy_medication_dispenses": ("pharmacy_medication_orders", "order_id", "id"),
    "inventory_purchase_order_lines": ("inventory_purchase_orders", "purchase_order_id", "id"),
    "clinical_note_addenda": ("clinical_notes", "note_id", "id"),
    "clinical_note_revisions": ("clinical_notes", "note_id", "id"),
    "clinical_care_plan_goals": ("clinical_care_plans", "care_plan_id", "id"),
    "clinical_care_plan_interventions": ("clinical_care_plans", "care_plan_id", "id"),
    "clinical_care_plan_progress": ("clinical_care_plans", "care_plan_id", "id"),
    "ai_assistant_messages": ("ai_assistant_sessions", "session_id", "id"),
}

USER_BACKFILL_TABLES: dict[str, str] = {
    "staff_profiles": "user_id",
    "ai_assistant_sessions": "requesting_user_id",
    "ai_suggestions": "requesting_user_id",
}


def _backfill_from_patient(table_name: str) -> None:
    if table_name not in PATIENT_BACKFILL_TABLES:
        return
    op.execute(
        sa.text(
            f"""
            update {table_name} as tenant_table
            set hospital_id = patients.hospital_id
            from patients
            where tenant_table.patient_id = patients.id
              and tenant_table.hospital_id is null
            """
        )
    )


def _backfill_from_parent(table_name: str) -> None:
    parent = PARENT_BACKFILLS.get(table_name)
    if parent is None:
        return
    parent_table, local_column, remote_column = parent
    op.execute(
        sa.text(
            f"""
            update {table_name} as tenant_table
            set hospital_id = parent_table.hospital_id
            from {parent_table} as parent_table
            where tenant_table.{local_column} = parent_table.{remote_column}
              and tenant_table.hospital_id is null
            """
        )
    )


def _backfill_from_user_default(table_name: str) -> None:
    user_column = USER_BACKFILL_TABLES.get(table_name)
    if user_column is None:
        return
    op.execute(
        sa.text(
            f"""
            update {table_name} as tenant_table
            set hospital_id = membership.hospital_id
            from user_hospital_memberships as membership
            where tenant_table.{user_column} = membership.user_id
              and membership.is_default is true
              and tenant_table.hospital_id is null
            """
        )
    )


def _add_tenant_column(table_name: str) -> None:
    op.add_column(table_name, sa.Column("hospital_id", UUID_COL, nullable=True))
    _backfill_from_patient(table_name)
    _backfill_from_parent(table_name)
    _backfill_from_user_default(table_name)
    op.execute(sa.text(f"update {table_name} set hospital_id = '{DEFAULT_HOSPITAL_ID}'::uuid where hospital_id is null"))
    op.alter_column(table_name, "hospital_id", nullable=False)
    op.create_foreign_key(
        f"fk_{table_name}_hospital_id",
        table_name,
        "hospitals",
        ["hospital_id"],
        ["id"],
        ondelete="RESTRICT",
    )
    op.create_index(op.f(f"ix_{table_name}_hospital_id"), table_name, ["hospital_id"], unique=False)


def _drop_tenant_column(table_name: str) -> None:
    op.drop_index(op.f(f"ix_{table_name}_hospital_id"), table_name=table_name)
    op.drop_constraint(f"fk_{table_name}_hospital_id", table_name, type_="foreignkey")
    op.drop_column(table_name, "hospital_id")


def upgrade() -> None:
    for table_name in TENANT_TABLES:
        _add_tenant_column(table_name)


def downgrade() -> None:
    for table_name in reversed(TENANT_TABLES):
        _drop_tenant_column(table_name)
