"""module audit tenant integrity

Revision ID: 202606120003
Revises: 202606120002
Create Date: 2026-06-12
"""

from __future__ import annotations

from collections.abc import Sequence
from hashlib import sha1
from typing import Optional, Union

from alembic import op

revision: str = "202606120003"
down_revision: Optional[str] = "202606120002"
branch_labels: Optional[Union[str, Sequence[str]]] = None
depends_on: Optional[Union[str, Sequence[str]]] = None

MODULE_AUDIT_TENANT_FKS: tuple[tuple[str, str, str], ...] = (
    ("billing_audit_events", "patient_id", "patients"),
    ("billing_audit_events", "invoice_id", "billing_invoices"),
    ("billing_audit_events", "payment_id", "billing_payments"),
    ("insurance_audit_events", "patient_id", "patients"),
    ("insurance_audit_events", "claim_id", "insurance_claims"),
    ("insurance_audit_events", "policy_id", "patient_insurance_policies"),
    ("lab_audit_events", "patient_id", "patients"),
    ("lab_audit_events", "order_id", "lab_orders"),
    ("lab_audit_events", "specimen_id", "lab_specimens"),
    ("lab_audit_events", "result_id", "lab_results"),
    ("imaging_audit_events", "patient_id", "patients"),
    ("imaging_audit_events", "order_id", "imaging_orders"),
    ("imaging_audit_events", "report_id", "imaging_reports"),
    ("imaging_audit_events", "critical_finding_id", "imaging_critical_findings"),
    ("pharmacy_audit_events", "patient_id", "patients"),
    ("pharmacy_audit_events", "order_id", "pharmacy_medication_orders"),
    ("pharmacy_audit_events", "medication_id", "pharmacy_medication_catalog"),
    ("pharmacy_audit_events", "warning_id", "pharmacy_medication_warnings"),
    ("pharmacy_audit_events", "dispense_id", "pharmacy_medication_dispenses"),
    ("pharmacy_audit_events", "administration_id", "pharmacy_medication_administrations"),
    ("inventory_audit_events", "item_id", "inventory_items"),
    ("inventory_audit_events", "stock_lot_id", "inventory_stock_lots"),
    ("inventory_audit_events", "movement_id", "inventory_stock_movements"),
    ("inventory_audit_events", "purchase_order_id", "inventory_purchase_orders"),
    ("inventory_audit_events", "transfer_id", "inventory_stock_transfers"),
    ("inventory_audit_events", "vendor_id", "inventory_vendors"),
    ("inpatient_audit_events", "admission_id", "inpatient_admissions"),
    ("inpatient_audit_events", "patient_id", "patients"),
    ("inpatient_audit_events", "ward_id", "inpatient_wards"),
    ("inpatient_audit_events", "bed_id", "inpatient_beds"),
    ("ed_audit_events", "encounter_id", "ed_encounters"),
    ("ed_audit_events", "patient_id", "patients"),
    ("ed_audit_events", "department_id", "departments"),
    ("surgery_audit_events", "case_id", "surgical_cases"),
    ("surgery_audit_events", "patient_id", "patients"),
    ("surgery_audit_events", "department_id", "departments"),
    ("clinical_audit_events", "patient_id", "patients"),
    ("clinical_audit_events", "visit_id", "visits"),
    ("clinical_audit_events", "admission_id", "inpatient_admissions"),
)

MODULE_AUDIT_USER_MEMBERSHIP_FKS: tuple[tuple[str, str], ...] = (
    ("billing_audit_events", "actor_id"),
    ("insurance_audit_events", "actor_id"),
    ("lab_audit_events", "actor_id"),
    ("imaging_audit_events", "actor_id"),
    ("pharmacy_audit_events", "actor_id"),
    ("inventory_audit_events", "actor_id"),
    ("inpatient_audit_events", "actor_id"),
    ("ed_audit_events", "actor_id"),
    ("surgery_audit_events", "actor_id"),
    ("clinical_audit_events", "actor_id"),
)


def _fk_name(table_name: str, column_name: str) -> str:
    base = f"fk_tenant_{table_name}_{column_name}"
    if len(base) <= 60:
        return base
    digest = sha1(base.encode("utf-8")).hexdigest()[:8]
    return f"fk_tenant_{table_name[:24]}_{column_name[:18]}_{digest}"


def upgrade() -> None:
    for child_table, child_column, parent_table in MODULE_AUDIT_TENANT_FKS:
        op.create_foreign_key(
            _fk_name(child_table, child_column),
            child_table,
            parent_table,
            ["hospital_id", child_column],
            ["hospital_id", "id"],
        )

    for child_table, child_column in MODULE_AUDIT_USER_MEMBERSHIP_FKS:
        op.create_foreign_key(
            _fk_name(child_table, child_column),
            child_table,
            "user_hospital_memberships",
            ["hospital_id", child_column],
            ["hospital_id", "user_id"],
        )


def downgrade() -> None:
    for child_table, child_column in reversed(MODULE_AUDIT_USER_MEMBERSHIP_FKS):
        op.drop_constraint(_fk_name(child_table, child_column), child_table, type_="foreignkey")

    for child_table, child_column, _parent_table in reversed(MODULE_AUDIT_TENANT_FKS):
        op.drop_constraint(_fk_name(child_table, child_column), child_table, type_="foreignkey")
