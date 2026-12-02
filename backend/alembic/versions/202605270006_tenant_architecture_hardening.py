"""tenant architecture hardening

Revision ID: 202605270006
Revises: 202605270005
Create Date: 2026-05-27
"""

from __future__ import annotations

from collections.abc import Sequence
from hashlib import sha1
from typing import Optional, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "202605270006"
down_revision: Optional[str] = "202605270005"
branch_labels: Optional[Union[str, Sequence[str]]] = None
depends_on: Optional[Union[str, Sequence[str]]] = None

USER_ROLE_VALUES = (
    "admin",
    "doctor",
    "nurse",
    "receptionist",
    "finance_staff",
    "billing_officer",
    "insurance_officer",
    "lab_technician",
    "radiology_technician",
    "radiologist",
    "pharmacist",
    "inventory_manager",
    "hr_staff",
    "department_manager",
)

user_role = postgresql.ENUM(*USER_ROLE_VALUES, name="user_role", create_type=False)

TENANT_LOCAL_INDEXES: tuple[tuple[str, str, tuple[str, ...]], ...] = (
    ("insurance_companies", "ix_insurance_companies_name", ("name",)),
    ("insurance_companies", "ix_insurance_companies_payer_id", ("payer_id",)),
    ("departments", "ix_departments_code", ("code",)),
    ("staff_profiles", "ix_staff_profiles_employee_id", ("employee_id",)),
    ("staff_profiles", "ix_staff_profiles_user_id", ("user_id",)),
    ("billing_invoices", "ix_billing_invoices_invoice_number", ("invoice_number",)),
    ("insurance_providers", "ix_insurance_providers_name", ("name",)),
    ("insurance_providers", "ix_insurance_providers_payer_id", ("payer_id",)),
    ("insurance_claims", "ix_insurance_claims_claim_number", ("claim_number",)),
    ("lab_test_catalog", "ix_lab_test_catalog_code", ("code",)),
    ("lab_orders", "ix_lab_orders_order_number", ("order_number",)),
    ("lab_specimens", "ix_lab_specimens_accession_number", ("accession_number",)),
    ("imaging_modality_catalog", "ix_imaging_modality_catalog_code", ("code",)),
    ("imaging_orders", "ix_imaging_orders_order_number", ("order_number",)),
    ("pharmacy_medication_catalog", "ix_pharmacy_medication_catalog_code", ("code",)),
    ("pharmacy_medication_orders", "ix_pharmacy_medication_orders_order_number", ("order_number",)),
    ("inventory_categories", "ix_inventory_categories_code", ("code",)),
    ("inventory_units", "ix_inventory_units_code", ("code",)),
    ("inventory_vendors", "ix_inventory_vendors_code", ("code",)),
    ("inventory_items", "ix_inventory_items_item_code", ("item_code",)),
    ("inventory_items", "ix_inventory_items_barcode", ("barcode",)),
    ("inventory_purchase_orders", "ix_inventory_purchase_orders_po_number", ("po_number",)),
    ("inventory_stock_transfers", "ix_inventory_stock_transfers_transfer_number", ("transfer_number",)),
)

OLD_UNIQUE_CONSTRAINTS: tuple[tuple[str, str], ...] = (
    ("inventory_stock_locations", "uq_inventory_stock_locations_code"),
    ("inpatient_wards", "uq_inpatient_wards_code"),
    ("inpatient_admissions", "uq_inpatient_admissions_number"),
    ("ed_acuity_levels", "uq_ed_acuity_levels_system_level"),
    ("ed_encounters", "uq_ed_encounters_number"),
    ("ed_escalation_events", "uq_ed_escalation_events_dedupe"),
    ("surgical_cases", "uq_surgical_cases_number"),
    ("clinical_notes", "uq_clinical_notes_number"),
    ("clinical_orders", "uq_clinical_orders_number"),
)

TENANT_LOCAL_UNIQUES: tuple[tuple[str, str, tuple[str, ...]], ...] = (
    ("insurance_companies", "uq_insurance_companies_hospital_name", ("hospital_id", "name")),
    ("insurance_companies", "uq_insurance_companies_hospital_payer_id", ("hospital_id", "payer_id")),
    ("departments", "uq_departments_hospital_code", ("hospital_id", "code")),
    ("staff_profiles", "uq_staff_profiles_hospital_user", ("hospital_id", "user_id")),
    ("staff_profiles", "uq_staff_profiles_hospital_employee_id", ("hospital_id", "employee_id")),
    ("billing_invoices", "uq_billing_invoices_hospital_invoice_number", ("hospital_id", "invoice_number")),
    ("insurance_providers", "uq_insurance_providers_hospital_name", ("hospital_id", "name")),
    ("insurance_providers", "uq_insurance_providers_hospital_payer_id", ("hospital_id", "payer_id")),
    ("insurance_claims", "uq_insurance_claims_hospital_claim_number", ("hospital_id", "claim_number")),
    ("lab_test_catalog", "uq_lab_test_catalog_hospital_code", ("hospital_id", "code")),
    ("lab_orders", "uq_lab_orders_hospital_order_number", ("hospital_id", "order_number")),
    ("lab_specimens", "uq_lab_specimens_hospital_accession_number", ("hospital_id", "accession_number")),
    ("imaging_modality_catalog", "uq_imaging_modality_catalog_hospital_code", ("hospital_id", "code")),
    ("imaging_orders", "uq_imaging_orders_hospital_order_number", ("hospital_id", "order_number")),
    ("pharmacy_medication_catalog", "uq_pharmacy_medication_catalog_hospital_code", ("hospital_id", "code")),
    ("pharmacy_medication_orders", "uq_pharmacy_medication_orders_hospital_order_number", ("hospital_id", "order_number")),
    ("inventory_categories", "uq_inventory_categories_hospital_code", ("hospital_id", "code")),
    ("inventory_units", "uq_inventory_units_hospital_code", ("hospital_id", "code")),
    ("inventory_vendors", "uq_inventory_vendors_hospital_code", ("hospital_id", "code")),
    ("inventory_items", "uq_inventory_items_hospital_item_code", ("hospital_id", "item_code")),
    ("inventory_items", "uq_inventory_items_hospital_barcode", ("hospital_id", "barcode")),
    ("inventory_stock_locations", "uq_inventory_stock_locations_hospital_code", ("hospital_id", "code")),
    (
        "inventory_stock_transfers",
        "uq_inventory_stock_transfers_hospital_transfer_number",
        ("hospital_id", "transfer_number"),
    ),
    ("inventory_purchase_orders", "uq_inventory_purchase_orders_hospital_po_number", ("hospital_id", "po_number")),
    ("inpatient_wards", "uq_inpatient_wards_hospital_code", ("hospital_id", "code")),
    ("inpatient_admissions", "uq_inpatient_admissions_hospital_number", ("hospital_id", "admission_number")),
    ("ed_acuity_levels", "uq_ed_acuity_levels_hospital_system_level", ("hospital_id", "system", "level")),
    ("ed_encounters", "uq_ed_encounters_hospital_number", ("hospital_id", "encounter_number")),
    ("ed_escalation_events", "uq_ed_escalation_events_hospital_dedupe", ("hospital_id", "dedupe_key")),
    ("surgical_cases", "uq_surgical_cases_hospital_number", ("hospital_id", "case_number")),
    ("clinical_notes", "uq_clinical_notes_hospital_number", ("hospital_id", "note_number")),
    ("clinical_orders", "uq_clinical_orders_hospital_number", ("hospital_id", "order_number")),
)

OLD_UNIQUE_INDEXES_BY_NAME = {
    name: (table, columns)
    for table, name, columns in TENANT_LOCAL_INDEXES
}
OLD_UNIQUE_CONSTRAINT_COLUMNS: dict[str, tuple[str, ...]] = {
    "uq_inventory_stock_locations_code": ("code",),
    "uq_inpatient_wards_code": ("code",),
    "uq_inpatient_admissions_number": ("admission_number",),
    "uq_ed_acuity_levels_system_level": ("system", "level"),
    "uq_ed_encounters_number": ("encounter_number",),
    "uq_ed_escalation_events_dedupe": ("dedupe_key",),
    "uq_surgical_cases_number": ("case_number",),
    "uq_clinical_notes_number": ("note_number",),
    "uq_clinical_orders_number": ("order_number",),
}

TENANT_IDENTITY_TABLES: tuple[str, ...] = (
    "patients",
    "insurance_companies",
    "departments",
    "appointments",
    "visits",
    "staff_profiles",
    "staff_module_assignments",
    "staff_patient_assignments",
    "billing_invoices",
    "billing_line_items",
    "billing_payments",
    "insurance_providers",
    "patient_insurance_policies",
    "insurance_authorizations",
    "insurance_claims",
    "lab_test_catalog",
    "lab_orders",
    "lab_order_tests",
    "lab_specimens",
    "lab_results",
    "lab_critical_acknowledgements",
    "imaging_modality_catalog",
    "imaging_orders",
    "imaging_reports",
    "imaging_critical_findings",
    "pharmacy_medication_catalog",
    "pharmacy_medication_orders",
    "pharmacy_medication_warnings",
    "pharmacy_medication_dispenses",
    "pharmacy_medication_administrations",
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
    "ed_acuity_levels",
    "ed_rooms",
    "ed_encounters",
    "ed_room_assignments",
    "ed_supply_usages",
    "ed_escalation_events",
    "or_rooms",
    "surgical_cases",
    "surgical_checklists",
    "surgical_supply_usages",
    "anesthesia_events",
    "surgical_complications",
    "clinical_notes",
    "clinical_note_addenda",
    "clinical_note_revisions",
    "clinical_orders",
    "clinical_care_plans",
    "clinical_care_plan_goals",
    "clinical_care_plan_interventions",
    "clinical_care_plan_progress",
    "clinical_discharge_summaries",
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
    "notifications",
    "notification_outbox",
    "activity_events",
    "audit_logs",
)

TENANT_FKS: tuple[tuple[str, str, str], ...] = (
    ("patients", "insurance_company_id", "insurance_companies"),
    ("appointments", "patient_id", "patients"),
    ("appointments", "department_id", "departments"),
    ("visits", "patient_id", "patients"),
    ("visits", "appointment_id", "appointments"),
    ("visits", "department_id", "departments"),
    ("staff_profiles", "department_id", "departments"),
    ("staff_module_assignments", "staff_profile_id", "staff_profiles"),
    ("staff_patient_assignments", "staff_profile_id", "staff_profiles"),
    ("staff_patient_assignments", "patient_id", "patients"),
    ("billing_invoices", "patient_id", "patients"),
    ("billing_invoices", "visit_id", "visits"),
    ("billing_invoices", "appointment_id", "appointments"),
    ("billing_invoices", "insurance_claim_id", "insurance_claims"),
    ("billing_line_items", "invoice_id", "billing_invoices"),
    ("billing_line_items", "visit_id", "visits"),
    ("billing_payments", "invoice_id", "billing_invoices"),
    ("billing_payments", "patient_id", "patients"),
    ("insurance_authorizations", "policy_id", "patient_insurance_policies"),
    ("insurance_authorizations", "patient_id", "patients"),
    ("insurance_authorizations", "appointment_id", "appointments"),
    ("insurance_authorizations", "visit_id", "visits"),
    ("insurance_claims", "patient_id", "patients"),
    ("insurance_claims", "policy_id", "patient_insurance_policies"),
    ("insurance_claims", "provider_id", "insurance_providers"),
    ("insurance_claims", "appointment_id", "appointments"),
    ("insurance_claims", "visit_id", "visits"),
    ("insurance_claims", "authorization_id", "insurance_authorizations"),
    ("patient_insurance_policies", "patient_id", "patients"),
    ("patient_insurance_policies", "provider_id", "insurance_providers"),
    ("lab_orders", "patient_id", "patients"),
    ("lab_orders", "visit_id", "visits"),
    ("lab_orders", "department_id", "departments"),
    ("lab_order_tests", "order_id", "lab_orders"),
    ("lab_order_tests", "catalog_test_id", "lab_test_catalog"),
    ("lab_specimens", "order_id", "lab_orders"),
    ("lab_results", "order_id", "lab_orders"),
    ("lab_results", "order_test_id", "lab_order_tests"),
    ("lab_critical_acknowledgements", "result_id", "lab_results"),
    ("imaging_orders", "patient_id", "patients"),
    ("imaging_orders", "visit_id", "visits"),
    ("imaging_orders", "department_id", "departments"),
    ("imaging_orders", "modality_id", "imaging_modality_catalog"),
    ("imaging_reports", "order_id", "imaging_orders"),
    ("imaging_critical_findings", "order_id", "imaging_orders"),
    ("imaging_critical_findings", "report_id", "imaging_reports"),
    ("imaging_critical_findings", "patient_id", "patients"),
    ("pharmacy_medication_orders", "patient_id", "patients"),
    ("pharmacy_medication_orders", "visit_id", "visits"),
    ("pharmacy_medication_orders", "admission_id", "inpatient_admissions"),
    ("pharmacy_medication_orders", "department_id", "departments"),
    ("pharmacy_medication_orders", "medication_id", "pharmacy_medication_catalog"),
    ("pharmacy_medication_warnings", "order_id", "pharmacy_medication_orders"),
    ("pharmacy_medication_warnings", "related_medication_order_id", "pharmacy_medication_orders"),
    ("pharmacy_medication_warnings", "patient_id", "patients"),
    ("pharmacy_medication_dispenses", "order_id", "pharmacy_medication_orders"),
    ("pharmacy_medication_administrations", "order_id", "pharmacy_medication_orders"),
    ("pharmacy_medication_administrations", "patient_id", "patients"),
    ("inpatient_wards", "department_id", "departments"),
    ("inpatient_wards", "stock_location_id", "inventory_stock_locations"),
    ("inpatient_rooms", "ward_id", "inpatient_wards"),
    ("inpatient_beds", "ward_id", "inpatient_wards"),
    ("inpatient_beds", "room_id", "inpatient_rooms"),
    ("inpatient_admissions", "patient_id", "patients"),
    ("inpatient_admissions", "visit_id", "visits"),
    ("inpatient_admissions", "appointment_id", "appointments"),
    ("inpatient_admissions", "department_id", "departments"),
    ("inpatient_admissions", "current_ward_id", "inpatient_wards"),
    ("inpatient_admissions", "current_room_id", "inpatient_rooms"),
    ("inpatient_admissions", "current_bed_id", "inpatient_beds"),
    ("inpatient_bed_assignments", "admission_id", "inpatient_admissions"),
    ("inpatient_bed_assignments", "patient_id", "patients"),
    ("inpatient_bed_assignments", "ward_id", "inpatient_wards"),
    ("inpatient_bed_assignments", "room_id", "inpatient_rooms"),
    ("inpatient_bed_assignments", "bed_id", "inpatient_beds"),
    ("inpatient_movements", "admission_id", "inpatient_admissions"),
    ("inpatient_movements", "patient_id", "patients"),
    ("inpatient_movements", "from_ward_id", "inpatient_wards"),
    ("inpatient_movements", "to_ward_id", "inpatient_wards"),
    ("inpatient_movements", "from_room_id", "inpatient_rooms"),
    ("inpatient_movements", "to_room_id", "inpatient_rooms"),
    ("inpatient_movements", "from_bed_id", "inpatient_beds"),
    ("inpatient_movements", "to_bed_id", "inpatient_beds"),
    ("inpatient_care_team_assignments", "admission_id", "inpatient_admissions"),
    ("inpatient_care_team_assignments", "staff_profile_id", "staff_profiles"),
    ("inpatient_transfer_requests", "admission_id", "inpatient_admissions"),
    ("inpatient_transfer_requests", "from_ward_id", "inpatient_wards"),
    ("inpatient_transfer_requests", "requested_ward_id", "inpatient_wards"),
    ("inpatient_transfer_requests", "from_bed_id", "inpatient_beds"),
    ("inpatient_transfer_requests", "requested_room_id", "inpatient_rooms"),
    ("inpatient_transfer_requests", "requested_bed_id", "inpatient_beds"),
    ("inpatient_tasks", "admission_id", "inpatient_admissions"),
    ("inpatient_tasks", "patient_id", "patients"),
    ("inpatient_tasks", "assigned_staff_profile_id", "staff_profiles"),
    ("inpatient_vital_signs", "admission_id", "inpatient_admissions"),
    ("inpatient_vital_signs", "patient_id", "patients"),
    ("inpatient_supply_usages", "admission_id", "inpatient_admissions"),
    ("inpatient_supply_usages", "patient_id", "patients"),
    ("inpatient_supply_usages", "ward_id", "inpatient_wards"),
    ("inpatient_supply_usages", "item_id", "inventory_items"),
    ("inpatient_supply_usages", "stock_location_id", "inventory_stock_locations"),
    ("inpatient_supply_usages", "stock_lot_id", "inventory_stock_lots"),
    ("inpatient_supply_usages", "movement_id", "inventory_stock_movements"),
    ("ed_rooms", "department_id", "departments"),
    ("ed_rooms", "stock_location_id", "inventory_stock_locations"),
    ("ed_encounters", "patient_id", "patients"),
    ("ed_encounters", "visit_id", "visits"),
    ("ed_encounters", "department_id", "departments"),
    ("ed_encounters", "acuity_level_id", "ed_acuity_levels"),
    ("ed_encounters", "room_id", "ed_rooms"),
    ("ed_encounters", "inpatient_admission_id", "inpatient_admissions"),
    ("ed_encounters", "destination_department_id", "departments"),
    ("ed_room_assignments", "encounter_id", "ed_encounters"),
    ("ed_room_assignments", "room_id", "ed_rooms"),
    ("ed_supply_usages", "encounter_id", "ed_encounters"),
    ("ed_supply_usages", "patient_id", "patients"),
    ("ed_supply_usages", "item_id", "inventory_items"),
    ("ed_supply_usages", "location_id", "inventory_stock_locations"),
    ("ed_supply_usages", "stock_lot_id", "inventory_stock_lots"),
    ("ed_escalation_events", "encounter_id", "ed_encounters"),
    ("ed_escalation_events", "patient_id", "patients"),
    ("ed_escalation_events", "department_id", "departments"),
    ("or_rooms", "department_id", "departments"),
    ("or_rooms", "stock_location_id", "inventory_stock_locations"),
    ("surgical_cases", "patient_id", "patients"),
    ("surgical_cases", "visit_id", "visits"),
    ("surgical_cases", "admission_id", "inpatient_admissions"),
    ("surgical_cases", "ed_encounter_id", "ed_encounters"),
    ("surgical_cases", "department_id", "departments"),
    ("surgical_cases", "room_id", "or_rooms"),
    ("surgical_cases", "destination_department_id", "departments"),
    ("surgical_cases", "inpatient_admission_id", "inpatient_admissions"),
    ("surgical_checklists", "case_id", "surgical_cases"),
    ("surgical_supply_usages", "case_id", "surgical_cases"),
    ("surgical_supply_usages", "patient_id", "patients"),
    ("surgical_supply_usages", "item_id", "inventory_items"),
    ("surgical_supply_usages", "location_id", "inventory_stock_locations"),
    ("surgical_supply_usages", "stock_lot_id", "inventory_stock_lots"),
    ("anesthesia_events", "case_id", "surgical_cases"),
    ("surgical_complications", "case_id", "surgical_cases"),
    ("clinical_notes", "patient_id", "patients"),
    ("clinical_notes", "visit_id", "visits"),
    ("clinical_notes", "admission_id", "inpatient_admissions"),
    ("clinical_notes", "ward_id", "inpatient_wards"),
    ("clinical_notes", "bed_id", "inpatient_beds"),
    ("clinical_notes", "author_staff_profile_id", "staff_profiles"),
    ("clinical_note_addenda", "note_id", "clinical_notes"),
    ("clinical_note_revisions", "note_id", "clinical_notes"),
    ("clinical_orders", "patient_id", "patients"),
    ("clinical_orders", "visit_id", "visits"),
    ("clinical_orders", "admission_id", "inpatient_admissions"),
    ("clinical_orders", "target_department_id", "departments"),
    ("clinical_orders", "assigned_staff_profile_id", "staff_profiles"),
    ("clinical_orders", "linked_medication_order_id", "pharmacy_medication_orders"),
    ("clinical_orders", "linked_lab_order_id", "lab_orders"),
    ("clinical_orders", "linked_imaging_order_id", "imaging_orders"),
    ("clinical_orders", "linked_inpatient_task_id", "inpatient_tasks"),
    ("clinical_care_plans", "patient_id", "patients"),
    ("clinical_care_plans", "visit_id", "visits"),
    ("clinical_care_plans", "admission_id", "inpatient_admissions"),
    ("clinical_care_plan_goals", "care_plan_id", "clinical_care_plans"),
    ("clinical_care_plan_interventions", "care_plan_id", "clinical_care_plans"),
    ("clinical_care_plan_progress", "care_plan_id", "clinical_care_plans"),
    ("clinical_discharge_summaries", "patient_id", "patients"),
    ("clinical_discharge_summaries", "admission_id", "inpatient_admissions"),
    ("inventory_items", "category_id", "inventory_categories"),
    ("inventory_items", "unit_id", "inventory_units"),
    ("inventory_items", "preferred_vendor_id", "inventory_vendors"),
    ("inventory_items", "medication_id", "pharmacy_medication_catalog"),
    ("inventory_stock_locations", "department_id", "departments"),
    ("inventory_stock_locations", "manager_staff_id", "staff_profiles"),
    ("inventory_stock_lots", "item_id", "inventory_items"),
    ("inventory_stock_lots", "department_id", "departments"),
    ("inventory_stock_lots", "location_id", "inventory_stock_locations"),
    ("inventory_stock_lots", "vendor_id", "inventory_vendors"),
    ("inventory_stock_lots", "purchase_order_id", "inventory_purchase_orders"),
    ("inventory_stock_lots", "purchase_order_line_id", "inventory_purchase_order_lines"),
    ("inventory_stock_movements", "item_id", "inventory_items"),
    ("inventory_stock_movements", "stock_lot_id", "inventory_stock_lots"),
    ("inventory_stock_movements", "department_id", "departments"),
    ("inventory_stock_movements", "source_department_id", "departments"),
    ("inventory_stock_movements", "destination_department_id", "departments"),
    ("inventory_stock_movements", "source_location_id", "inventory_stock_locations"),
    ("inventory_stock_movements", "destination_location_id", "inventory_stock_locations"),
    ("inventory_stock_movements", "billing_line_item_id", "billing_line_items"),
    ("inventory_stock_transfers", "from_location_id", "inventory_stock_locations"),
    ("inventory_stock_transfers", "to_location_id", "inventory_stock_locations"),
    ("inventory_stock_transfers", "item_id", "inventory_items"),
    ("inventory_stock_transfers", "source_stock_lot_id", "inventory_stock_lots"),
    ("inventory_stock_transfers", "destination_stock_lot_id", "inventory_stock_lots"),
    ("inventory_purchase_orders", "vendor_id", "inventory_vendors"),
    ("inventory_purchase_orders", "requested_by_department_id", "departments"),
    ("inventory_purchase_order_lines", "purchase_order_id", "inventory_purchase_orders"),
    ("inventory_purchase_order_lines", "item_id", "inventory_items"),
    ("notifications", "patient_id", "patients"),
    ("notifications", "department_id", "departments"),
    ("notifications", "target_staff_profile_id", "staff_profiles"),
    ("notifications", "target_department_id", "departments"),
    ("notification_outbox", "notification_id", "notifications"),
    ("activity_events", "patient_id", "patients"),
    ("activity_events", "department_id", "departments"),
    ("audit_logs", "hospital_id", "hospitals"),
)

USER_MEMBERSHIP_FKS: tuple[tuple[str, str], ...] = (
    ("staff_profiles", "user_id"),
    ("appointments", "doctor_id"),
    ("visits", "attending_doctor_id"),
    ("visits", "assigned_nurse_id"),
    ("lab_orders", "ordering_provider_id"),
    ("imaging_orders", "ordering_provider_id"),
    ("imaging_orders", "assigned_radiologist_id"),
    ("imaging_orders", "technologist_id"),
    ("pharmacy_medication_orders", "prescribing_provider_id"),
    ("inpatient_admissions", "attending_physician_id"),
    ("inpatient_admissions", "primary_nurse_id"),
    ("surgical_cases", "surgeon_id"),
    ("surgical_cases", "assistant_surgeon_id"),
    ("surgical_cases", "anesthesiologist_id"),
    ("surgical_cases", "scrub_nurse_id"),
    ("surgical_cases", "circulating_nurse_id"),
    ("surgical_cases", "or_technician_id"),
    ("clinical_notes", "author_id"),
    ("clinical_orders", "ordering_provider_id"),
    ("clinical_orders", "assigned_to_id"),
)


def _fk_name(table_name: str, column_name: str) -> str:
    base = f"fk_tenant_{table_name}_{column_name}"
    if len(base) <= 60:
        return base
    digest = sha1(base.encode("utf-8")).hexdigest()[:8]
    return f"fk_tenant_{table_name[:24]}_{column_name[:18]}_{digest}"


def _tenant_identity_name(table_name: str) -> str:
    return f"uq_{table_name}_hospital_identity"


def _add_membership_role_columns() -> None:
    op.add_column("user_hospital_memberships", sa.Column("role", user_role, nullable=True))
    op.add_column("user_hospital_memberships", sa.Column("is_active", sa.Boolean(), nullable=True))
    op.execute(
        sa.text(
            """
            update user_hospital_memberships as membership
            set role = users.role,
                is_active = users.is_active
            from users
            where membership.user_id = users.id
              and (membership.role is null or membership.is_active is null)
            """
        )
    )
    op.execute(
        sa.text(
            """
            update user_hospital_memberships
            set role = 'receptionist',
                is_active = true
            where role is null or is_active is null
            """
        )
    )
    op.alter_column("user_hospital_memberships", "role", nullable=False)
    op.alter_column("user_hospital_memberships", "is_active", nullable=False)
    op.create_unique_constraint(
        "uq_user_hospital_membership_hospital_user",
        "user_hospital_memberships",
        ["hospital_id", "user_id"],
    )
    op.create_index(
        "ix_user_hospital_memberships_hospital_role_active",
        "user_hospital_memberships",
        ["hospital_id", "role", "is_active"],
    )


def _drop_membership_role_columns() -> None:
    op.drop_index("ix_user_hospital_memberships_hospital_role_active", table_name="user_hospital_memberships")
    op.drop_constraint(
        "uq_user_hospital_membership_hospital_user",
        "user_hospital_memberships",
        type_="unique",
    )
    op.drop_column("user_hospital_memberships", "is_active")
    op.drop_column("user_hospital_memberships", "role")


def _convert_unique_constraints_to_tenant_local() -> None:
    for table_name, index_name, columns in TENANT_LOCAL_INDEXES:
        op.drop_index(index_name, table_name=table_name)
        op.create_index(index_name, table_name, list(columns), unique=False)

    for table_name, constraint_name in OLD_UNIQUE_CONSTRAINTS:
        op.drop_constraint(constraint_name, table_name, type_="unique")

    for table_name, constraint_name, columns in TENANT_LOCAL_UNIQUES:
        op.create_unique_constraint(constraint_name, table_name, list(columns))


def _restore_global_unique_constraints() -> None:
    for table_name, constraint_name, _columns in reversed(TENANT_LOCAL_UNIQUES):
        op.drop_constraint(constraint_name, table_name, type_="unique")

    for table_name, constraint_name in reversed(OLD_UNIQUE_CONSTRAINTS):
        op.create_unique_constraint(
            constraint_name,
            table_name,
            list(OLD_UNIQUE_CONSTRAINT_COLUMNS[constraint_name]),
        )

    for table_name, index_name, columns in reversed(TENANT_LOCAL_INDEXES):
        op.drop_index(index_name, table_name=table_name)
        op.create_index(index_name, table_name, list(columns), unique=True)


def _add_tenant_identity_constraints() -> None:
    for table_name in TENANT_IDENTITY_TABLES:
        if table_name == "audit_logs":
            op.create_unique_constraint(_tenant_identity_name(table_name), table_name, ["hospital_id", "id"])
        else:
            op.create_unique_constraint(_tenant_identity_name(table_name), table_name, ["hospital_id", "id"])


def _drop_tenant_identity_constraints() -> None:
    for table_name in reversed(TENANT_IDENTITY_TABLES):
        op.drop_constraint(_tenant_identity_name(table_name), table_name, type_="unique")


def _add_tenant_foreign_keys() -> None:
    for child_table, child_column, parent_table in TENANT_FKS:
        if parent_table == "hospitals":
            continue
        op.create_foreign_key(
            _fk_name(child_table, child_column),
            child_table,
            parent_table,
            ["hospital_id", child_column],
            ["hospital_id", "id"],
        )

    for child_table, child_column in USER_MEMBERSHIP_FKS:
        op.create_foreign_key(
            _fk_name(child_table, child_column),
            child_table,
            "user_hospital_memberships",
            ["hospital_id", child_column],
            ["hospital_id", "user_id"],
        )


def _drop_tenant_foreign_keys() -> None:
    for child_table, child_column in reversed(USER_MEMBERSHIP_FKS):
        op.drop_constraint(_fk_name(child_table, child_column), child_table, type_="foreignkey")

    for child_table, child_column, parent_table in reversed(TENANT_FKS):
        if parent_table == "hospitals":
            continue
        op.drop_constraint(_fk_name(child_table, child_column), child_table, type_="foreignkey")


def _add_audit_log_immutability() -> None:
    op.execute(
        sa.text(
            """
            create or replace function prevent_audit_logs_mutation()
            returns trigger as $$
            begin
                if current_setting('app.audit_logs_mutable', true) = 'on' then
                    if tg_op = 'DELETE' then
                        return old;
                    end if;
                    return new;
                end if;

                raise exception 'audit_logs rows are immutable'
                    using errcode = '23514';
            end;
            $$ language plpgsql;
            """
        )
    )
    op.execute(
        sa.text(
            """
            create trigger trg_audit_logs_immutable
            before update or delete on audit_logs
            for each row execute function prevent_audit_logs_mutation();
            """
        )
    )


def _drop_audit_log_immutability() -> None:
    op.execute(sa.text("drop trigger if exists trg_audit_logs_immutable on audit_logs"))
    op.execute(sa.text("drop function if exists prevent_audit_logs_mutation()"))


def upgrade() -> None:
    _add_membership_role_columns()
    _convert_unique_constraints_to_tenant_local()
    _add_tenant_identity_constraints()
    _add_tenant_foreign_keys()
    _add_audit_log_immutability()


def downgrade() -> None:
    _drop_audit_log_immutability()
    _drop_tenant_foreign_keys()
    _drop_tenant_identity_constraints()
    _restore_global_unique_constraints()
    _drop_membership_role_columns()
