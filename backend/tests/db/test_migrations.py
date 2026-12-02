import importlib.util
import os
from datetime import date, datetime, timezone
from decimal import Decimal
from pathlib import Path
from uuid import uuid4

import pytest
from alembic import command
from alembic.config import Config
from alembic.script import ScriptDirectory
from fastapi import HTTPException
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.exc import DBAPIError, IntegrityError
from sqlalchemy.orm import Session

from app.crud.audit_log import get_audit_logs
from app.crud.patient import count_patients, get_patient_by_mrn, get_patients
from app.crud.user import create_user, get_user_in_hospital, get_users_in_hospital
from app.db.session import set_session_membership_context, set_session_tenant
from app.models.enums import UserRole
from app.models.hospital import Hospital, UserHospitalMembership
from app.models.patient import Patient
from app.models.user import User
from app.modules.appointments.models import Appointment
from app.modules.appointments.repository import AppointmentRepository
from app.modules.billing.models import BillingInvoice, ServiceCatalogItem, TariffPlan, TariffRate
from app.modules.billing.repository import BillingRepository
from app.modules.departments.models import Department
from app.modules.insurance.models import InsuranceClaim, InsuranceProvider, PatientInsurancePolicy
from app.modules.insurance.repository import InsuranceRepository
from app.modules.imaging.models import ImagingModalityCatalog, ImagingOrder
from app.modules.imaging.repository import ImagingRepository
from app.modules.inventory.models import InventoryCategory, InventoryItem, InventoryStockLocation, InventoryStockLot
from app.modules.inventory.repository import InventoryRepository
from app.modules.integrations.models import IntegrationConnection, IntegrationCrosswalk, IntegrationStagedRecord
from app.modules.integrations.repository import IntegrationRepository
from app.modules.integrations.schemas import (
    BeginSyncRun,
    CompleteDomain,
    CompleteSyncRun,
    CrosswalkCreate,
    ProcessingStatus,
    ReconciliationInput,
    StageRecordInput,
    SyncMode,
    SyncState,
)
from app.modules.integrations.service import IntegrationService
from app.modules.laboratory.models import LabOrder, LabOrderTest, LabResult
from app.modules.laboratory.repository import LaboratoryRepository
from app.modules.notifications.models import UserNotificationState
from app.modules.pharmacy.models import MedicationCatalog, MedicationOrder
from app.modules.pharmacy.repository import PharmacyRepository
from app.modules.visits.models import Visit
from app.modules.visits.repository import VisitRepository
from app.scripts.fk_index_diagnostics import run_fk_index_diagnostics
from app.schemas.user import UserCreate
from app.services.access_control import get_access_scope, get_user_role_in_active_hospital
from app.services.audit import record_audit_log

BACKEND_ROOT = Path(__file__).resolve().parents[2]
EXPECTED_HEAD = "202609250003"
DEFAULT_HOSPITAL_ID = "00000000-0000-0000-0000-000000000001"
INPATIENT_FK_INDEX_MIGRATION = (
    BACKEND_ROOT / "alembic" / "versions" / "202606130001_inpatient_fk_indexes.py"
)
SURGERY_FK_INDEX_MIGRATION = BACKEND_ROOT / "alembic" / "versions" / "202606130002_surgery_fk_indexes.py"
CLINICAL_FK_INDEX_MIGRATION = (
    BACKEND_ROOT / "alembic" / "versions" / "202606130003_clinical_fk_indexes.py"
)
ED_FK_INDEX_MIGRATION = BACKEND_ROOT / "alembic" / "versions" / "202606130004_ed_fk_indexes.py"
INVENTORY_STOCK_FK_INDEX_MIGRATION = (
    BACKEND_ROOT / "alembic" / "versions" / "202606130005_inventory_stock_fk_indexes.py"
)
IMAGING_FK_INDEX_MIGRATION = BACKEND_ROOT / "alembic" / "versions" / "202606130006_imaging_fk_indexes.py"
PHARMACY_MEDICATION_FK_INDEX_MIGRATION = (
    BACKEND_ROOT / "alembic" / "versions" / "202606130007_pharmacy_medication_fk_indexes.py"
)
INVENTORY_ITEM_TRANSFER_FK_INDEX_MIGRATION = (
    BACKEND_ROOT / "alembic" / "versions" / "202606130008_inventory_item_transfer_fk_indexes.py"
)
INSURANCE_CLAIM_FK_INDEX_MIGRATION = (
    BACKEND_ROOT / "alembic" / "versions" / "202606130009_insurance_claim_fk_indexes.py"
)
NOTIFICATIONS_FK_INDEX_MIGRATION = (
    BACKEND_ROOT / "alembic" / "versions" / "202606130010_notifications_fk_indexes.py"
)
AI_ASSISTANT_OPERATIONAL_FK_INDEX_MIGRATION = (
    BACKEND_ROOT / "alembic" / "versions" / "202606130011_ai_assistant_operational_fk_indexes.py"
)
BILLING_OPERATIONAL_FK_INDEX_MIGRATION = (
    BACKEND_ROOT / "alembic" / "versions" / "202606130012_billing_operational_fk_indexes.py"
)
LAB_OPERATIONAL_FK_INDEX_MIGRATION = (
    BACKEND_ROOT / "alembic" / "versions" / "202606130013_lab_operational_fk_indexes.py"
)
NOTIFICATION_ACTIVITY_FK_INDEX_MIGRATION = (
    BACKEND_ROOT / "alembic" / "versions" / "202606130014_notification_activity_fk_indexes.py"
)
INVENTORY_PURCHASE_ORDER_FK_INDEX_MIGRATION = (
    BACKEND_ROOT / "alembic" / "versions" / "202606130015_inventory_purchase_order_fk_indexes.py"
)
CLINICAL_CARE_PLAN_FK_INDEX_MIGRATION = (
    BACKEND_ROOT / "alembic" / "versions" / "202606130016_clinical_care_plan_fk_indexes.py"
)
VISIT_APPOINTMENT_FK_INDEX_MIGRATION = (
    BACKEND_ROOT / "alembic" / "versions" / "202606130017_visit_appointment_fk_indexes.py"
)
INPATIENT_CARE_TEAM_VITALS_FK_INDEX_MIGRATION = (
    BACKEND_ROOT
    / "alembic"
    / "versions"
    / "202606130018_inpatient_care_team_vitals_fk_indexes.py"
)
INSURANCE_AUTHORIZATION_POLICY_FK_INDEX_MIGRATION = (
    BACKEND_ROOT
    / "alembic"
    / "versions"
    / "202606130019_insurance_authorization_policy_fk_indexes.py"
)
INPATIENT_TOPOLOGY_FK_INDEX_MIGRATION = (
    BACKEND_ROOT
    / "alembic"
    / "versions"
    / "202606130020_inpatient_topology_fk_indexes.py"
)
STAFF_SCOPE_FK_INDEX_MIGRATION = (
    BACKEND_ROOT
    / "alembic"
    / "versions"
    / "202606130021_staff_scope_fk_indexes.py"
)
LAB_RESIDUAL_FK_INDEX_MIGRATION = (
    BACKEND_ROOT
    / "alembic"
    / "versions"
    / "202606130022_lab_residual_fk_indexes.py"
)
PHARMACY_RESIDUAL_FK_INDEX_MIGRATION = (
    BACKEND_ROOT
    / "alembic"
    / "versions"
    / "202606130023_pharmacy_residual_fk_indexes.py"
)
INVENTORY_METADATA_FK_INDEX_MIGRATION = (
    BACKEND_ROOT
    / "alembic"
    / "versions"
    / "202606130024_inventory_metadata_fk_indexes.py"
)
ED_ROOM_TOPOLOGY_FK_INDEX_MIGRATION = (
    BACKEND_ROOT
    / "alembic"
    / "versions"
    / "202606130025_ed_room_topology_fk_indexes.py"
)
CLINICAL_RESIDUAL_FK_INDEX_MIGRATION = (
    BACKEND_ROOT
    / "alembic"
    / "versions"
    / "202606130026_clinical_residual_fk_indexes.py"
)
PATIENT_INSURANCE_FK_INDEX_MIGRATION = (
    BACKEND_ROOT
    / "alembic"
    / "versions"
    / "202608100002_patient_insurance_provider_fk.py"
)
INPATIENT_AUDIT_EVENT_FK_INDEX_MIGRATION = (
    BACKEND_ROOT
    / "alembic"
    / "versions"
    / "202606130028_inpatient_audit_event_fk_indexes.py"
)
AI_AUDIT_EVENT_FK_INDEX_MIGRATION = (
    BACKEND_ROOT
    / "alembic"
    / "versions"
    / "202606130029_ai_audit_event_fk_indexes.py"
)
REVENUE_AUDIT_EVENT_FK_INDEX_MIGRATION = (
    BACKEND_ROOT
    / "alembic"
    / "versions"
    / "202606130030_revenue_audit_event_fk_indexes.py"
)
CARE_SETTING_AUDIT_EVENT_FK_INDEX_MIGRATION = (
    BACKEND_ROOT
    / "alembic"
    / "versions"
    / "202606130031_care_setting_audit_event_fk_indexes.py"
)
ANCILLARY_AUDIT_EVENT_FK_INDEX_MIGRATION = (
    BACKEND_ROOT
    / "alembic"
    / "versions"
    / "202606130032_ancillary_audit_event_fk_indexes.py"
)
PHARMACY_AUDIT_EVENT_FK_INDEX_MIGRATION = (
    BACKEND_ROOT
    / "alembic"
    / "versions"
    / "202606130033_pharmacy_audit_event_fk_indexes.py"
)
INVENTORY_AUDIT_EVENT_FK_INDEX_MIGRATION = (
    BACKEND_ROOT
    / "alembic"
    / "versions"
    / "202606130034_inventory_audit_event_fk_indexes.py"
)
INPATIENT_FK_INDEXED_TABLES = (
    "inpatient_admissions",
    "inpatient_bed_assignments",
    "inpatient_movements",
    "inpatient_transfer_requests",
    "inpatient_tasks",
    "inpatient_supply_usages",
)
SURGERY_FK_INDEXED_TABLES = (
    "surgical_cases",
    "surgical_checklists",
    "surgical_supply_usages",
    "anesthesia_events",
    "surgical_complications",
    "or_rooms",
)
CLINICAL_FK_INDEXED_TABLES = (
    "clinical_notes",
    "clinical_orders",
)
ED_FK_INDEXED_TABLES = (
    "ed_encounters",
    "ed_room_assignments",
    "ed_supply_usages",
    "ed_escalation_events",
)
INVENTORY_STOCK_FK_INDEXED_TABLES = (
    "inventory_stock_movements",
    "inventory_stock_lots",
)
IMAGING_FK_INDEXED_TABLES = (
    "imaging_orders",
    "imaging_reports",
    "imaging_critical_findings",
)
PHARMACY_MEDICATION_FK_INDEXED_TABLES = (
    "pharmacy_medication_orders",
    "pharmacy_medication_warnings",
)
INVENTORY_ITEM_TRANSFER_FK_INDEXED_TABLES = (
    "inventory_items",
    "inventory_stock_transfers",
)
INSURANCE_CLAIM_FK_INDEXED_TABLES = ("insurance_claims",)
NOTIFICATIONS_FK_INDEXED_TABLES = ("notifications",)
AI_ASSISTANT_OPERATIONAL_FK_INDEXED_TABLES = (
    "ai_assistant_sessions",
    "ai_assistant_messages",
    "ai_suggestions",
)
BILLING_OPERATIONAL_FK_INDEXED_TABLES = (
    "billing_invoices",
    "billing_line_items",
    "billing_payments",
)
LAB_OPERATIONAL_FK_INDEXED_TABLES = ("lab_orders",)
NOTIFICATION_ACTIVITY_FK_INDEXED_TABLES = ("activity_events", "notification_outbox")
INVENTORY_PURCHASE_ORDER_FK_INDEXED_TABLES = (
    "inventory_purchase_orders",
    "inventory_purchase_order_lines",
)
CLINICAL_CARE_PLAN_FK_INDEXED_TABLES = (
    "clinical_care_plans",
    "clinical_care_plan_goals",
    "clinical_care_plan_interventions",
    "clinical_care_plan_progress",
)
VISIT_APPOINTMENT_FK_INDEXED_TABLES = ("appointments", "visits")
INPATIENT_CARE_TEAM_VITALS_FK_INDEXED_TABLES = (
    "inpatient_care_team_assignments",
    "inpatient_vital_signs",
)
INSURANCE_AUTHORIZATION_POLICY_FK_INDEXED_TABLES = (
    "insurance_authorizations",
    "patient_insurance_policies",
)
INPATIENT_TOPOLOGY_FK_INDEXED_TABLES = (
    "inpatient_wards",
    "inpatient_rooms",
    "inpatient_beds",
)
STAFF_SCOPE_FK_INDEXED_TABLES = (
    "staff_profiles",
    "staff_module_assignments",
    "staff_patient_assignments",
)
LAB_RESIDUAL_FK_INDEXED_TABLES = (
    "lab_order_tests",
    "lab_specimens",
    "lab_results",
    "lab_critical_acknowledgements",
)
PHARMACY_RESIDUAL_FK_INDEXED_TABLES = (
    "pharmacy_medication_dispenses",
    "pharmacy_medication_administrations",
)
INVENTORY_METADATA_FK_INDEXED_TABLES = (
    "inventory_categories",
    "inventory_units",
    "inventory_vendors",
    "inventory_stock_locations",
)
ED_ROOM_TOPOLOGY_FK_INDEXED_TABLES = ("ed_rooms",)
CLINICAL_RESIDUAL_FK_INDEXED_TABLES = (
    "clinical_note_addenda",
    "clinical_note_revisions",
    "clinical_discharge_summaries",
)
PATIENT_INSURANCE_FK_INDEXED_TABLES = ("patients",)
INPATIENT_AUDIT_EVENT_FK_INDEXED_TABLES = ("inpatient_audit_events",)
AI_AUDIT_EVENT_FK_INDEXED_TABLES = ("ai_audit_events",)
REVENUE_AUDIT_EVENT_FK_INDEXED_TABLES = (
    "billing_audit_events",
    "insurance_audit_events",
)
CARE_SETTING_AUDIT_EVENT_FK_INDEXED_TABLES = (
    "clinical_audit_events",
    "ed_audit_events",
    "surgery_audit_events",
)
ANCILLARY_AUDIT_EVENT_FK_INDEXED_TABLES = (
    "lab_audit_events",
    "imaging_audit_events",
)
PHARMACY_AUDIT_EVENT_FK_INDEXED_TABLES = ("pharmacy_audit_events",)
INVENTORY_AUDIT_EVENT_FK_INDEXED_TABLES = ("inventory_audit_events",)
USER_DEFAULT_HOSPITAL_MEMBERSHIP_INDEX = "uq_user_hospital_memberships_one_default"
VISIT_APPOINTMENT_UNIQUE_INDEX = "uq_visits_hospital_appointment_not_null"
STOCK_LOT_IDENTITY_CONSTRAINT = "uq_inventory_stock_lot_identity"
AI_TENANT_IDENTITY_CONSTRAINTS = (
    ("ai_assistant_sessions", "uq_ai_assistant_sessions_hospital_identity"),
    ("ai_assistant_messages", "uq_ai_assistant_messages_hospital_identity"),
    ("ai_suggestions", "uq_ai_suggestions_hospital_identity"),
    ("ai_audit_events", "uq_ai_audit_events_hospital_identity"),
)
AI_NOTIFICATION_TENANT_FK_CONSTRAINTS = (
    (
        "ai_assistant_sessions",
        "fk_tenant_ai_assistant_sessions_patient_id",
        ("hospital_id", "patient_id"),
        "patients",
        ("hospital_id", "id"),
    ),
    (
        "ai_assistant_messages",
        "fk_tenant_ai_assistant_messages_session_id",
        ("hospital_id", "session_id"),
        "ai_assistant_sessions",
        ("hospital_id", "id"),
    ),
    (
        "ai_suggestions",
        "fk_tenant_ai_suggestions_session_id",
        ("hospital_id", "session_id"),
        "ai_assistant_sessions",
        ("hospital_id", "id"),
    ),
    (
        "ai_suggestions",
        "fk_tenant_ai_suggestions_message_id",
        ("hospital_id", "message_id"),
        "ai_assistant_messages",
        ("hospital_id", "id"),
    ),
    (
        "ai_suggestions",
        "fk_tenant_ai_suggestions_patient_id",
        ("hospital_id", "patient_id"),
        "patients",
        ("hospital_id", "id"),
    ),
    (
        "ai_audit_events",
        "fk_tenant_ai_audit_events_session_id",
        ("hospital_id", "session_id"),
        "ai_assistant_sessions",
        ("hospital_id", "id"),
    ),
    (
        "ai_audit_events",
        "fk_tenant_ai_audit_events_suggestion_id",
        ("hospital_id", "suggestion_id"),
        "ai_suggestions",
        ("hospital_id", "id"),
    ),
    (
        "ai_audit_events",
        "fk_tenant_ai_audit_events_patient_id",
        ("hospital_id", "patient_id"),
        "patients",
        ("hospital_id", "id"),
    ),
)
AI_NOTIFICATION_MEMBERSHIP_FK_CONSTRAINTS = (
    (
        "ai_assistant_sessions",
        "fk_tenant_ai_assistant_sessions_requesting_user_id",
        ("hospital_id", "requesting_user_id"),
    ),
    (
        "ai_suggestions",
        "fk_tenant_ai_suggestions_requesting_user_id",
        ("hospital_id", "requesting_user_id"),
    ),
    ("ai_suggestions", "fk_tenant_ai_suggestions_accepted_by_id", ("hospital_id", "accepted_by_id")),
    ("ai_suggestions", "fk_tenant_ai_suggestions_rejected_by_id", ("hospital_id", "rejected_by_id")),
    ("ai_audit_events", "fk_tenant_ai_audit_events_actor_id", ("hospital_id", "actor_id")),
    ("notifications", "fk_tenant_notifications_target_user_id", ("hospital_id", "target_user_id")),
    ("notifications", "fk_tenant_notifications_created_by_id", ("hospital_id", "created_by_id")),
)
MODULE_AUDIT_TENANT_FK_CONSTRAINTS = (
    ("billing_audit_events", "fk_tenant_billing_audit_events_patient_id", ("hospital_id", "patient_id"), "patients"),
    (
        "billing_audit_events",
        "fk_tenant_billing_audit_events_invoice_id",
        ("hospital_id", "invoice_id"),
        "billing_invoices",
    ),
    (
        "billing_audit_events",
        "fk_tenant_billing_audit_events_payment_id",
        ("hospital_id", "payment_id"),
        "billing_payments",
    ),
    (
        "insurance_audit_events",
        "fk_tenant_insurance_audit_events_patient_id",
        ("hospital_id", "patient_id"),
        "patients",
    ),
    (
        "insurance_audit_events",
        "fk_tenant_insurance_audit_events_claim_id",
        ("hospital_id", "claim_id"),
        "insurance_claims",
    ),
    (
        "insurance_audit_events",
        "fk_tenant_insurance_audit_events_policy_id",
        ("hospital_id", "policy_id"),
        "patient_insurance_policies",
    ),
    ("lab_audit_events", "fk_tenant_lab_audit_events_patient_id", ("hospital_id", "patient_id"), "patients"),
    ("lab_audit_events", "fk_tenant_lab_audit_events_order_id", ("hospital_id", "order_id"), "lab_orders"),
    (
        "lab_audit_events",
        "fk_tenant_lab_audit_events_specimen_id",
        ("hospital_id", "specimen_id"),
        "lab_specimens",
    ),
    ("lab_audit_events", "fk_tenant_lab_audit_events_result_id", ("hospital_id", "result_id"), "lab_results"),
    ("imaging_audit_events", "fk_tenant_imaging_audit_events_patient_id", ("hospital_id", "patient_id"), "patients"),
    (
        "imaging_audit_events",
        "fk_tenant_imaging_audit_events_order_id",
        ("hospital_id", "order_id"),
        "imaging_orders",
    ),
    (
        "imaging_audit_events",
        "fk_tenant_imaging_audit_events_report_id",
        ("hospital_id", "report_id"),
        "imaging_reports",
    ),
    (
        "imaging_audit_events",
        "fk_tenant_imaging_audit_events_critical_finding_id",
        ("hospital_id", "critical_finding_id"),
        "imaging_critical_findings",
    ),
    (
        "pharmacy_audit_events",
        "fk_tenant_pharmacy_audit_events_patient_id",
        ("hospital_id", "patient_id"),
        "patients",
    ),
    (
        "pharmacy_audit_events",
        "fk_tenant_pharmacy_audit_events_order_id",
        ("hospital_id", "order_id"),
        "pharmacy_medication_orders",
    ),
    (
        "pharmacy_audit_events",
        "fk_tenant_pharmacy_audit_events_medication_id",
        ("hospital_id", "medication_id"),
        "pharmacy_medication_catalog",
    ),
    (
        "pharmacy_audit_events",
        "fk_tenant_pharmacy_audit_events_warning_id",
        ("hospital_id", "warning_id"),
        "pharmacy_medication_warnings",
    ),
    (
        "pharmacy_audit_events",
        "fk_tenant_pharmacy_audit_events_dispense_id",
        ("hospital_id", "dispense_id"),
        "pharmacy_medication_dispenses",
    ),
    (
        "pharmacy_audit_events",
        "fk_tenant_pharmacy_audit_events_administration_id",
        ("hospital_id", "administration_id"),
        "pharmacy_medication_administrations",
    ),
    (
        "inventory_audit_events",
        "fk_tenant_inventory_audit_events_item_id",
        ("hospital_id", "item_id"),
        "inventory_items",
    ),
    (
        "inventory_audit_events",
        "fk_tenant_inventory_audit_events_stock_lot_id",
        ("hospital_id", "stock_lot_id"),
        "inventory_stock_lots",
    ),
    (
        "inventory_audit_events",
        "fk_tenant_inventory_audit_events_movement_id",
        ("hospital_id", "movement_id"),
        "inventory_stock_movements",
    ),
    (
        "inventory_audit_events",
        "fk_tenant_inventory_audit_events_purchase_order_id",
        ("hospital_id", "purchase_order_id"),
        "inventory_purchase_orders",
    ),
    (
        "inventory_audit_events",
        "fk_tenant_inventory_audit_events_transfer_id",
        ("hospital_id", "transfer_id"),
        "inventory_stock_transfers",
    ),
    (
        "inventory_audit_events",
        "fk_tenant_inventory_audit_events_vendor_id",
        ("hospital_id", "vendor_id"),
        "inventory_vendors",
    ),
    (
        "inpatient_audit_events",
        "fk_tenant_inpatient_audit_events_admission_id",
        ("hospital_id", "admission_id"),
        "inpatient_admissions",
    ),
    ("inpatient_audit_events", "fk_tenant_inpatient_audit_events_patient_id", ("hospital_id", "patient_id"), "patients"),
    (
        "inpatient_audit_events",
        "fk_tenant_inpatient_audit_events_ward_id",
        ("hospital_id", "ward_id"),
        "inpatient_wards",
    ),
    (
        "inpatient_audit_events",
        "fk_tenant_inpatient_audit_events_bed_id",
        ("hospital_id", "bed_id"),
        "inpatient_beds",
    ),
    ("ed_audit_events", "fk_tenant_ed_audit_events_encounter_id", ("hospital_id", "encounter_id"), "ed_encounters"),
    ("ed_audit_events", "fk_tenant_ed_audit_events_patient_id", ("hospital_id", "patient_id"), "patients"),
    ("ed_audit_events", "fk_tenant_ed_audit_events_department_id", ("hospital_id", "department_id"), "departments"),
    ("surgery_audit_events", "fk_tenant_surgery_audit_events_case_id", ("hospital_id", "case_id"), "surgical_cases"),
    ("surgery_audit_events", "fk_tenant_surgery_audit_events_patient_id", ("hospital_id", "patient_id"), "patients"),
    (
        "surgery_audit_events",
        "fk_tenant_surgery_audit_events_department_id",
        ("hospital_id", "department_id"),
        "departments",
    ),
    ("clinical_audit_events", "fk_tenant_clinical_audit_events_patient_id", ("hospital_id", "patient_id"), "patients"),
    ("clinical_audit_events", "fk_tenant_clinical_audit_events_visit_id", ("hospital_id", "visit_id"), "visits"),
    (
        "clinical_audit_events",
        "fk_tenant_clinical_audit_events_admission_id",
        ("hospital_id", "admission_id"),
        "inpatient_admissions",
    ),
)
MODULE_AUDIT_MEMBERSHIP_FK_CONSTRAINTS = (
    ("billing_audit_events", "fk_tenant_billing_audit_events_actor_id", ("hospital_id", "actor_id")),
    ("insurance_audit_events", "fk_tenant_insurance_audit_events_actor_id", ("hospital_id", "actor_id")),
    ("lab_audit_events", "fk_tenant_lab_audit_events_actor_id", ("hospital_id", "actor_id")),
    ("imaging_audit_events", "fk_tenant_imaging_audit_events_actor_id", ("hospital_id", "actor_id")),
    ("pharmacy_audit_events", "fk_tenant_pharmacy_audit_events_actor_id", ("hospital_id", "actor_id")),
    ("inventory_audit_events", "fk_tenant_inventory_audit_events_actor_id", ("hospital_id", "actor_id")),
    ("inpatient_audit_events", "fk_tenant_inpatient_audit_events_actor_id", ("hospital_id", "actor_id")),
    ("ed_audit_events", "fk_tenant_ed_audit_events_actor_id", ("hospital_id", "actor_id")),
    ("surgery_audit_events", "fk_tenant_surgery_audit_events_actor_id", ("hospital_id", "actor_id")),
    ("clinical_audit_events", "fk_tenant_clinical_audit_events_actor_id", ("hospital_id", "actor_id")),
)
USER_NOTIFICATION_STATE_FK_CONSTRAINTS = (
    (
        "fk_user_notification_states_hospital_id_hospitals",
        ("hospital_id",),
        "hospitals",
        ("id",),
    ),
    (
        "fk_tenant_user_notification_states_notification_id",
        ("hospital_id", "notification_id"),
        "notifications",
        ("hospital_id", "id"),
    ),
)
USER_NOTIFICATION_STATE_MEMBERSHIP_FK_CONSTRAINTS = (
    ("fk_tenant_user_notification_states_user_id", ("hospital_id", "user_id")),
)
MODULE_AUDIT_EVENT_TABLES = (
    "billing_audit_events",
    "insurance_audit_events",
    "lab_audit_events",
    "imaging_audit_events",
    "pharmacy_audit_events",
    "inventory_audit_events",
    "inpatient_audit_events",
    "ed_audit_events",
    "surgery_audit_events",
    "clinical_audit_events",
    "ai_audit_events",
)
STANDARD_MODULE_AUDIT_EVENT_TABLES = tuple(
    table_name for table_name in MODULE_AUDIT_EVENT_TABLES if table_name != "ai_audit_events"
)

TENANT_LEADING_INDEXES = {
    "patients": {
        "ix_patients_hospital_deleted_created": ("hospital_id", "is_deleted", "created_at"),
        "ix_patients_hospital_deleted_status_created": (
            "hospital_id",
            "is_deleted",
            "status",
            "created_at",
        ),
    },
    "appointments": {
        "ix_appointments_hospital_datetime": ("hospital_id", "appointment_datetime"),
        "ix_appointments_hospital_doctor_datetime": (
            "hospital_id",
            "doctor_id",
            "appointment_datetime",
        ),
        "ix_appointments_hospital_status_datetime": (
            "hospital_id",
            "status",
            "appointment_datetime",
        ),
    },
    "visits": {
        "ix_visits_hospital_admitted_created": ("hospital_id", "admitted_at", "created_at"),
        "ix_visits_hospital_status_admitted_created": (
            "hospital_id",
            "status",
            "admitted_at",
            "created_at",
        ),
        "ix_visits_hospital_patient_admitted": ("hospital_id", "patient_id", "admitted_at"),
        "ix_visits_hospital_doctor_status_admitted": (
            "hospital_id",
            "attending_doctor_id",
            "status",
            "admitted_at",
        ),
        "ix_visits_hospital_department_status_admitted": (
            "hospital_id",
            "department_id",
            "status",
            "admitted_at",
        ),
    },
    "billing_invoices": {
        "ix_billing_invoices_hospital_created": ("hospital_id", "created_at"),
        "ix_billing_invoices_hospital_status_created": ("hospital_id", "status", "created_at"),
        "ix_billing_invoices_hospital_patient_created": ("hospital_id", "patient_id", "created_at"),
    },
    "patient_insurance_policies": {
        "ix_patient_insurance_policies_hospital_status_created": (
            "hospital_id",
            "status",
            "created_at",
        ),
        "ix_patient_insurance_policies_hospital_patient_created": (
            "hospital_id",
            "patient_id",
            "created_at",
        ),
    },
    "insurance_authorizations": {
        "ix_insurance_authorizations_hospital_status_created": (
            "hospital_id",
            "status",
            "created_at",
        ),
        "ix_insurance_authorizations_hospital_patient_created": (
            "hospital_id",
            "patient_id",
            "created_at",
        ),
    },
    "insurance_claims": {
        "ix_insurance_claims_hospital_status_created": ("hospital_id", "status", "created_at"),
        "ix_insurance_claims_hospital_patient_created": ("hospital_id", "patient_id", "created_at"),
    },
    "audit_logs": {
        "ix_audit_logs_hospital_created": ("hospital_id", "created_at"),
        "ix_audit_logs_hospital_entity_created": (
            "hospital_id",
            "entity_type",
            "entity_id",
            "created_at",
        ),
    },
    "billing_audit_events": {
        "ix_billing_audit_events_hospital_created": ("hospital_id", "created_at"),
        "ix_billing_audit_events_hospital_entity_created": (
            "hospital_id",
            "entity_type",
            "entity_id",
            "created_at",
        ),
    },
    "insurance_audit_events": {
        "ix_insurance_audit_events_hospital_created": ("hospital_id", "created_at"),
        "ix_insurance_audit_events_hospital_entity_created": (
            "hospital_id",
            "entity_type",
            "entity_id",
            "created_at",
        ),
    },
    "notifications": {
        "ix_notifications_hospital_target_user_created": (
            "hospital_id",
            "target_user_id",
            "created_at",
        ),
    },
    "user_notification_states": {
        "ix_user_notification_states_hospital_user_read": ("hospital_id", "user_id", "read_at"),
        "ix_user_notification_states_hospital_user_archived": ("hospital_id", "user_id", "archived_at"),
        "ix_user_notification_states_hospital_user_dismissed": ("hospital_id", "user_id", "dismissed_at"),
        "ix_user_notification_states_hospital_notification": ("hospital_id", "notification_id"),
    },
    "activity_events": {
        "ix_activity_events_hospital_module_created": (
            "hospital_id",
            "source_module",
            "created_at",
        ),
        "ix_activity_events_hospital_entity_created": (
            "hospital_id",
            "source_entity_type",
            "source_entity_id",
            "created_at",
        ),
    },
    "notification_outbox": {
        "ix_notification_outbox_hospital_status_next_attempt_created": (
            "hospital_id",
            "status",
            "next_attempt_at",
            "created_at",
        ),
    },
}


def test_alembic_has_single_expected_head() -> None:
    config = Config(str(BACKEND_ROOT / "alembic.ini"))
    script = ScriptDirectory.from_config(config)

    assert script.get_heads() == [EXPECTED_HEAD]


def test_billing_tariff_schema_has_tenant_constraints_nullable_snapshots_and_triggers() -> None:
    database_url = _test_database_url()
    _upgrade_test_database(database_url)
    engine = create_engine(database_url, pool_pre_ping=True)
    try:
        inspector = inspect(engine)
        for table_name in (
            "billing_service_catalog_items",
            "billing_tariff_plans",
            "billing_tariff_rates",
        ):
            assert table_name in inspector.get_table_names()

        line_columns = {column["name"]: column for column in inspector.get_columns("billing_line_items")}
        for column_name in (
            "service_catalog_item_id",
            "tariff_plan_id",
            "tariff_rate_id",
            "catalog_code_snapshot",
            "catalog_name_snapshot",
            "tariff_code_snapshot",
            "tariff_version_snapshot",
            "tariff_effective_from_snapshot",
        ):
            assert line_columns[column_name]["nullable"] is True

        rate_fks = {tuple(fk["constrained_columns"]) for fk in inspector.get_foreign_keys("billing_tariff_rates")}
        assert ("hospital_id", "tariff_plan_id") in rate_fks
        assert ("hospital_id", "catalog_item_id") in rate_fks
        line_fks = {tuple(fk["constrained_columns"]) for fk in inspector.get_foreign_keys("billing_line_items")}
        assert ("hospital_id", "service_catalog_item_id") in line_fks
        assert ("hospital_id", "tariff_plan_id") in line_fks
        assert ("hospital_id", "tariff_rate_id") in line_fks

        with engine.connect() as connection:
            triggers = set(
                connection.execute(
                    text(
                        "select tgname from pg_trigger "
                        "where not tgisinternal and tgname in "
                        "('trg_billing_tariff_rates_immutable', 'trg_billing_tariff_rates_no_overlap', "
                        "'trg_billing_line_items_draft_mutation_only')"
                    )
                ).scalars()
            )
        assert triggers == {
            "trg_billing_tariff_rates_immutable",
            "trg_billing_tariff_rates_no_overlap",
            "trg_billing_line_items_draft_mutation_only",
        }
    finally:
        engine.dispose()


def test_billing_tariff_database_enforces_tenant_scope_versions_and_published_immutability() -> None:
    database_url = _test_database_url()
    _upgrade_test_database(database_url)
    engine = create_engine(database_url, pool_pre_ping=True)
    hospital_a_id = uuid4()
    hospital_b_id = uuid4()
    try:
        with Session(engine) as session:
            session.add_all(
                [
                    Hospital(
                        id=hospital_a_id,
                        name=f"Tariff tenant A {hospital_a_id}",
                        short_name="Tariff A",
                        timezone="UTC",
                        country="AZ",
                        is_active=True,
                    ),
                    Hospital(
                        id=hospital_b_id,
                        name=f"Tariff tenant B {hospital_b_id}",
                        short_name="Tariff B",
                        timezone="UTC",
                        country="AZ",
                        is_active=True,
                    ),
                ]
            )
            session.flush()
            item_a = ServiceCatalogItem(
                hospital_id=hospital_a_id,
                code="CONSULT",
                name="Consultation A",
                revenue_category="consultation",
                item_type="service",
                is_active=True,
            )
            item_b = ServiceCatalogItem(
                hospital_id=hospital_b_id,
                code="CONSULT",
                name="Consultation B",
                revenue_category="consultation",
                item_type="service",
                is_active=True,
            )
            plan = TariffPlan(
                hospital_id=hospital_a_id,
                code="SELF-PAY",
                name="Self pay",
                currency="AZN",
                state="active",
            )
            session.add_all([item_a, item_b, plan])
            session.flush()
            rate = TariffRate(
                hospital_id=hospital_a_id,
                tariff_plan_id=plan.id,
                catalog_item_id=item_a.id,
                version=1,
                effective_from=datetime(2026, 1, 1, tzinfo=timezone.utc),
                unit_price=Decimal("100.00"),
                state="published",
            )
            session.add(rate)
            session.commit()

            rate.unit_price = Decimal("101.00")
            with pytest.raises(DBAPIError, match="financial fields are immutable"):
                session.commit()
            session.rollback()

            overlapping = TariffRate(
                hospital_id=hospital_a_id,
                tariff_plan_id=plan.id,
                catalog_item_id=item_a.id,
                version=2,
                effective_from=datetime(2026, 6, 1, tzinfo=timezone.utc),
                unit_price=Decimal("125.00"),
                state="published",
            )
            session.add(overlapping)
            with pytest.raises(DBAPIError, match="cannot overlap"):
                session.commit()
            session.rollback()

            cross_tenant = TariffRate(
                hospital_id=hospital_a_id,
                tariff_plan_id=plan.id,
                catalog_item_id=item_b.id,
                version=2,
                effective_from=datetime(2027, 1, 1, tzinfo=timezone.utc),
                unit_price=Decimal("125.00"),
                state="draft",
            )
            session.add(cross_tenant)
            with pytest.raises(IntegrityError):
                session.commit()
            session.rollback()
    finally:
        engine.dispose()


def test_billing_tariff_repository_resolves_only_the_effective_published_version() -> None:
    database_url = _test_database_url()
    _upgrade_test_database(database_url)
    engine = create_engine(database_url, pool_pre_ping=True)
    hospital_id = uuid4()
    other_hospital_id = uuid4()
    try:
        with Session(engine) as session:
            session.add_all(
                [
                    Hospital(
                        id=hospital_id,
                        name=f"Resolution tenant {hospital_id}",
                        short_name="Resolution",
                        timezone="UTC",
                        country="AZ",
                        is_active=True,
                    ),
                    Hospital(
                        id=other_hospital_id,
                        name=f"Other resolution tenant {other_hospital_id}",
                        short_name="Other",
                        timezone="UTC",
                        country="AZ",
                        is_active=True,
                    ),
                ]
            )
            session.flush()
            item = ServiceCatalogItem(
                hospital_id=hospital_id,
                code="VERSIONED",
                name="Versioned service",
                revenue_category="consultation",
                item_type="service",
                is_active=True,
            )
            other_item = ServiceCatalogItem(
                hospital_id=other_hospital_id,
                code="VERSIONED",
                name="Other tenant service",
                revenue_category="consultation",
                item_type="service",
                is_active=True,
            )
            future_item = ServiceCatalogItem(
                hospital_id=hospital_id,
                code="FUTURE",
                name="Future service",
                revenue_category="consultation",
                item_type="service",
                is_active=True,
            )
            plan = TariffPlan(
                hospital_id=hospital_id,
                code="VERSIONED-PLAN",
                name="Versioned plan",
                currency="AZN",
                state="active",
            )
            session.add_all([item, other_item, future_item, plan])
            session.flush()
            first = TariffRate(
                hospital_id=hospital_id,
                tariff_plan_id=plan.id,
                catalog_item_id=item.id,
                version=1,
                effective_from=datetime(2026, 1, 1, tzinfo=timezone.utc),
                effective_to=datetime(2026, 7, 1, tzinfo=timezone.utc),
                unit_price=Decimal("100.00"),
                state="published",
            )
            second = TariffRate(
                hospital_id=hospital_id,
                tariff_plan_id=plan.id,
                catalog_item_id=item.id,
                version=2,
                effective_from=datetime(2026, 7, 1, tzinfo=timezone.utc),
                unit_price=Decimal("125.00"),
                state="published",
            )
            ignored_draft = TariffRate(
                hospital_id=hospital_id,
                tariff_plan_id=plan.id,
                catalog_item_id=item.id,
                version=3,
                effective_from=datetime(2026, 1, 1, tzinfo=timezone.utc),
                unit_price=Decimal("999.00"),
                state="draft",
            )
            ignored_retired = TariffRate(
                hospital_id=hospital_id,
                tariff_plan_id=plan.id,
                catalog_item_id=item.id,
                version=4,
                effective_from=datetime(2025, 1, 1, tzinfo=timezone.utc),
                unit_price=Decimal("80.00"),
                state="retired",
            )
            future = TariffRate(
                hospital_id=hospital_id,
                tariff_plan_id=plan.id,
                catalog_item_id=future_item.id,
                version=1,
                effective_from=datetime(2027, 1, 1, tzinfo=timezone.utc),
                unit_price=Decimal("200.00"),
                state="published",
            )
            session.add_all([first, second, ignored_draft, ignored_retired, future])
            session.commit()
            set_session_tenant(session, hospital_id)
            repository = BillingRepository(session)

            june = repository.resolve_published_rate(
                tariff_plan_id=plan.id,
                catalog_item_id=item.id,
                service_at=datetime(2026, 6, 30, tzinfo=timezone.utc),
            )
            july = repository.resolve_published_rate(
                tariff_plan_id=plan.id,
                catalog_item_id=item.id,
                service_at=datetime(2026, 7, 1, tzinfo=timezone.utc),
            )
            before_future = repository.resolve_published_rate(
                tariff_plan_id=plan.id,
                catalog_item_id=future_item.id,
                service_at=datetime(2026, 12, 31, tzinfo=timezone.utc),
            )
            cross_tenant = repository.resolve_published_rate(
                tariff_plan_id=plan.id,
                catalog_item_id=other_item.id,
                service_at=datetime(2026, 7, 1, tzinfo=timezone.utc),
            )

            assert [rate.id for rate in june] == [first.id]
            assert [rate.id for rate in july] == [second.id]
            assert before_future == []
            assert cross_tenant == []
    finally:
        engine.dispose()


def test_integration_migration_upgrades_downgrades_and_restores_single_head() -> None:
    database_url = _test_database_url()
    config = Config(str(BACKEND_ROOT / "alembic.ini"))
    os.environ["ALEMBIC_DATABASE_URL"] = database_url
    command.upgrade(config, "head")
    engine = create_engine(database_url, pool_pre_ping=True)
    integration_tables = {
        "integration_connections",
        "integration_sync_runs",
        "integration_staged_records",
        "integration_crosswalks",
        "integration_checkpoints",
        "integration_reconciliations",
    }
    try:
        assert integration_tables.issubset(set(inspect(engine).get_table_names()))
        running_index = next(
            index
            for index in inspect(engine).get_indexes("integration_sync_runs")
            if index["name"] == "uq_integration_sync_runs_hospital_source_running"
        )
        assert running_index["unique"] is True
        assert tuple(running_index["column_names"]) == ("hospital_id", "source_connection_id")
        command.downgrade(config, "202608100004")
        assert "uq_integration_sync_runs_hospital_source_running" not in {
            index["name"] for index in inspect(engine).get_indexes("integration_sync_runs")
        }
        command.downgrade(config, "202608100003")
        assert integration_tables.isdisjoint(set(inspect(engine).get_table_names()))
    finally:
        command.upgrade(config, "head")
        engine.dispose()

    assert ScriptDirectory.from_config(config).get_heads() == [EXPECTED_HEAD]


def test_integration_schema_has_composite_ownership_and_append_only_trigger() -> None:
    database_url = _test_database_url()
    _upgrade_test_database(database_url)
    engine = create_engine(database_url, pool_pre_ping=True)
    try:
        inspector = inspect(engine)
        for table_name in (
            "integration_sync_runs",
            "integration_staged_records",
            "integration_crosswalks",
            "integration_checkpoints",
            "integration_reconciliations",
        ):
            source_fks = {
                tuple(fk["constrained_columns"])
                for fk in inspector.get_foreign_keys(table_name)
            }
            assert ("hospital_id", "source_connection_id") in source_fks

        for table_name in ("integration_staged_records", "integration_reconciliations"):
            run_fks = {
                tuple(fk["constrained_columns"])
                for fk in inspector.get_foreign_keys(table_name)
            }
            assert ("hospital_id", "sync_run_id") in run_fks
            assert ("hospital_id", "sync_run_id", "source_connection_id") in run_fks

        checkpoint_fks = {
            tuple(fk["constrained_columns"])
            for fk in inspector.get_foreign_keys("integration_checkpoints")
        }
        assert ("hospital_id", "last_successful_run_id", "source_connection_id") in checkpoint_fks

        successor_fks = {
            tuple(fk["constrained_columns"])
            for fk in inspector.get_foreign_keys("integration_crosswalks")
        }
        assert ("hospital_id", "successor_crosswalk_id") in successor_fks
        assert (
            "hospital_id",
            "successor_crosswalk_id",
            "source_connection_id",
            "entity_type",
        ) in successor_fks

        with engine.connect() as connection:
            triggers = set(
                connection.execute(
                    text(
                        "select tgname from pg_trigger "
                        "where not tgisinternal and tgname = 'trg_integration_staged_records_immutable'"
                    )
                ).scalars()
            )
        assert triggers == {"trg_integration_staged_records_immutable"}
        with engine.connect() as connection:
            running_index_definition = connection.execute(
                text(
                    "select indexdef from pg_indexes "
                    "where schemaname = current_schema() "
                    "and tablename = 'integration_sync_runs' "
                    "and indexname = 'uq_integration_sync_runs_hospital_source_running'"
                )
            ).scalar_one()
        assert "UNIQUE INDEX" in running_index_definition
        assert "(hospital_id, source_connection_id)" in running_index_definition
        assert "WHERE ((state)::text = 'running'::text)" in running_index_definition
    finally:
        engine.dispose()


def test_integration_service_is_tenant_safe_idempotent_stable_and_reconcilable() -> None:
    database_url = _test_database_url()
    _upgrade_test_database(database_url)
    engine = create_engine(database_url, pool_pre_ping=True)
    hospital_a_id = uuid4()
    hospital_b_id = uuid4()
    source_a_id = uuid4()
    source_b_id = uuid4()
    backdated_at = datetime(2025, 12, 31, tzinfo=timezone.utc)
    opaque_cursor_one = "opaque:vendor-token:not-interpreted:1"
    opaque_cursor_three = "opaque:vendor-token:not-interpreted:3"
    staged_id = None
    run_one_id = None
    try:
        with Session(engine) as session:
            session.add_all(
                [
                    Hospital(
                        id=hospital_a_id,
                        name=f"Integration tenant A {hospital_a_id}",
                        short_name="Integration A",
                        timezone="UTC",
                        country="AZ",
                        is_active=True,
                    ),
                    Hospital(
                        id=hospital_b_id,
                        name=f"Integration tenant B {hospital_b_id}",
                        short_name="Integration B",
                        timezone="UTC",
                        country="AZ",
                        is_active=True,
                    ),
                    IntegrationConnection(
                        id=source_a_id,
                        hospital_id=hospital_a_id,
                        source_system="promis",
                        source_instance_id="synthetic-a",
                        mode="read_only",
                        state="enabled",
                        environment="sandbox",
                        credential_reference="ref:integrations/promis/synthetic-a",
                    ),
                    IntegrationConnection(
                        id=source_b_id,
                        hospital_id=hospital_b_id,
                        source_system="promis",
                        source_instance_id="synthetic-b",
                        mode="read_only",
                        state="enabled",
                        environment="sandbox",
                    ),
                ]
            )
            session.commit()

            set_session_tenant(session, hospital_a_id)
            service = IntegrationService(session)
            run_one = service.begin_sync_run(
                source_a_id,
                BeginSyncRun(mode=SyncMode.full, requested_domains=["patients"]),
                actor_id=None,
            )
            run_one_id = run_one.id
            record = StageRecordInput(
                entity_type="patients",
                external_record_id="synthetic-patient-1",
                record_identity="patient-1:version-1",
                source_version="1",
                source_event_id="synthetic-event-1",
                source_updated_at=backdated_at,
                payload={"synthetic": True, "display_code": "SYN-001"},
            )
            first = service.stage_record(run_one.id, record)
            replay = service.stage_record(run_one.id, record)
            staged_id = first.record.id

            assert replay.duplicate is True
            assert replay.record.id == first.record.id
            assert run_one.received_count == 2
            assert run_one.duplicate_count == 1

            with pytest.raises(HTTPException, match="conflicting content") as conflict:
                service.stage_record(
                    run_one.id,
                    StageRecordInput(
                        entity_type="patients",
                        external_record_id="synthetic-patient-1",
                        record_identity="patient-1:version-conflict",
                        source_event_id="synthetic-event-1",
                        payload={"synthetic": True, "display_code": "CONFLICT"},
                    ),
                )
            assert conflict.value.status_code == 409

            service.mark_staged_record(first.record.id, ProcessingStatus.accepted)
            reconciliation = ReconciliationInput(
                source_count=1,
                imported_count=1,
                source_amount_total=Decimal("100.0000"),
                imported_amount_total=Decimal("100.0000"),
            )
            checkpoint_one = service.complete_domain(
                run_one.id,
                CompleteDomain(
                    entity_type="patients",
                    success=True,
                    checkpoint=opaque_cursor_one,
                    source_watermark_at=backdated_at,
                    reconciliation=reconciliation,
                ),
            )
            assert checkpoint_one is not None
            assert checkpoint_one.cursor == opaque_cursor_one
            service.complete_sync_run(run_one.id, CompleteSyncRun(state=SyncState.success))

            target_one = uuid4()
            mapping = service.create_crosswalk(
                source_a_id,
                CrosswalkCreate(
                    entity_type="patients",
                    external_id="synthetic-patient-1",
                    target_id=target_one,
                ),
                actor_id=None,
            )
            same_mapping = service.create_crosswalk(
                source_a_id,
                CrosswalkCreate(
                    entity_type="patients",
                    external_id="synthetic-patient-1",
                    target_id=target_one,
                ),
                actor_id=None,
            )
            assert same_mapping.id == mapping.id
            with pytest.raises(HTTPException, match="silently remapped"):
                service.create_crosswalk(
                    source_a_id,
                    CrosswalkCreate(
                        entity_type="patients",
                        external_id="synthetic-patient-1",
                        target_id=uuid4(),
                    ),
                    actor_id=None,
                )
            successor = service.create_crosswalk(
                source_a_id,
                CrosswalkCreate(
                    entity_type="patients",
                    external_id="synthetic-patient-survivor",
                    target_id=uuid4(),
                ),
                actor_id=None,
            )
            merged = service.record_merge(mapping.id, successor.id, actor_id=None)
            assert merged.state == "merged"
            assert merged.successor_crosswalk_id == successor.id
            assert merged.target_id == target_one

            run_two = service.begin_sync_run(
                source_a_id,
                BeginSyncRun(mode=SyncMode.incremental, requested_domains=["patients"]),
                actor_id=None,
            )
            discrepancy = ReconciliationInput(
                source_count=10,
                imported_count=9,
                source_amount_total=Decimal("100.0000"),
                imported_amount_total=Decimal("90.0000"),
            )
            assert (
                service.complete_domain(
                    run_two.id,
                    CompleteDomain(
                        entity_type="patients",
                        success=False,
                        reconciliation=discrepancy,
                    ),
                )
                is None
            )
            checkpoint_after_failure = service.repository.get_checkpoint(
                source_connection_id=source_a_id,
                entity_type="patients",
            )
            assert checkpoint_after_failure is not None
            assert checkpoint_after_failure.cursor == opaque_cursor_one
            assert checkpoint_after_failure.last_successful_run_id == run_one.id
            failed_reconciliation = service.repository.get_reconciliation(
                run_id=run_two.id,
                entity_type="patients",
            )
            assert failed_reconciliation is not None
            assert failed_reconciliation.count_difference == 1
            assert failed_reconciliation.amount_difference == Decimal("10.0000")
            service.complete_sync_run(run_two.id, CompleteSyncRun(state=SyncState.failure))

            run_three = service.begin_sync_run(
                source_a_id,
                BeginSyncRun(mode=SyncMode.incremental, requested_domains=["patients"]),
                actor_id=None,
            )
            cross_run_replay = service.stage_record(run_three.id, record)
            assert cross_run_replay.duplicate is True
            correction = service.stage_record(
                run_three.id,
                StageRecordInput(
                    entity_type="patients",
                    external_record_id="synthetic-patient-1",
                    record_identity="patient-1:backdated-correction",
                    source_version="2",
                    source_event_id="synthetic-event-2",
                    source_updated_at=backdated_at,
                    payload={"synthetic": True, "display_code": "SYN-001-CORRECTED"},
                ),
            )
            service.mark_staged_record(correction.record.id, ProcessingStatus.accepted)
            checkpoint_three = service.complete_domain(
                run_three.id,
                CompleteDomain(
                    entity_type="patients",
                    success=True,
                    checkpoint=opaque_cursor_three,
                    source_watermark_at=backdated_at,
                    reconciliation=ReconciliationInput(source_count=2, imported_count=2),
                ),
            )
            assert checkpoint_three is not None
            assert checkpoint_three.cursor == opaque_cursor_three
            service.complete_sync_run(run_three.id, CompleteSyncRun(state=SyncState.success))
            session.commit()

        with Session(engine) as other_tenant_session:
            set_session_tenant(other_tenant_session, hospital_b_id)
            other_repository = IntegrationRepository(other_tenant_session)
            assert other_repository.get_connection(source_a_id) is None
            with pytest.raises(HTTPException) as missing_source:
                IntegrationService(other_tenant_session).begin_sync_run(
                    source_a_id,
                    BeginSyncRun(mode=SyncMode.full, requested_domains=["patients"]),
                    actor_id=None,
                )
            assert missing_source.value.status_code == 404

        assert staged_id is not None
        with engine.begin() as connection:
            connection.execute(
                text(
                    "update integration_staged_records "
                    "set processing_status = 'rejected', rejection_classification = 'processing_error' "
                    "where id = :record_id"
                ),
                {"record_id": staged_id},
            )
        with pytest.raises(DBAPIError, match="source data is immutable"):
            with engine.begin() as connection:
                connection.execute(
                    text("update integration_staged_records set payload = '{\"synthetic\": false}' where id = :id"),
                    {"id": staged_id},
                )
        with pytest.raises(DBAPIError, match="append-only"):
            with engine.begin() as connection:
                connection.execute(
                    text("delete from integration_staged_records where id = :id"),
                    {"id": staged_id},
                )

        assert run_one_id is not None
        with Session(engine) as unscoped_session:
            unscoped_session.add(
                IntegrationStagedRecord(
                    hospital_id=hospital_a_id,
                    source_connection_id=source_b_id,
                    sync_run_id=run_one_id,
                    entity_type="patients",
                    external_record_id="cross-tenant",
                    record_identity="cross-tenant-identity",
                    payload_hash="0" * 64,
                    payload={"synthetic": True},
                    processing_status="pending",
                )
            )
            with pytest.raises(IntegrityError):
                unscoped_session.commit()
            unscoped_session.rollback()

        with Session(engine) as unscoped_session:
            unscoped_session.add(
                IntegrationCrosswalk(
                    hospital_id=hospital_a_id,
                    source_connection_id=source_a_id,
                    entity_type="patients",
                    external_id="cross-tenant-target",
                    target_hospital_id=hospital_b_id,
                    target_id=uuid4(),
                    state="active",
                )
            )
            with pytest.raises(IntegrityError):
                unscoped_session.commit()
            unscoped_session.rollback()

        with Session(engine) as unscoped_session:
            unscoped_session.add(
                IntegrationConnection(
                    hospital_id=hospital_a_id,
                    source_system="promis",
                    source_instance_id=f"raw-secret-{uuid4()}",
                    mode="read_only",
                    state="disabled",
                    environment="sandbox",
                    credential_reference="synthetic-raw-secret",
                )
            )
            with pytest.raises(IntegrityError):
                unscoped_session.commit()
            unscoped_session.rollback()
    finally:
        engine.dispose()


def _test_database_url() -> str:
    database_url = os.getenv("TEST_DATABASE_URL")
    if not database_url:
        pytest.skip("TEST_DATABASE_URL is not configured")
    return database_url


def _upgrade_test_database(database_url: str) -> None:
    config = Config(str(BACKEND_ROOT / "alembic.ini"))
    os.environ["ALEMBIC_DATABASE_URL"] = database_url
    command.upgrade(config, "head")


def _load_inpatient_fk_indexes() -> tuple[tuple[str, str, tuple[str, ...]], ...]:
    spec = importlib.util.spec_from_file_location("inpatient_fk_indexes", INPATIENT_FK_INDEX_MIGRATION)
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.INPATIENT_FK_INDEXES


def _load_surgery_fk_indexes() -> tuple[tuple[str, str, tuple[str, ...]], ...]:
    spec = importlib.util.spec_from_file_location("surgery_fk_indexes", SURGERY_FK_INDEX_MIGRATION)
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.SURGERY_FK_INDEXES


def _load_clinical_fk_indexes() -> tuple[tuple[str, str, tuple[str, ...]], ...]:
    spec = importlib.util.spec_from_file_location("clinical_fk_indexes", CLINICAL_FK_INDEX_MIGRATION)
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.CLINICAL_FK_INDEXES


def _load_ed_fk_indexes() -> tuple[tuple[str, str, tuple[str, ...]], ...]:
    spec = importlib.util.spec_from_file_location("ed_fk_indexes", ED_FK_INDEX_MIGRATION)
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.ED_FK_INDEXES


def _load_inventory_stock_fk_indexes() -> tuple[tuple[str, str, tuple[str, ...]], ...]:
    spec = importlib.util.spec_from_file_location("inventory_stock_fk_indexes", INVENTORY_STOCK_FK_INDEX_MIGRATION)
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.INVENTORY_STOCK_FK_INDEXES


def _load_imaging_fk_indexes() -> tuple[tuple[str, str, tuple[str, ...]], ...]:
    spec = importlib.util.spec_from_file_location("imaging_fk_indexes", IMAGING_FK_INDEX_MIGRATION)
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.IMAGING_FK_INDEXES


def _load_pharmacy_medication_fk_indexes() -> tuple[tuple[str, str, tuple[str, ...]], ...]:
    spec = importlib.util.spec_from_file_location(
        "pharmacy_medication_fk_indexes",
        PHARMACY_MEDICATION_FK_INDEX_MIGRATION,
    )
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.PHARMACY_MEDICATION_FK_INDEXES


def _load_inventory_item_transfer_fk_indexes() -> tuple[tuple[str, str, tuple[str, ...]], ...]:
    spec = importlib.util.spec_from_file_location(
        "inventory_item_transfer_fk_indexes",
        INVENTORY_ITEM_TRANSFER_FK_INDEX_MIGRATION,
    )
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.INVENTORY_ITEM_TRANSFER_FK_INDEXES


def _load_insurance_claim_fk_indexes() -> tuple[tuple[str, str, tuple[str, ...]], ...]:
    spec = importlib.util.spec_from_file_location(
        "insurance_claim_fk_indexes",
        INSURANCE_CLAIM_FK_INDEX_MIGRATION,
    )
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.INSURANCE_CLAIM_FK_INDEXES


def _load_notifications_fk_indexes() -> tuple[tuple[str, str, tuple[str, ...]], ...]:
    spec = importlib.util.spec_from_file_location(
        "notifications_fk_indexes",
        NOTIFICATIONS_FK_INDEX_MIGRATION,
    )
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.NOTIFICATIONS_FK_INDEXES


def _load_ai_assistant_operational_fk_indexes() -> tuple[tuple[str, str, tuple[str, ...]], ...]:
    spec = importlib.util.spec_from_file_location(
        "ai_assistant_operational_fk_indexes",
        AI_ASSISTANT_OPERATIONAL_FK_INDEX_MIGRATION,
    )
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.AI_ASSISTANT_OPERATIONAL_FK_INDEXES


def _load_billing_operational_fk_indexes() -> tuple[tuple[str, str, tuple[str, ...]], ...]:
    spec = importlib.util.spec_from_file_location(
        "billing_operational_fk_indexes",
        BILLING_OPERATIONAL_FK_INDEX_MIGRATION,
    )
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.BILLING_OPERATIONAL_FK_INDEXES


def _load_lab_operational_fk_indexes() -> tuple[tuple[str, str, tuple[str, ...]], ...]:
    spec = importlib.util.spec_from_file_location(
        "lab_operational_fk_indexes",
        LAB_OPERATIONAL_FK_INDEX_MIGRATION,
    )
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.LAB_OPERATIONAL_FK_INDEXES


def _load_notification_activity_fk_indexes() -> tuple[tuple[str, str, tuple[str, ...]], ...]:
    spec = importlib.util.spec_from_file_location(
        "notification_activity_fk_indexes",
        NOTIFICATION_ACTIVITY_FK_INDEX_MIGRATION,
    )
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.NOTIFICATION_ACTIVITY_FK_INDEXES


def _load_inventory_purchase_order_fk_indexes() -> tuple[tuple[str, str, tuple[str, ...]], ...]:
    spec = importlib.util.spec_from_file_location(
        "inventory_purchase_order_fk_indexes",
        INVENTORY_PURCHASE_ORDER_FK_INDEX_MIGRATION,
    )
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.INVENTORY_PURCHASE_ORDER_FK_INDEXES


def _load_clinical_care_plan_fk_indexes() -> tuple[tuple[str, str, tuple[str, ...]], ...]:
    spec = importlib.util.spec_from_file_location(
        "clinical_care_plan_fk_indexes",
        CLINICAL_CARE_PLAN_FK_INDEX_MIGRATION,
    )
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.CLINICAL_CARE_PLAN_FK_INDEXES


def _load_visit_appointment_fk_indexes() -> tuple[tuple[str, str, tuple[str, ...]], ...]:
    spec = importlib.util.spec_from_file_location(
        "visit_appointment_fk_indexes",
        VISIT_APPOINTMENT_FK_INDEX_MIGRATION,
    )
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.VISIT_APPOINTMENT_FK_INDEXES


def _load_inpatient_care_team_vitals_fk_indexes() -> tuple[tuple[str, str, tuple[str, ...]], ...]:
    spec = importlib.util.spec_from_file_location(
        "inpatient_care_team_vitals_fk_indexes",
        INPATIENT_CARE_TEAM_VITALS_FK_INDEX_MIGRATION,
    )
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.INPATIENT_CARE_TEAM_VITALS_FK_INDEXES


def _load_insurance_authorization_policy_fk_indexes() -> tuple[tuple[str, str, tuple[str, ...]], ...]:
    spec = importlib.util.spec_from_file_location(
        "insurance_authorization_policy_fk_indexes",
        INSURANCE_AUTHORIZATION_POLICY_FK_INDEX_MIGRATION,
    )
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.INSURANCE_AUTHORIZATION_POLICY_FK_INDEXES


def _load_inpatient_topology_fk_indexes() -> tuple[tuple[str, str, tuple[str, ...]], ...]:
    spec = importlib.util.spec_from_file_location(
        "inpatient_topology_fk_indexes",
        INPATIENT_TOPOLOGY_FK_INDEX_MIGRATION,
    )
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.INPATIENT_TOPOLOGY_FK_INDEXES


def _load_staff_scope_fk_indexes() -> tuple[tuple[str, str, tuple[str, ...]], ...]:
    spec = importlib.util.spec_from_file_location(
        "staff_scope_fk_indexes",
        STAFF_SCOPE_FK_INDEX_MIGRATION,
    )
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.STAFF_SCOPE_FK_INDEXES


def _load_lab_residual_fk_indexes() -> tuple[tuple[str, str, tuple[str, ...]], ...]:
    spec = importlib.util.spec_from_file_location(
        "lab_residual_fk_indexes",
        LAB_RESIDUAL_FK_INDEX_MIGRATION,
    )
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.LAB_RESIDUAL_FK_INDEXES


def _load_pharmacy_residual_fk_indexes() -> tuple[tuple[str, str, tuple[str, ...]], ...]:
    spec = importlib.util.spec_from_file_location(
        "pharmacy_residual_fk_indexes",
        PHARMACY_RESIDUAL_FK_INDEX_MIGRATION,
    )
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.PHARMACY_RESIDUAL_FK_INDEXES


def _load_inventory_metadata_fk_indexes() -> tuple[tuple[str, str, tuple[str, ...]], ...]:
    spec = importlib.util.spec_from_file_location(
        "inventory_metadata_fk_indexes",
        INVENTORY_METADATA_FK_INDEX_MIGRATION,
    )
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.INVENTORY_METADATA_FK_INDEXES


def _load_ed_room_topology_fk_indexes() -> tuple[tuple[str, str, tuple[str, ...]], ...]:
    spec = importlib.util.spec_from_file_location(
        "ed_room_topology_fk_indexes",
        ED_ROOM_TOPOLOGY_FK_INDEX_MIGRATION,
    )
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.ED_ROOM_TOPOLOGY_FK_INDEXES


def _load_clinical_residual_fk_indexes() -> tuple[tuple[str, str, tuple[str, ...]], ...]:
    spec = importlib.util.spec_from_file_location(
        "clinical_residual_fk_indexes",
        CLINICAL_RESIDUAL_FK_INDEX_MIGRATION,
    )
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.CLINICAL_RESIDUAL_FK_INDEXES


def _load_patient_insurance_fk_indexes() -> tuple[tuple[str, str, tuple[str, ...]], ...]:
    spec = importlib.util.spec_from_file_location(
        "patient_insurance_fk_indexes",
        PATIENT_INSURANCE_FK_INDEX_MIGRATION,
    )
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.PATIENT_INSURANCE_FK_INDEXES


def _load_inpatient_audit_event_fk_indexes() -> tuple[tuple[str, str, tuple[str, ...]], ...]:
    spec = importlib.util.spec_from_file_location(
        "inpatient_audit_event_fk_indexes",
        INPATIENT_AUDIT_EVENT_FK_INDEX_MIGRATION,
    )
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.INPATIENT_AUDIT_EVENT_FK_INDEXES


def _load_ai_audit_event_fk_indexes() -> tuple[tuple[str, str, tuple[str, ...]], ...]:
    assert AI_AUDIT_EVENT_FK_INDEX_MIGRATION.is_file()
    spec = importlib.util.spec_from_file_location(
        "ai_audit_event_fk_indexes",
        AI_AUDIT_EVENT_FK_INDEX_MIGRATION,
    )
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.AI_AUDIT_EVENT_FK_INDEXES


def _load_revenue_audit_event_fk_indexes() -> tuple[tuple[str, str, tuple[str, ...]], ...]:
    assert REVENUE_AUDIT_EVENT_FK_INDEX_MIGRATION.is_file()
    spec = importlib.util.spec_from_file_location(
        "revenue_audit_event_fk_indexes",
        REVENUE_AUDIT_EVENT_FK_INDEX_MIGRATION,
    )
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.REVENUE_AUDIT_EVENT_FK_INDEXES


def _load_care_setting_audit_event_fk_indexes() -> tuple[tuple[str, str, tuple[str, ...]], ...]:
    assert CARE_SETTING_AUDIT_EVENT_FK_INDEX_MIGRATION.is_file()
    spec = importlib.util.spec_from_file_location(
        "care_setting_audit_event_fk_indexes",
        CARE_SETTING_AUDIT_EVENT_FK_INDEX_MIGRATION,
    )
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.CARE_SETTING_AUDIT_EVENT_FK_INDEXES


def _load_ancillary_audit_event_fk_indexes() -> tuple[tuple[str, str, tuple[str, ...]], ...]:
    assert ANCILLARY_AUDIT_EVENT_FK_INDEX_MIGRATION.is_file()
    spec = importlib.util.spec_from_file_location(
        "ancillary_audit_event_fk_indexes",
        ANCILLARY_AUDIT_EVENT_FK_INDEX_MIGRATION,
    )
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.ANCILLARY_AUDIT_EVENT_FK_INDEXES


def _load_pharmacy_audit_event_fk_indexes() -> tuple[tuple[str, str, tuple[str, ...]], ...]:
    assert PHARMACY_AUDIT_EVENT_FK_INDEX_MIGRATION.is_file()
    spec = importlib.util.spec_from_file_location(
        "pharmacy_audit_event_fk_indexes",
        PHARMACY_AUDIT_EVENT_FK_INDEX_MIGRATION,
    )
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.PHARMACY_AUDIT_EVENT_FK_INDEXES


def _load_inventory_audit_event_fk_indexes() -> tuple[tuple[str, str, tuple[str, ...]], ...]:
    assert INVENTORY_AUDIT_EVENT_FK_INDEX_MIGRATION.is_file()
    spec = importlib.util.spec_from_file_location(
        "inventory_audit_event_fk_indexes",
        INVENTORY_AUDIT_EVENT_FK_INDEX_MIGRATION,
    )
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.INVENTORY_AUDIT_EVENT_FK_INDEXES


def _foreign_keys_by_name(engine, table_name: str) -> dict[str, dict]:
    return {foreign_key["name"]: foreign_key for foreign_key in inspect(engine).get_foreign_keys(table_name)}


def _insert_membership_hospital(connection, *, hospital_id, short_name: str) -> None:
    connection.execute(
        text(
            """
            insert into hospitals (id, name, short_name, timezone, country, is_active)
            values (:hospital_id, :hospital_name, :short_name, 'UTC', 'US', true)
            """
        ),
        {
            "hospital_id": hospital_id,
            "hospital_name": f"{short_name} {hospital_id}",
            "short_name": short_name,
        },
    )


def _insert_membership_user(connection, *, user_id, email_prefix: str) -> None:
    connection.execute(
        text(
            """
            insert into users (id, email, hashed_password, full_name, role, is_active)
            values (:user_id, :email, 'hashed', :full_name, cast('doctor' as user_role), true)
            """
        ),
        {
            "user_id": user_id,
            "email": f"{email_prefix}-{user_id}@example.com",
            "full_name": f"{email_prefix} User",
        },
    )


def _insert_hospital_membership(
    connection,
    *,
    membership_id,
    user_id,
    hospital_id,
    is_default: bool,
) -> None:
    connection.execute(
        text(
            """
            insert into user_hospital_memberships (
                id,
                user_id,
                hospital_id,
                role,
                is_active,
                is_default
            )
            values (
                :membership_id,
                :user_id,
                :hospital_id,
                cast('doctor' as user_role),
                true,
                :is_default
            )
            """
        ),
        {
            "membership_id": membership_id,
            "user_id": user_id,
            "hospital_id": hospital_id,
            "is_default": is_default,
        },
    )


def _insert_patient(connection, *, patient_id, hospital_id, medical_record_number: str) -> None:
    connection.execute(
        text(
            """
            insert into patients (
                id,
                hospital_id,
                medical_record_number,
                first_name,
                last_name,
                date_of_birth,
                status,
                is_deleted
            )
            values (
                :patient_id,
                :hospital_id,
                :medical_record_number,
                'Tenant',
                'Integrity',
                '1990-01-01',
                'active',
                false
            )
            """
        ),
        {
            "patient_id": patient_id,
            "hospital_id": hospital_id,
            "medical_record_number": medical_record_number,
        },
    )


def _insert_inventory_stock_lot_fixture(
    connection,
    *,
    hospital_id,
    item_id,
    department_a_id,
    department_b_id,
    location_a_id,
    location_b_id,
) -> None:
    connection.execute(
        text(
            """
            insert into hospitals (id, name, short_name, timezone, country, is_active)
            values (:hospital_id, :hospital_name, 'Lot UQ', 'UTC', 'US', true)
            """
        ),
        {"hospital_id": hospital_id, "hospital_name": f"Stock Lot UQ Hospital {hospital_id}"},
    )
    connection.execute(
        text(
            """
            insert into departments (
                id,
                hospital_id,
                code,
                name,
                care_setting,
                is_active,
                is_deleted
            )
            values
                (
                    :department_a_id,
                    :hospital_id,
                    :department_a_code,
                    'Stock Lot Department A',
                    'administration',
                    true,
                    false
                ),
                (
                    :department_b_id,
                    :hospital_id,
                    :department_b_code,
                    'Stock Lot Department B',
                    'administration',
                    true,
                    false
                )
            """
        ),
        {
            "department_a_id": department_a_id,
            "department_b_id": department_b_id,
            "hospital_id": hospital_id,
            "department_a_code": f"LOTUQ-A-{str(department_a_id)[:8]}",
            "department_b_code": f"LOTUQ-B-{str(department_b_id)[:8]}",
        },
    )
    connection.execute(
        text(
            """
            insert into inventory_items (id, hospital_id, item_code, name, item_type)
            values (:item_id, :hospital_id, :item_code, 'Stock Lot Identity Item', 'supply')
            """
        ),
        {
            "item_id": item_id,
            "hospital_id": hospital_id,
            "item_code": f"LOTUQ-ITEM-{str(item_id)[:8]}",
        },
    )
    connection.execute(
        text(
            """
            insert into inventory_stock_locations (
                id,
                hospital_id,
                name,
                code,
                department_id,
                care_setting,
                location_type,
                is_active
            )
            values
                (
                    :location_a_id,
                    :hospital_id,
                    'Stock Lot Location A',
                    :location_a_code,
                    null,
                    'administration',
                    'central_warehouse',
                    true
                ),
                (
                    :location_b_id,
                    :hospital_id,
                    'Stock Lot Location B',
                    :location_b_code,
                    null,
                    'administration',
                    'central_warehouse',
                    true
                )
            """
        ),
        {
            "location_a_id": location_a_id,
            "location_b_id": location_b_id,
            "hospital_id": hospital_id,
            "location_a_code": f"LOTUQ-LOCA-{str(location_a_id)[:8]}",
            "location_b_code": f"LOTUQ-LOCB-{str(location_b_id)[:8]}",
        },
    )


def _insert_inventory_stock_lot(
    connection,
    *,
    stock_lot_id,
    hospital_id,
    item_id,
    department_id=None,
    location_id=None,
    lot_number=None,
    batch_number=None,
    serial_number=None,
) -> None:
    connection.execute(
        text(
            """
            insert into inventory_stock_lots (
                id,
                hospital_id,
                item_id,
                department_id,
                location_id,
                care_setting,
                lot_number,
                batch_number,
                serial_number,
                received_date,
                quantity_on_hand,
                quantity_reserved,
                unit_cost,
                status
            )
            values (
                :stock_lot_id,
                :hospital_id,
                :item_id,
                :department_id,
                :location_id,
                'administration',
                :lot_number,
                :batch_number,
                :serial_number,
                :received_date,
                10.00,
                0.00,
                1.00,
                'available'
            )
            """
        ),
        {
            "stock_lot_id": stock_lot_id,
            "hospital_id": hospital_id,
            "item_id": item_id,
            "department_id": department_id,
            "location_id": location_id,
            "lot_number": lot_number,
            "batch_number": batch_number,
            "serial_number": serial_number,
            "received_date": date(2026, 6, 11),
        },
    )


def _insert_module_audit_event(connection, *, table_name: str, event_id, action: str = "created") -> None:
    if table_name == "ai_audit_events":
        connection.execute(
            text(
                """
                insert into ai_audit_events (
                    id,
                    hospital_id,
                    module_context,
                    action
                )
                values (
                    :event_id,
                    :hospital_id,
                    'immutability_test',
                    :action
                )
                """
            ),
            {
                "event_id": event_id,
                "hospital_id": DEFAULT_HOSPITAL_ID,
                "action": action,
            },
        )
        return

    if table_name not in STANDARD_MODULE_AUDIT_EVENT_TABLES:
        raise AssertionError(f"Unsupported module audit event table: {table_name}")

    connection.execute(
        text(
            f"""
            insert into {table_name} (
                id,
                hospital_id,
                entity_type,
                entity_id,
                action
            )
            values (
                :event_id,
                :hospital_id,
                'immutability_test',
                :entity_id,
                :action
            )
            """
        ),
        {
            "event_id": event_id,
            "hospital_id": DEFAULT_HOSPITAL_ID,
            "entity_id": str(event_id),
            "action": action,
        },
    )


def test_alembic_upgrades_test_database_to_head() -> None:
    database_url = _test_database_url()
    _upgrade_test_database(database_url)

    engine = create_engine(database_url, pool_pre_ping=True)
    try:
        with engine.connect() as connection:
            version = connection.execute(text("select version_num from alembic_version")).scalar_one()
    finally:
        engine.dispose()

    assert version == EXPECTED_HEAD


def test_patient_insurance_migration_reuses_provider_by_payer_id_after_rename() -> None:
    database_url = _test_database_url()
    config = Config(str(BACKEND_ROOT / "alembic.ini"))
    os.environ["ALEMBIC_DATABASE_URL"] = database_url
    command.downgrade(config, "202608100001")

    provider_id = uuid4()
    company_id = uuid4()
    patient_id = uuid4()
    payer_id = f"MIG-{uuid4()}"
    medical_record_number = f"MIG-{uuid4()}"
    engine = create_engine(database_url, pool_pre_ping=True)
    upgraded = False
    try:
        with engine.begin() as connection:
            connection.execute(
                text(
                    """
                    insert into insurance_providers (
                        id, hospital_id, name, payer_id, is_active
                    ) values (
                        :provider_id, :hospital_id, 'Canonical Provider', :payer_id, true
                    )
                    """
                ),
                {
                    "provider_id": provider_id,
                    "hospital_id": DEFAULT_HOSPITAL_ID,
                    "payer_id": payer_id,
                },
            )
            connection.execute(
                text(
                    """
                    insert into insurance_companies (
                        id, hospital_id, name, payer_id, is_active
                    ) values (
                        :company_id, :hospital_id, 'Legacy Renamed Provider', :payer_id, true
                    )
                    """
                ),
                {
                    "company_id": company_id,
                    "hospital_id": DEFAULT_HOSPITAL_ID,
                    "payer_id": payer_id,
                },
            )
            connection.execute(
                text(
                    """
                    insert into patients (
                        id,
                        hospital_id,
                        medical_record_number,
                        first_name,
                        last_name,
                        date_of_birth,
                        insurance_company_id,
                        status,
                        is_deleted
                    ) values (
                        :patient_id,
                        :hospital_id,
                        :medical_record_number,
                        'Migration',
                        'Patient',
                        '1990-01-01',
                        :company_id,
                        'active',
                        false
                    )
                    """
                ),
                {
                    "patient_id": patient_id,
                    "hospital_id": DEFAULT_HOSPITAL_ID,
                    "medical_record_number": medical_record_number,
                    "company_id": company_id,
                },
            )

        command.upgrade(config, "head")
        upgraded = True

        with engine.connect() as connection:
            linked_provider_id = connection.execute(
                text("select insurance_provider_id from patients where id = :patient_id"),
                {"patient_id": patient_id},
            ).scalar_one()
            provider_count = connection.execute(
                text(
                    "select count(*) from insurance_providers "
                    "where hospital_id = :hospital_id and payer_id = :payer_id"
                ),
                {"hospital_id": DEFAULT_HOSPITAL_ID, "payer_id": payer_id},
            ).scalar_one()

        assert linked_provider_id == provider_id
        assert provider_count == 1
    finally:
        with engine.begin() as connection:
            connection.execute(text("delete from patients where id = :id"), {"id": patient_id})
            connection.execute(text("delete from insurance_companies where id = :id"), {"id": company_id})
            connection.execute(text("delete from insurance_providers where id = :id"), {"id": provider_id})
        engine.dispose()
        if not upgraded:
            command.upgrade(config, "head")


def test_core_unique_constraints_are_enforced() -> None:
    database_url = _test_database_url()
    _upgrade_test_database(database_url)

    engine = create_engine(database_url, pool_pre_ping=True)
    try:
        with engine.begin() as connection:
            connection.execute(text("delete from patients where medical_record_number = 'TEST-MRN-UNIQUE'"))
            connection.execute(
                text(
                    """
                    insert into patients (
                        id,
                        hospital_id,
                        medical_record_number,
                        first_name,
                        last_name,
                        date_of_birth,
                        status,
                        is_deleted
                    )
                    values (
                        :patient_id,
                        :hospital_id,
                        'TEST-MRN-UNIQUE',
                        'Constraint',
                        'Patient',
                        '1990-01-01',
                        'active',
                        false
                    )
                    """
                ),
                {"patient_id": uuid4(), "hospital_id": DEFAULT_HOSPITAL_ID},
            )

        with pytest.raises(IntegrityError):
            with engine.begin() as connection:
                connection.execute(
                    text(
                        """
                        insert into patients (
                            id,
                            hospital_id,
                            medical_record_number,
                            first_name,
                            last_name,
                            date_of_birth,
                            status,
                            is_deleted
                        )
                        values (
                            :patient_id,
                            :hospital_id,
                            'TEST-MRN-UNIQUE',
                            'Duplicate',
                            'Patient',
                            '1990-01-01',
                            'active',
                            false
                        )
                        """
                    ),
                    {"patient_id": uuid4(), "hospital_id": DEFAULT_HOSPITAL_ID},
                )

        with engine.begin() as connection:
            connection.execute(text("delete from patients where medical_record_number = 'TEST-MRN-UNIQUE'"))
    finally:
        engine.dispose()


def test_core_indexes_exist_for_patient_lookup() -> None:
    database_url = _test_database_url()
    _upgrade_test_database(database_url)

    engine = create_engine(database_url, pool_pre_ping=True)
    try:
        indexes = {index["name"] for index in inspect(engine).get_indexes("patients")}
    finally:
        engine.dispose()

    assert "ix_patients_medical_record_number" in indexes
    assert "ix_patients_hospital_id" in indexes
    assert "ix_patients_status" in indexes


def test_department_codes_are_unique_per_hospital() -> None:
    database_url = _test_database_url()
    _upgrade_test_database(database_url)

    engine = create_engine(database_url, pool_pre_ping=True)
    hospital_a_id = uuid4()
    hospital_b_id = uuid4()
    department_code = f"TLOCAL-{uuid4().hex[:8]}".upper()
    try:
        with Session(engine) as session:
            session.add_all(
                [
                    Hospital(
                        id=hospital_a_id,
                        name=f"Tenant A Local Code {hospital_a_id}",
                        short_name="Tenant A",
                        timezone="UTC",
                        country="US",
                        is_active=True,
                    ),
                    Hospital(
                        id=hospital_b_id,
                        name=f"Tenant B Local Code {hospital_b_id}",
                        short_name="Tenant B",
                        timezone="UTC",
                        country="US",
                        is_active=True,
                    ),
                    Department(
                        hospital_id=hospital_a_id,
                        code=department_code,
                        name="Tenant A Shared Local Code",
                        is_active=True,
                        is_deleted=False,
                    ),
                    Department(
                        hospital_id=hospital_b_id,
                        code=department_code,
                        name="Tenant B Shared Local Code",
                        is_active=True,
                        is_deleted=False,
                    ),
                ]
            )
            session.commit()

            session.add(
                Department(
                    hospital_id=hospital_a_id,
                    code=department_code,
                    name="Tenant A Duplicate Local Code",
                    is_active=True,
                    is_deleted=False,
                )
            )
            with pytest.raises(IntegrityError):
                session.commit()
    finally:
        engine.dispose()


def test_auth_session_hardening_indexes_exist() -> None:
    database_url = _test_database_url()
    _upgrade_test_database(database_url)

    engine = create_engine(database_url, pool_pre_ping=True)
    try:
        indexes = {index["name"] for index in inspect(engine).get_indexes("auth_sessions")}
    finally:
        engine.dispose()

    assert "ix_auth_sessions_token_id" in indexes
    assert "ix_auth_sessions_user_active" in indexes


def test_tenant_leading_performance_indexes_exist() -> None:
    database_url = _test_database_url()
    _upgrade_test_database(database_url)

    engine = create_engine(database_url, pool_pre_ping=True)
    try:
        inspector = inspect(engine)
        for table_name, expected_indexes in TENANT_LEADING_INDEXES.items():
            indexes = {
                index["name"]: tuple(index["column_names"] or ())
                for index in inspector.get_indexes(table_name)
            }
            for index_name, expected_columns in expected_indexes.items():
                assert indexes[index_name] == expected_columns
    finally:
        engine.dispose()


def test_inpatient_foreign_key_indexes_exist() -> None:
    database_url = _test_database_url()
    _upgrade_test_database(database_url)

    expected_by_table: dict[str, dict[str, tuple[str, ...]]] = {}
    for table_name, index_name, expected_columns in _load_inpatient_fk_indexes():
        expected_by_table.setdefault(table_name, {})[index_name] = expected_columns

    engine = create_engine(database_url, pool_pre_ping=True)
    try:
        inspector = inspect(engine)
        for table_name, expected_indexes in expected_by_table.items():
            indexes = {
                index["name"]: tuple(index["column_names"] or ())
                for index in inspector.get_indexes(table_name)
            }
            for index_name, expected_columns in expected_indexes.items():
                assert indexes[index_name] == expected_columns
    finally:
        engine.dispose()


def test_inpatient_foreign_key_index_diagnostic_has_no_target_gaps() -> None:
    database_url = _test_database_url()
    _upgrade_test_database(database_url)

    engine = create_engine(database_url, pool_pre_ping=True)
    try:
        with engine.connect() as connection:
            issues = run_fk_index_diagnostics(connection)
    finally:
        engine.dispose()

    target_issues = [
        (issue.table, tuple(issue.columns), issue.constraint_name)
        for issue in issues
        if issue.table in INPATIENT_FK_INDEXED_TABLES
    ]
    assert target_issues == []


def test_surgery_foreign_key_indexes_exist() -> None:
    database_url = _test_database_url()
    _upgrade_test_database(database_url)

    expected_by_table: dict[str, dict[str, tuple[str, ...]]] = {}
    for table_name, index_name, expected_columns in _load_surgery_fk_indexes():
        expected_by_table.setdefault(table_name, {})[index_name] = expected_columns

    engine = create_engine(database_url, pool_pre_ping=True)
    try:
        inspector = inspect(engine)
        for table_name, expected_indexes in expected_by_table.items():
            indexes = {
                index["name"]: tuple(index["column_names"] or ())
                for index in inspector.get_indexes(table_name)
            }
            for index_name, expected_columns in expected_indexes.items():
                assert indexes[index_name] == expected_columns
    finally:
        engine.dispose()


def test_surgery_foreign_key_index_diagnostic_has_no_target_gaps() -> None:
    database_url = _test_database_url()
    _upgrade_test_database(database_url)

    engine = create_engine(database_url, pool_pre_ping=True)
    try:
        with engine.connect() as connection:
            issues = run_fk_index_diagnostics(connection)
    finally:
        engine.dispose()

    target_issues = [
        (issue.table, tuple(issue.columns), issue.constraint_name)
        for issue in issues
        if issue.table in SURGERY_FK_INDEXED_TABLES
    ]
    assert target_issues == []


def test_clinical_foreign_key_indexes_exist() -> None:
    database_url = _test_database_url()
    _upgrade_test_database(database_url)

    expected_by_table: dict[str, dict[str, tuple[str, ...]]] = {}
    for table_name, index_name, expected_columns in _load_clinical_fk_indexes():
        expected_by_table.setdefault(table_name, {})[index_name] = expected_columns

    engine = create_engine(database_url, pool_pre_ping=True)
    try:
        inspector = inspect(engine)
        for table_name, expected_indexes in expected_by_table.items():
            indexes = {
                index["name"]: tuple(index["column_names"] or ())
                for index in inspector.get_indexes(table_name)
            }
            for index_name, expected_columns in expected_indexes.items():
                assert indexes[index_name] == expected_columns
    finally:
        engine.dispose()


def test_clinical_foreign_key_index_diagnostic_has_no_target_gaps() -> None:
    database_url = _test_database_url()
    _upgrade_test_database(database_url)

    engine = create_engine(database_url, pool_pre_ping=True)
    try:
        with engine.connect() as connection:
            issues = run_fk_index_diagnostics(connection)
    finally:
        engine.dispose()

    target_issues = [
        (issue.table, tuple(issue.columns), issue.constraint_name)
        for issue in issues
        if issue.table in CLINICAL_FK_INDEXED_TABLES
    ]
    assert target_issues == []


def test_ed_foreign_key_indexes_exist() -> None:
    database_url = _test_database_url()
    _upgrade_test_database(database_url)

    expected_by_table: dict[str, dict[str, tuple[str, ...]]] = {}
    for table_name, index_name, expected_columns in _load_ed_fk_indexes():
        expected_by_table.setdefault(table_name, {})[index_name] = expected_columns

    engine = create_engine(database_url, pool_pre_ping=True)
    try:
        inspector = inspect(engine)
        for table_name, expected_indexes in expected_by_table.items():
            indexes = {
                index["name"]: tuple(index["column_names"] or ())
                for index in inspector.get_indexes(table_name)
            }
            for index_name, expected_columns in expected_indexes.items():
                assert indexes[index_name] == expected_columns
    finally:
        engine.dispose()


def test_ed_foreign_key_index_diagnostic_has_no_target_gaps() -> None:
    database_url = _test_database_url()
    _upgrade_test_database(database_url)

    engine = create_engine(database_url, pool_pre_ping=True)
    try:
        with engine.connect() as connection:
            issues = run_fk_index_diagnostics(connection)
    finally:
        engine.dispose()

    target_issues = [
        (issue.table, tuple(issue.columns), issue.constraint_name)
        for issue in issues
        if issue.table in ED_FK_INDEXED_TABLES
    ]
    assert target_issues == []


def test_inventory_stock_foreign_key_indexes_exist() -> None:
    database_url = _test_database_url()
    _upgrade_test_database(database_url)

    expected_by_table: dict[str, dict[str, tuple[str, ...]]] = {}
    for table_name, index_name, expected_columns in _load_inventory_stock_fk_indexes():
        expected_by_table.setdefault(table_name, {})[index_name] = expected_columns

    engine = create_engine(database_url, pool_pre_ping=True)
    try:
        inspector = inspect(engine)
        for table_name, expected_indexes in expected_by_table.items():
            indexes = {
                index["name"]: tuple(index["column_names"] or ())
                for index in inspector.get_indexes(table_name)
            }
            for index_name, expected_columns in expected_indexes.items():
                assert indexes[index_name] == expected_columns
    finally:
        engine.dispose()


def test_inventory_stock_foreign_key_index_diagnostic_has_no_target_gaps() -> None:
    database_url = _test_database_url()
    _upgrade_test_database(database_url)

    engine = create_engine(database_url, pool_pre_ping=True)
    try:
        with engine.connect() as connection:
            issues = run_fk_index_diagnostics(connection)
    finally:
        engine.dispose()

    target_issues = [
        (issue.table, tuple(issue.columns), issue.constraint_name)
        for issue in issues
        if issue.table in INVENTORY_STOCK_FK_INDEXED_TABLES
    ]
    assert target_issues == []


def test_imaging_foreign_key_indexes_exist() -> None:
    database_url = _test_database_url()
    _upgrade_test_database(database_url)

    expected_by_table: dict[str, dict[str, tuple[str, ...]]] = {}
    for table_name, index_name, expected_columns in _load_imaging_fk_indexes():
        expected_by_table.setdefault(table_name, {})[index_name] = expected_columns

    engine = create_engine(database_url, pool_pre_ping=True)
    try:
        inspector = inspect(engine)
        for table_name, expected_indexes in expected_by_table.items():
            indexes = {
                index["name"]: tuple(index["column_names"] or ())
                for index in inspector.get_indexes(table_name)
            }
            for index_name, expected_columns in expected_indexes.items():
                assert indexes[index_name] == expected_columns
    finally:
        engine.dispose()


def test_imaging_foreign_key_index_diagnostic_has_no_target_gaps() -> None:
    database_url = _test_database_url()
    _upgrade_test_database(database_url)

    engine = create_engine(database_url, pool_pre_ping=True)
    try:
        with engine.connect() as connection:
            issues = run_fk_index_diagnostics(connection)
    finally:
        engine.dispose()

    target_issues = [
        (issue.table, tuple(issue.columns), issue.constraint_name)
        for issue in issues
        if issue.table in IMAGING_FK_INDEXED_TABLES
    ]
    assert target_issues == []


def test_pharmacy_medication_foreign_key_indexes_exist() -> None:
    database_url = _test_database_url()
    _upgrade_test_database(database_url)

    expected_by_table: dict[str, dict[str, tuple[str, ...]]] = {}
    for table_name, index_name, expected_columns in _load_pharmacy_medication_fk_indexes():
        expected_by_table.setdefault(table_name, {})[index_name] = expected_columns

    engine = create_engine(database_url, pool_pre_ping=True)
    try:
        inspector = inspect(engine)
        for table_name, expected_indexes in expected_by_table.items():
            indexes = {
                index["name"]: tuple(index["column_names"] or ())
                for index in inspector.get_indexes(table_name)
            }
            for index_name, expected_columns in expected_indexes.items():
                assert indexes[index_name] == expected_columns
    finally:
        engine.dispose()


def test_pharmacy_medication_foreign_key_index_diagnostic_has_no_target_gaps() -> None:
    database_url = _test_database_url()
    _upgrade_test_database(database_url)

    engine = create_engine(database_url, pool_pre_ping=True)
    try:
        with engine.connect() as connection:
            issues = run_fk_index_diagnostics(connection)
    finally:
        engine.dispose()

    target_issues = [
        (issue.table, tuple(issue.columns), issue.constraint_name)
        for issue in issues
        if issue.table in PHARMACY_MEDICATION_FK_INDEXED_TABLES
    ]
    assert target_issues == []


def test_inventory_item_transfer_foreign_key_indexes_exist() -> None:
    database_url = _test_database_url()
    _upgrade_test_database(database_url)

    expected_by_table: dict[str, dict[str, tuple[str, ...]]] = {}
    for table_name, index_name, expected_columns in _load_inventory_item_transfer_fk_indexes():
        expected_by_table.setdefault(table_name, {})[index_name] = expected_columns

    engine = create_engine(database_url, pool_pre_ping=True)
    try:
        inspector = inspect(engine)
        for table_name, expected_indexes in expected_by_table.items():
            indexes = {
                index["name"]: tuple(index["column_names"] or ())
                for index in inspector.get_indexes(table_name)
            }
            for index_name, expected_columns in expected_indexes.items():
                assert indexes[index_name] == expected_columns
    finally:
        engine.dispose()


def test_inventory_item_transfer_foreign_key_index_diagnostic_has_no_target_gaps() -> None:
    database_url = _test_database_url()
    _upgrade_test_database(database_url)

    engine = create_engine(database_url, pool_pre_ping=True)
    try:
        with engine.connect() as connection:
            issues = run_fk_index_diagnostics(connection)
    finally:
        engine.dispose()

    target_issues = [
        (issue.table, tuple(issue.columns), issue.constraint_name)
        for issue in issues
        if issue.table in INVENTORY_ITEM_TRANSFER_FK_INDEXED_TABLES
    ]
    assert target_issues == []


def test_insurance_claim_foreign_key_indexes_exist() -> None:
    database_url = _test_database_url()
    _upgrade_test_database(database_url)

    expected_by_table: dict[str, dict[str, tuple[str, ...]]] = {}
    for table_name, index_name, expected_columns in _load_insurance_claim_fk_indexes():
        expected_by_table.setdefault(table_name, {})[index_name] = expected_columns

    engine = create_engine(database_url, pool_pre_ping=True)
    try:
        inspector = inspect(engine)
        for table_name, expected_indexes in expected_by_table.items():
            indexes = {
                index["name"]: tuple(index["column_names"] or ())
                for index in inspector.get_indexes(table_name)
            }
            for index_name, expected_columns in expected_indexes.items():
                assert indexes[index_name] == expected_columns
    finally:
        engine.dispose()


def test_insurance_claim_foreign_key_index_diagnostic_has_no_target_gaps() -> None:
    database_url = _test_database_url()
    _upgrade_test_database(database_url)

    engine = create_engine(database_url, pool_pre_ping=True)
    try:
        with engine.connect() as connection:
            issues = run_fk_index_diagnostics(connection)
    finally:
        engine.dispose()

    target_issues = [
        (issue.table, tuple(issue.columns), issue.constraint_name)
        for issue in issues
        if issue.table in INSURANCE_CLAIM_FK_INDEXED_TABLES
    ]
    assert target_issues == []


def test_notifications_foreign_key_indexes_exist() -> None:
    database_url = _test_database_url()
    _upgrade_test_database(database_url)

    expected_by_table: dict[str, dict[str, tuple[str, ...]]] = {}
    for table_name, index_name, expected_columns in _load_notifications_fk_indexes():
        expected_by_table.setdefault(table_name, {})[index_name] = expected_columns

    engine = create_engine(database_url, pool_pre_ping=True)
    try:
        inspector = inspect(engine)
        for table_name, expected_indexes in expected_by_table.items():
            indexes = {
                index["name"]: tuple(index["column_names"] or ())
                for index in inspector.get_indexes(table_name)
            }
            for index_name, expected_columns in expected_indexes.items():
                assert indexes[index_name] == expected_columns
    finally:
        engine.dispose()


def test_notifications_foreign_key_index_diagnostic_has_no_target_gaps() -> None:
    database_url = _test_database_url()
    _upgrade_test_database(database_url)

    engine = create_engine(database_url, pool_pre_ping=True)
    try:
        with engine.connect() as connection:
            issues = run_fk_index_diagnostics(connection)
    finally:
        engine.dispose()

    target_issues = [
        (issue.table, tuple(issue.columns), issue.constraint_name)
        for issue in issues
        if issue.table in NOTIFICATIONS_FK_INDEXED_TABLES
    ]
    assert target_issues == []


def test_ai_assistant_operational_foreign_key_indexes_exist() -> None:
    database_url = _test_database_url()
    _upgrade_test_database(database_url)

    expected_by_table: dict[str, dict[str, tuple[str, ...]]] = {}
    for table_name, index_name, expected_columns in _load_ai_assistant_operational_fk_indexes():
        expected_by_table.setdefault(table_name, {})[index_name] = expected_columns

    engine = create_engine(database_url, pool_pre_ping=True)
    try:
        inspector = inspect(engine)
        for table_name, expected_indexes in expected_by_table.items():
            indexes = {
                index["name"]: tuple(index["column_names"] or ())
                for index in inspector.get_indexes(table_name)
            }
            for index_name, expected_columns in expected_indexes.items():
                assert indexes[index_name] == expected_columns
    finally:
        engine.dispose()


def test_ai_assistant_operational_foreign_key_index_diagnostic_has_no_target_gaps() -> None:
    database_url = _test_database_url()
    _upgrade_test_database(database_url)

    engine = create_engine(database_url, pool_pre_ping=True)
    try:
        with engine.connect() as connection:
            issues = run_fk_index_diagnostics(connection)
    finally:
        engine.dispose()

    target_issues = [
        (issue.table, tuple(issue.columns), issue.constraint_name)
        for issue in issues
        if issue.table in AI_ASSISTANT_OPERATIONAL_FK_INDEXED_TABLES
    ]
    assert target_issues == []


def test_billing_operational_foreign_key_indexes_exist() -> None:
    database_url = _test_database_url()
    _upgrade_test_database(database_url)

    expected_by_table: dict[str, dict[str, tuple[str, ...]]] = {}
    for table_name, index_name, expected_columns in _load_billing_operational_fk_indexes():
        expected_by_table.setdefault(table_name, {})[index_name] = expected_columns

    engine = create_engine(database_url, pool_pre_ping=True)
    try:
        inspector = inspect(engine)
        for table_name, expected_indexes in expected_by_table.items():
            indexes = {
                index["name"]: tuple(index["column_names"] or ())
                for index in inspector.get_indexes(table_name)
            }
            for index_name, expected_columns in expected_indexes.items():
                assert indexes[index_name] == expected_columns
    finally:
        engine.dispose()


def test_billing_operational_foreign_key_index_diagnostic_has_no_target_gaps() -> None:
    database_url = _test_database_url()
    _upgrade_test_database(database_url)

    engine = create_engine(database_url, pool_pre_ping=True)
    try:
        with engine.connect() as connection:
            issues = run_fk_index_diagnostics(connection)
    finally:
        engine.dispose()

    target_issues = [
        (issue.table, tuple(issue.columns), issue.constraint_name)
        for issue in issues
        if issue.table in BILLING_OPERATIONAL_FK_INDEXED_TABLES
    ]
    assert target_issues == []


def test_lab_operational_foreign_key_indexes_exist() -> None:
    database_url = _test_database_url()
    _upgrade_test_database(database_url)

    expected_by_table: dict[str, dict[str, tuple[str, ...]]] = {}
    for table_name, index_name, expected_columns in _load_lab_operational_fk_indexes():
        expected_by_table.setdefault(table_name, {})[index_name] = expected_columns

    engine = create_engine(database_url, pool_pre_ping=True)
    try:
        inspector = inspect(engine)
        for table_name, expected_indexes in expected_by_table.items():
            indexes = {
                index["name"]: tuple(index["column_names"] or ())
                for index in inspector.get_indexes(table_name)
            }
            for index_name, expected_columns in expected_indexes.items():
                assert indexes[index_name] == expected_columns
    finally:
        engine.dispose()


def test_lab_operational_foreign_key_index_diagnostic_has_no_target_gaps() -> None:
    database_url = _test_database_url()
    _upgrade_test_database(database_url)

    engine = create_engine(database_url, pool_pre_ping=True)
    try:
        with engine.connect() as connection:
            issues = run_fk_index_diagnostics(connection)
    finally:
        engine.dispose()

    target_issues = [
        (issue.table, tuple(issue.columns), issue.constraint_name)
        for issue in issues
        if issue.table in LAB_OPERATIONAL_FK_INDEXED_TABLES
    ]
    assert target_issues == []


def test_notification_activity_foreign_key_indexes_exist() -> None:
    database_url = _test_database_url()
    _upgrade_test_database(database_url)

    expected_by_table: dict[str, dict[str, tuple[str, ...]]] = {}
    for table_name, index_name, expected_columns in _load_notification_activity_fk_indexes():
        expected_by_table.setdefault(table_name, {})[index_name] = expected_columns

    engine = create_engine(database_url, pool_pre_ping=True)
    try:
        inspector = inspect(engine)
        for table_name, expected_indexes in expected_by_table.items():
            indexes = {
                index["name"]: tuple(index["column_names"] or ())
                for index in inspector.get_indexes(table_name)
            }
            for index_name, expected_columns in expected_indexes.items():
                assert indexes[index_name] == expected_columns
    finally:
        engine.dispose()


def test_notification_activity_foreign_key_index_diagnostic_has_no_target_gaps() -> None:
    database_url = _test_database_url()
    _upgrade_test_database(database_url)

    engine = create_engine(database_url, pool_pre_ping=True)
    try:
        with engine.connect() as connection:
            issues = run_fk_index_diagnostics(connection)
    finally:
        engine.dispose()

    target_issues = [
        (issue.table, tuple(issue.columns), issue.constraint_name)
        for issue in issues
        if issue.table in NOTIFICATION_ACTIVITY_FK_INDEXED_TABLES
    ]
    assert target_issues == []


def test_inventory_purchase_order_foreign_key_indexes_exist() -> None:
    database_url = _test_database_url()
    _upgrade_test_database(database_url)

    expected_by_table: dict[str, dict[str, tuple[str, ...]]] = {}
    for table_name, index_name, expected_columns in _load_inventory_purchase_order_fk_indexes():
        expected_by_table.setdefault(table_name, {})[index_name] = expected_columns

    engine = create_engine(database_url, pool_pre_ping=True)
    try:
        inspector = inspect(engine)
        for table_name, expected_indexes in expected_by_table.items():
            indexes = {
                index["name"]: tuple(index["column_names"] or ())
                for index in inspector.get_indexes(table_name)
            }
            for index_name, expected_columns in expected_indexes.items():
                assert indexes[index_name] == expected_columns
    finally:
        engine.dispose()


def test_inventory_purchase_order_foreign_key_index_diagnostic_has_no_target_gaps() -> None:
    database_url = _test_database_url()
    _upgrade_test_database(database_url)

    engine = create_engine(database_url, pool_pre_ping=True)
    try:
        with engine.connect() as connection:
            issues = run_fk_index_diagnostics(connection)
    finally:
        engine.dispose()

    target_issues = [
        (issue.table, tuple(issue.columns), issue.constraint_name)
        for issue in issues
        if issue.table in INVENTORY_PURCHASE_ORDER_FK_INDEXED_TABLES
    ]
    assert target_issues == []


def test_clinical_care_plan_foreign_key_indexes_exist() -> None:
    database_url = _test_database_url()
    _upgrade_test_database(database_url)

    expected_by_table: dict[str, dict[str, tuple[str, ...]]] = {}
    for table_name, index_name, expected_columns in _load_clinical_care_plan_fk_indexes():
        expected_by_table.setdefault(table_name, {})[index_name] = expected_columns

    engine = create_engine(database_url, pool_pre_ping=True)
    try:
        inspector = inspect(engine)
        for table_name, expected_indexes in expected_by_table.items():
            indexes = {
                index["name"]: tuple(index["column_names"] or ())
                for index in inspector.get_indexes(table_name)
            }
            for index_name, expected_columns in expected_indexes.items():
                assert indexes[index_name] == expected_columns
    finally:
        engine.dispose()


def test_clinical_care_plan_foreign_key_index_diagnostic_has_no_target_gaps() -> None:
    database_url = _test_database_url()
    _upgrade_test_database(database_url)

    engine = create_engine(database_url, pool_pre_ping=True)
    try:
        with engine.connect() as connection:
            issues = run_fk_index_diagnostics(connection)
    finally:
        engine.dispose()

    target_issues = [
        (issue.table, tuple(issue.columns), issue.constraint_name)
        for issue in issues
        if issue.table in CLINICAL_CARE_PLAN_FK_INDEXED_TABLES
    ]
    assert target_issues == []


def test_visit_appointment_foreign_key_indexes_exist() -> None:
    database_url = _test_database_url()
    _upgrade_test_database(database_url)

    expected_by_table: dict[str, dict[str, tuple[str, ...]]] = {}
    for table_name, index_name, expected_columns in _load_visit_appointment_fk_indexes():
        expected_by_table.setdefault(table_name, {})[index_name] = expected_columns

    engine = create_engine(database_url, pool_pre_ping=True)
    try:
        inspector = inspect(engine)
        for table_name, expected_indexes in expected_by_table.items():
            indexes = {
                index["name"]: tuple(index["column_names"] or ())
                for index in inspector.get_indexes(table_name)
            }
            for index_name, expected_columns in expected_indexes.items():
                assert indexes[index_name] == expected_columns
    finally:
        engine.dispose()


def test_visit_appointment_foreign_key_index_diagnostic_has_no_target_gaps() -> None:
    database_url = _test_database_url()
    _upgrade_test_database(database_url)

    engine = create_engine(database_url, pool_pre_ping=True)
    try:
        with engine.connect() as connection:
            issues = run_fk_index_diagnostics(connection)
    finally:
        engine.dispose()

    target_issues = [
        (issue.table, tuple(issue.columns), issue.constraint_name)
        for issue in issues
        if issue.table in VISIT_APPOINTMENT_FK_INDEXED_TABLES
    ]
    assert target_issues == []


def test_inpatient_care_team_vitals_foreign_key_indexes_exist() -> None:
    database_url = _test_database_url()
    _upgrade_test_database(database_url)

    expected_by_table: dict[str, dict[str, tuple[str, ...]]] = {}
    for table_name, index_name, expected_columns in _load_inpatient_care_team_vitals_fk_indexes():
        expected_by_table.setdefault(table_name, {})[index_name] = expected_columns

    engine = create_engine(database_url, pool_pre_ping=True)
    try:
        inspector = inspect(engine)
        for table_name, expected_indexes in expected_by_table.items():
            indexes = {
                index["name"]: tuple(index["column_names"] or ())
                for index in inspector.get_indexes(table_name)
            }
            for index_name, expected_columns in expected_indexes.items():
                assert indexes[index_name] == expected_columns
    finally:
        engine.dispose()


def test_inpatient_care_team_vitals_foreign_key_index_diagnostic_has_no_target_gaps() -> None:
    database_url = _test_database_url()
    _upgrade_test_database(database_url)

    engine = create_engine(database_url, pool_pre_ping=True)
    try:
        with engine.connect() as connection:
            issues = run_fk_index_diagnostics(connection)
    finally:
        engine.dispose()

    target_issues = [
        (issue.table, tuple(issue.columns), issue.constraint_name)
        for issue in issues
        if issue.table in INPATIENT_CARE_TEAM_VITALS_FK_INDEXED_TABLES
    ]
    assert target_issues == []


def test_insurance_authorization_policy_foreign_key_indexes_exist() -> None:
    database_url = _test_database_url()
    _upgrade_test_database(database_url)

    expected_by_table: dict[str, dict[str, tuple[str, ...]]] = {}
    for table_name, index_name, expected_columns in _load_insurance_authorization_policy_fk_indexes():
        expected_by_table.setdefault(table_name, {})[index_name] = expected_columns

    engine = create_engine(database_url, pool_pre_ping=True)
    try:
        inspector = inspect(engine)
        for table_name, expected_indexes in expected_by_table.items():
            indexes = {
                index["name"]: tuple(index["column_names"] or ())
                for index in inspector.get_indexes(table_name)
            }
            for index_name, expected_columns in expected_indexes.items():
                assert indexes[index_name] == expected_columns
    finally:
        engine.dispose()


def test_insurance_authorization_policy_foreign_key_index_diagnostic_has_no_target_gaps() -> None:
    database_url = _test_database_url()
    _upgrade_test_database(database_url)

    engine = create_engine(database_url, pool_pre_ping=True)
    try:
        with engine.connect() as connection:
            issues = run_fk_index_diagnostics(connection)
    finally:
        engine.dispose()

    target_issues = [
        (issue.table, tuple(issue.columns), issue.constraint_name)
        for issue in issues
        if issue.table in INSURANCE_AUTHORIZATION_POLICY_FK_INDEXED_TABLES
    ]
    assert target_issues == []


def test_inpatient_topology_foreign_key_indexes_exist() -> None:
    database_url = _test_database_url()
    _upgrade_test_database(database_url)

    expected_by_table: dict[str, dict[str, tuple[str, ...]]] = {}
    for table_name, index_name, expected_columns in _load_inpatient_topology_fk_indexes():
        expected_by_table.setdefault(table_name, {})[index_name] = expected_columns

    engine = create_engine(database_url, pool_pre_ping=True)
    try:
        inspector = inspect(engine)
        for table_name, expected_indexes in expected_by_table.items():
            indexes = {
                index["name"]: tuple(index["column_names"] or ())
                for index in inspector.get_indexes(table_name)
            }
            for index_name, expected_columns in expected_indexes.items():
                assert indexes[index_name] == expected_columns
    finally:
        engine.dispose()


def test_inpatient_topology_foreign_key_index_diagnostic_has_no_target_gaps() -> None:
    database_url = _test_database_url()
    _upgrade_test_database(database_url)

    engine = create_engine(database_url, pool_pre_ping=True)
    try:
        with engine.connect() as connection:
            issues = run_fk_index_diagnostics(connection)
    finally:
        engine.dispose()

    target_issues = [
        (issue.table, tuple(issue.columns), issue.constraint_name)
        for issue in issues
        if issue.table in INPATIENT_TOPOLOGY_FK_INDEXED_TABLES
    ]
    assert target_issues == []


def test_staff_scope_foreign_key_indexes_exist() -> None:
    database_url = _test_database_url()
    _upgrade_test_database(database_url)

    expected_by_table: dict[str, dict[str, tuple[str, ...]]] = {}
    for table_name, index_name, expected_columns in _load_staff_scope_fk_indexes():
        expected_by_table.setdefault(table_name, {})[index_name] = expected_columns

    engine = create_engine(database_url, pool_pre_ping=True)
    try:
        inspector = inspect(engine)
        for table_name, expected_indexes in expected_by_table.items():
            indexes = {
                index["name"]: tuple(index["column_names"] or ())
                for index in inspector.get_indexes(table_name)
            }
            for index_name, expected_columns in expected_indexes.items():
                assert indexes[index_name] == expected_columns
    finally:
        engine.dispose()


def test_staff_scope_foreign_key_index_diagnostic_has_no_target_gaps() -> None:
    database_url = _test_database_url()
    _upgrade_test_database(database_url)

    engine = create_engine(database_url, pool_pre_ping=True)
    try:
        with engine.connect() as connection:
            issues = run_fk_index_diagnostics(connection)
    finally:
        engine.dispose()

    target_issues = [
        (issue.table, tuple(issue.columns), issue.constraint_name)
        for issue in issues
        if issue.table in STAFF_SCOPE_FK_INDEXED_TABLES
    ]
    assert target_issues == []


def test_lab_residual_foreign_key_indexes_exist() -> None:
    database_url = _test_database_url()
    _upgrade_test_database(database_url)

    expected_by_table: dict[str, dict[str, tuple[str, ...]]] = {}
    for table_name, index_name, expected_columns in _load_lab_residual_fk_indexes():
        expected_by_table.setdefault(table_name, {})[index_name] = expected_columns

    engine = create_engine(database_url, pool_pre_ping=True)
    try:
        inspector = inspect(engine)
        for table_name, expected_indexes in expected_by_table.items():
            indexes = {
                index["name"]: tuple(index["column_names"] or ())
                for index in inspector.get_indexes(table_name)
            }
            for index_name, expected_columns in expected_indexes.items():
                assert indexes[index_name] == expected_columns
    finally:
        engine.dispose()


def test_lab_residual_foreign_key_index_diagnostic_has_no_target_gaps() -> None:
    database_url = _test_database_url()
    _upgrade_test_database(database_url)

    engine = create_engine(database_url, pool_pre_ping=True)
    try:
        with engine.connect() as connection:
            issues = run_fk_index_diagnostics(connection)
    finally:
        engine.dispose()

    target_issues = [
        (issue.table, tuple(issue.columns), issue.constraint_name)
        for issue in issues
        if issue.table in LAB_RESIDUAL_FK_INDEXED_TABLES
    ]
    assert target_issues == []


def test_pharmacy_residual_foreign_key_indexes_exist() -> None:
    database_url = _test_database_url()
    _upgrade_test_database(database_url)

    expected_by_table: dict[str, dict[str, tuple[str, ...]]] = {}
    for table_name, index_name, expected_columns in _load_pharmacy_residual_fk_indexes():
        expected_by_table.setdefault(table_name, {})[index_name] = expected_columns

    engine = create_engine(database_url, pool_pre_ping=True)
    try:
        inspector = inspect(engine)
        for table_name, expected_indexes in expected_by_table.items():
            indexes = {
                index["name"]: tuple(index["column_names"] or ())
                for index in inspector.get_indexes(table_name)
            }
            for index_name, expected_columns in expected_indexes.items():
                assert indexes[index_name] == expected_columns
    finally:
        engine.dispose()


def test_pharmacy_residual_foreign_key_index_diagnostic_has_no_target_gaps() -> None:
    database_url = _test_database_url()
    _upgrade_test_database(database_url)

    engine = create_engine(database_url, pool_pre_ping=True)
    try:
        with engine.connect() as connection:
            issues = run_fk_index_diagnostics(connection)
    finally:
        engine.dispose()

    target_issues = [
        (issue.table, tuple(issue.columns), issue.constraint_name)
        for issue in issues
        if issue.table in PHARMACY_RESIDUAL_FK_INDEXED_TABLES
    ]
    assert target_issues == []


def test_inventory_metadata_foreign_key_indexes_exist() -> None:
    database_url = _test_database_url()
    _upgrade_test_database(database_url)

    expected_by_table: dict[str, dict[str, tuple[str, ...]]] = {}
    for table_name, index_name, expected_columns in _load_inventory_metadata_fk_indexes():
        expected_by_table.setdefault(table_name, {})[index_name] = expected_columns

    engine = create_engine(database_url, pool_pre_ping=True)
    try:
        inspector = inspect(engine)
        for table_name, expected_indexes in expected_by_table.items():
            indexes = {
                index["name"]: tuple(index["column_names"] or ())
                for index in inspector.get_indexes(table_name)
            }
            for index_name, expected_columns in expected_indexes.items():
                assert indexes[index_name] == expected_columns
    finally:
        engine.dispose()


def test_inventory_metadata_foreign_key_index_diagnostic_has_no_target_gaps() -> None:
    database_url = _test_database_url()
    _upgrade_test_database(database_url)

    engine = create_engine(database_url, pool_pre_ping=True)
    try:
        with engine.connect() as connection:
            issues = run_fk_index_diagnostics(connection)
    finally:
        engine.dispose()

    target_issues = [
        (issue.table, tuple(issue.columns), issue.constraint_name)
        for issue in issues
        if issue.table in INVENTORY_METADATA_FK_INDEXED_TABLES
    ]
    assert target_issues == []


def test_ed_room_topology_foreign_key_indexes_exist() -> None:
    database_url = _test_database_url()
    _upgrade_test_database(database_url)

    expected_by_table: dict[str, dict[str, tuple[str, ...]]] = {}
    for table_name, index_name, expected_columns in _load_ed_room_topology_fk_indexes():
        expected_by_table.setdefault(table_name, {})[index_name] = expected_columns

    engine = create_engine(database_url, pool_pre_ping=True)
    try:
        inspector = inspect(engine)
        for table_name, expected_indexes in expected_by_table.items():
            indexes = {
                index["name"]: tuple(index["column_names"] or ())
                for index in inspector.get_indexes(table_name)
            }
            for index_name, expected_columns in expected_indexes.items():
                assert indexes[index_name] == expected_columns
    finally:
        engine.dispose()


def test_ed_room_topology_foreign_key_index_diagnostic_has_no_target_gaps() -> None:
    database_url = _test_database_url()
    _upgrade_test_database(database_url)

    engine = create_engine(database_url, pool_pre_ping=True)
    try:
        with engine.connect() as connection:
            issues = run_fk_index_diagnostics(connection)
    finally:
        engine.dispose()

    target_issues = [
        (issue.table, tuple(issue.columns), issue.constraint_name)
        for issue in issues
        if issue.table in ED_ROOM_TOPOLOGY_FK_INDEXED_TABLES
    ]
    assert target_issues == []


def test_clinical_residual_foreign_key_indexes_exist() -> None:
    database_url = _test_database_url()
    _upgrade_test_database(database_url)

    expected_by_table: dict[str, dict[str, tuple[str, ...]]] = {}
    for table_name, index_name, expected_columns in _load_clinical_residual_fk_indexes():
        expected_by_table.setdefault(table_name, {})[index_name] = expected_columns

    engine = create_engine(database_url, pool_pre_ping=True)
    try:
        inspector = inspect(engine)
        for table_name, expected_indexes in expected_by_table.items():
            indexes = {
                index["name"]: tuple(index["column_names"] or ())
                for index in inspector.get_indexes(table_name)
            }
            for index_name, expected_columns in expected_indexes.items():
                assert indexes[index_name] == expected_columns
    finally:
        engine.dispose()


def test_clinical_residual_foreign_key_index_diagnostic_has_no_target_gaps() -> None:
    database_url = _test_database_url()
    _upgrade_test_database(database_url)

    engine = create_engine(database_url, pool_pre_ping=True)
    try:
        with engine.connect() as connection:
            issues = run_fk_index_diagnostics(connection)
    finally:
        engine.dispose()

    target_issues = [
        (issue.table, tuple(issue.columns), issue.constraint_name)
        for issue in issues
        if issue.table in CLINICAL_RESIDUAL_FK_INDEXED_TABLES
    ]
    assert target_issues == []


def test_patient_insurance_foreign_key_indexes_exist() -> None:
    database_url = _test_database_url()
    _upgrade_test_database(database_url)

    expected_by_table: dict[str, dict[str, tuple[str, ...]]] = {}
    for table_name, index_name, expected_columns in _load_patient_insurance_fk_indexes():
        expected_by_table.setdefault(table_name, {})[index_name] = expected_columns

    engine = create_engine(database_url, pool_pre_ping=True)
    try:
        inspector = inspect(engine)
        for table_name, expected_indexes in expected_by_table.items():
            indexes = {
                index["name"]: tuple(index["column_names"] or ())
                for index in inspector.get_indexes(table_name)
            }
            for index_name, expected_columns in expected_indexes.items():
                assert indexes[index_name] == expected_columns
    finally:
        engine.dispose()


def test_patient_insurance_foreign_key_index_diagnostic_has_no_target_gaps() -> None:
    database_url = _test_database_url()
    _upgrade_test_database(database_url)

    engine = create_engine(database_url, pool_pre_ping=True)
    try:
        with engine.connect() as connection:
            issues = run_fk_index_diagnostics(connection)
    finally:
        engine.dispose()

    target_issues = [
        (issue.table, tuple(issue.columns), issue.constraint_name)
        for issue in issues
        if issue.table in PATIENT_INSURANCE_FK_INDEXED_TABLES
    ]
    assert target_issues == []


def test_inpatient_audit_event_foreign_key_indexes_exist() -> None:
    database_url = _test_database_url()
    _upgrade_test_database(database_url)

    expected_by_table: dict[str, dict[str, tuple[str, ...]]] = {}
    for table_name, index_name, expected_columns in _load_inpatient_audit_event_fk_indexes():
        expected_by_table.setdefault(table_name, {})[index_name] = expected_columns

    engine = create_engine(database_url, pool_pre_ping=True)
    try:
        inspector = inspect(engine)
        for table_name, expected_indexes in expected_by_table.items():
            indexes = {
                index["name"]: tuple(index["column_names"] or ())
                for index in inspector.get_indexes(table_name)
            }
            for index_name, expected_columns in expected_indexes.items():
                assert indexes[index_name] == expected_columns
    finally:
        engine.dispose()


def test_inpatient_audit_event_foreign_key_index_diagnostic_has_no_target_gaps() -> None:
    database_url = _test_database_url()
    _upgrade_test_database(database_url)

    engine = create_engine(database_url, pool_pre_ping=True)
    try:
        with engine.connect() as connection:
            issues = run_fk_index_diagnostics(connection)
    finally:
        engine.dispose()

    target_issues = [
        (issue.table, tuple(issue.columns), issue.constraint_name)
        for issue in issues
        if issue.table in INPATIENT_AUDIT_EVENT_FK_INDEXED_TABLES
    ]
    assert target_issues == []


def test_ai_audit_event_foreign_key_indexes_exist() -> None:
    database_url = _test_database_url()
    _upgrade_test_database(database_url)

    expected_by_table: dict[str, dict[str, tuple[str, ...]]] = {}
    for table_name, index_name, expected_columns in _load_ai_audit_event_fk_indexes():
        expected_by_table.setdefault(table_name, {})[index_name] = expected_columns

    engine = create_engine(database_url, pool_pre_ping=True)
    try:
        inspector = inspect(engine)
        for table_name, expected_indexes in expected_by_table.items():
            indexes = {
                index["name"]: tuple(index["column_names"] or ())
                for index in inspector.get_indexes(table_name)
            }
            for index_name, expected_columns in expected_indexes.items():
                assert indexes[index_name] == expected_columns
    finally:
        engine.dispose()


def test_ai_audit_event_foreign_key_index_diagnostic_has_no_target_gaps() -> None:
    database_url = _test_database_url()
    _upgrade_test_database(database_url)

    engine = create_engine(database_url, pool_pre_ping=True)
    try:
        with engine.connect() as connection:
            issues = run_fk_index_diagnostics(connection)
    finally:
        engine.dispose()

    target_issues = [
        (issue.table, tuple(issue.columns), issue.constraint_name)
        for issue in issues
        if issue.table in AI_AUDIT_EVENT_FK_INDEXED_TABLES
    ]
    assert target_issues == []


def test_revenue_audit_event_foreign_key_indexes_exist() -> None:
    database_url = _test_database_url()
    _upgrade_test_database(database_url)

    expected_by_table: dict[str, dict[str, tuple[str, ...]]] = {}
    for table_name, index_name, expected_columns in _load_revenue_audit_event_fk_indexes():
        expected_by_table.setdefault(table_name, {})[index_name] = expected_columns

    engine = create_engine(database_url, pool_pre_ping=True)
    try:
        inspector = inspect(engine)
        for table_name, expected_indexes in expected_by_table.items():
            indexes = {
                index["name"]: tuple(index["column_names"] or ())
                for index in inspector.get_indexes(table_name)
            }
            for index_name, expected_columns in expected_indexes.items():
                assert indexes[index_name] == expected_columns
    finally:
        engine.dispose()


def test_revenue_audit_event_foreign_key_index_diagnostic_has_no_target_gaps() -> None:
    database_url = _test_database_url()
    _upgrade_test_database(database_url)

    engine = create_engine(database_url, pool_pre_ping=True)
    try:
        with engine.connect() as connection:
            issues = run_fk_index_diagnostics(connection)
    finally:
        engine.dispose()

    target_issues = [
        (issue.table, tuple(issue.columns), issue.constraint_name)
        for issue in issues
        if issue.table in REVENUE_AUDIT_EVENT_FK_INDEXED_TABLES
    ]
    assert target_issues == []


def test_care_setting_audit_event_foreign_key_indexes_exist() -> None:
    database_url = _test_database_url()
    _upgrade_test_database(database_url)

    expected_by_table: dict[str, dict[str, tuple[str, ...]]] = {}
    for table_name, index_name, expected_columns in _load_care_setting_audit_event_fk_indexes():
        expected_by_table.setdefault(table_name, {})[index_name] = expected_columns

    engine = create_engine(database_url, pool_pre_ping=True)
    try:
        inspector = inspect(engine)
        for table_name, expected_indexes in expected_by_table.items():
            indexes = {
                index["name"]: tuple(index["column_names"] or ())
                for index in inspector.get_indexes(table_name)
            }
            for index_name, expected_columns in expected_indexes.items():
                assert indexes[index_name] == expected_columns
    finally:
        engine.dispose()


def test_care_setting_audit_event_foreign_key_index_diagnostic_has_no_target_gaps() -> None:
    database_url = _test_database_url()
    _upgrade_test_database(database_url)

    engine = create_engine(database_url, pool_pre_ping=True)
    try:
        with engine.connect() as connection:
            issues = run_fk_index_diagnostics(connection)
    finally:
        engine.dispose()

    target_issues = [
        (issue.table, tuple(issue.columns), issue.constraint_name)
        for issue in issues
        if issue.table in CARE_SETTING_AUDIT_EVENT_FK_INDEXED_TABLES
    ]
    assert target_issues == []


def test_ancillary_audit_event_foreign_key_indexes_exist() -> None:
    database_url = _test_database_url()
    _upgrade_test_database(database_url)

    expected_by_table: dict[str, dict[str, tuple[str, ...]]] = {}
    for table_name, index_name, expected_columns in _load_ancillary_audit_event_fk_indexes():
        expected_by_table.setdefault(table_name, {})[index_name] = expected_columns

    engine = create_engine(database_url, pool_pre_ping=True)
    try:
        inspector = inspect(engine)
        for table_name, expected_indexes in expected_by_table.items():
            indexes = {
                index["name"]: tuple(index["column_names"] or ())
                for index in inspector.get_indexes(table_name)
            }
            for index_name, expected_columns in expected_indexes.items():
                assert indexes[index_name] == expected_columns
    finally:
        engine.dispose()


def test_ancillary_audit_event_foreign_key_index_diagnostic_has_no_target_gaps() -> None:
    database_url = _test_database_url()
    _upgrade_test_database(database_url)

    engine = create_engine(database_url, pool_pre_ping=True)
    try:
        with engine.connect() as connection:
            issues = run_fk_index_diagnostics(connection)
    finally:
        engine.dispose()

    target_issues = [
        (issue.table, tuple(issue.columns), issue.constraint_name)
        for issue in issues
        if issue.table in ANCILLARY_AUDIT_EVENT_FK_INDEXED_TABLES
    ]
    assert target_issues == []


def test_pharmacy_audit_event_foreign_key_indexes_exist() -> None:
    database_url = _test_database_url()
    _upgrade_test_database(database_url)

    expected_by_table: dict[str, dict[str, tuple[str, ...]]] = {}
    for table_name, index_name, expected_columns in _load_pharmacy_audit_event_fk_indexes():
        expected_by_table.setdefault(table_name, {})[index_name] = expected_columns

    engine = create_engine(database_url, pool_pre_ping=True)
    try:
        inspector = inspect(engine)
        for table_name, expected_indexes in expected_by_table.items():
            indexes = {
                index["name"]: tuple(index["column_names"] or ())
                for index in inspector.get_indexes(table_name)
            }
            for index_name, expected_columns in expected_indexes.items():
                assert indexes[index_name] == expected_columns
    finally:
        engine.dispose()


def test_pharmacy_audit_event_foreign_key_index_diagnostic_has_no_target_gaps() -> None:
    database_url = _test_database_url()
    _upgrade_test_database(database_url)

    engine = create_engine(database_url, pool_pre_ping=True)
    try:
        with engine.connect() as connection:
            issues = run_fk_index_diagnostics(connection)
    finally:
        engine.dispose()

    target_issues = [
        (issue.table, tuple(issue.columns), issue.constraint_name)
        for issue in issues
        if issue.table in PHARMACY_AUDIT_EVENT_FK_INDEXED_TABLES
    ]
    assert target_issues == []


def test_inventory_audit_event_foreign_key_indexes_exist() -> None:
    database_url = _test_database_url()
    _upgrade_test_database(database_url)

    expected_by_table: dict[str, dict[str, tuple[str, ...]]] = {}
    for table_name, index_name, expected_columns in _load_inventory_audit_event_fk_indexes():
        expected_by_table.setdefault(table_name, {})[index_name] = expected_columns

    engine = create_engine(database_url, pool_pre_ping=True)
    try:
        inspector = inspect(engine)
        for table_name, expected_indexes in expected_by_table.items():
            indexes = {
                index["name"]: tuple(index["column_names"] or ())
                for index in inspector.get_indexes(table_name)
            }
            for index_name, expected_columns in expected_indexes.items():
                assert indexes[index_name] == expected_columns
    finally:
        engine.dispose()


def test_inventory_audit_event_foreign_key_index_diagnostic_has_no_target_gaps() -> None:
    database_url = _test_database_url()
    _upgrade_test_database(database_url)

    engine = create_engine(database_url, pool_pre_ping=True)
    try:
        with engine.connect() as connection:
            issues = run_fk_index_diagnostics(connection)
    finally:
        engine.dispose()

    target_issues = [
        (issue.table, tuple(issue.columns), issue.constraint_name)
        for issue in issues
        if issue.table in INVENTORY_AUDIT_EVENT_FK_INDEXED_TABLES
    ]
    assert target_issues == []


def test_foreign_key_index_diagnostic_has_no_gaps_at_head() -> None:
    database_url = _test_database_url()
    _upgrade_test_database(database_url)

    engine = create_engine(database_url, pool_pre_ping=True)
    try:
        with engine.connect() as connection:
            issues = run_fk_index_diagnostics(connection)
    finally:
        engine.dispose()

    assert issues == []


def test_ai_notification_tenant_integrity_constraints_exist() -> None:
    database_url = _test_database_url()
    _upgrade_test_database(database_url)

    engine = create_engine(database_url, pool_pre_ping=True)
    try:
        inspector = inspect(engine)

        for table_name, constraint_name in AI_TENANT_IDENTITY_CONSTRAINTS:
            constraints = {
                constraint["name"]: tuple(constraint["column_names"] or ())
                for constraint in inspector.get_unique_constraints(table_name)
            }
            assert constraints[constraint_name] == ("hospital_id", "id")

        for table_name, constraint_name, constrained_columns, referred_table, referred_columns in (
            AI_NOTIFICATION_TENANT_FK_CONSTRAINTS
        ):
            foreign_key = _foreign_keys_by_name(engine, table_name)[constraint_name]
            assert tuple(foreign_key["constrained_columns"] or ()) == constrained_columns
            assert foreign_key["referred_table"] == referred_table
            assert tuple(foreign_key["referred_columns"] or ()) == referred_columns

        for table_name, constraint_name, constrained_columns in AI_NOTIFICATION_MEMBERSHIP_FK_CONSTRAINTS:
            foreign_key = _foreign_keys_by_name(engine, table_name)[constraint_name]
            assert tuple(foreign_key["constrained_columns"] or ()) == constrained_columns
            assert foreign_key["referred_table"] == "user_hospital_memberships"
            assert tuple(foreign_key["referred_columns"] or ()) == ("hospital_id", "user_id")
    finally:
        engine.dispose()


def test_module_audit_tenant_integrity_constraints_exist() -> None:
    database_url = _test_database_url()
    _upgrade_test_database(database_url)

    engine = create_engine(database_url, pool_pre_ping=True)
    try:
        for table_name, constraint_name, constrained_columns, referred_table in MODULE_AUDIT_TENANT_FK_CONSTRAINTS:
            foreign_key = _foreign_keys_by_name(engine, table_name)[constraint_name]
            assert tuple(foreign_key["constrained_columns"] or ()) == constrained_columns
            assert foreign_key["referred_table"] == referred_table
            assert tuple(foreign_key["referred_columns"] or ()) == ("hospital_id", "id")

        for table_name, constraint_name, constrained_columns in MODULE_AUDIT_MEMBERSHIP_FK_CONSTRAINTS:
            foreign_key = _foreign_keys_by_name(engine, table_name)[constraint_name]
            assert tuple(foreign_key["constrained_columns"] or ()) == constrained_columns
            assert foreign_key["referred_table"] == "user_hospital_memberships"
            assert tuple(foreign_key["referred_columns"] or ()) == ("hospital_id", "user_id")
    finally:
        engine.dispose()


def test_user_notification_state_tenant_integrity_constraints_exist() -> None:
    database_url = _test_database_url()
    _upgrade_test_database(database_url)

    engine = create_engine(database_url, pool_pre_ping=True)
    try:
        inspector = inspect(engine)
        columns = {column["name"]: column for column in inspector.get_columns("user_notification_states")}
        assert columns["hospital_id"]["nullable"] is False

        foreign_keys = _foreign_keys_by_name(engine, "user_notification_states")
        for constraint_name, constrained_columns, referred_table, referred_columns in (
            USER_NOTIFICATION_STATE_FK_CONSTRAINTS
        ):
            foreign_key = foreign_keys[constraint_name]
            assert tuple(foreign_key["constrained_columns"] or ()) == constrained_columns
            assert foreign_key["referred_table"] == referred_table
            assert tuple(foreign_key["referred_columns"] or ()) == referred_columns

        for constraint_name, constrained_columns in USER_NOTIFICATION_STATE_MEMBERSHIP_FK_CONSTRAINTS:
            foreign_key = foreign_keys[constraint_name]
            assert tuple(foreign_key["constrained_columns"] or ()) == constrained_columns
            assert foreign_key["referred_table"] == "user_hospital_memberships"
            assert tuple(foreign_key["referred_columns"] or ()) == ("hospital_id", "user_id")
    finally:
        engine.dispose()


def test_user_default_hospital_membership_rejects_duplicate_default_for_one_user() -> None:
    database_url = _test_database_url()
    _upgrade_test_database(database_url)

    engine = create_engine(database_url, pool_pre_ping=True)
    user_id = uuid4()
    hospital_a_id = uuid4()
    hospital_b_id = uuid4()
    try:
        indexes = {index["name"]: index for index in inspect(engine).get_indexes("user_hospital_memberships")}
        default_index = indexes[USER_DEFAULT_HOSPITAL_MEMBERSHIP_INDEX]
        assert tuple(default_index["column_names"] or ()) == ("user_id",)
        assert default_index["unique"] is True

        with engine.begin() as connection:
            _insert_membership_hospital(connection, hospital_id=hospital_a_id, short_name="Default UQ A")
            _insert_membership_hospital(connection, hospital_id=hospital_b_id, short_name="Default UQ B")
            _insert_membership_user(connection, user_id=user_id, email_prefix="default-uq")
            _insert_hospital_membership(
                connection,
                membership_id=uuid4(),
                user_id=user_id,
                hospital_id=hospital_a_id,
                is_default=True,
            )

        with pytest.raises(IntegrityError):
            with engine.begin() as connection:
                _insert_hospital_membership(
                    connection,
                    membership_id=uuid4(),
                    user_id=user_id,
                    hospital_id=hospital_b_id,
                    is_default=True,
                )
    finally:
        engine.dispose()


def test_user_default_hospital_membership_allows_one_default_and_multiple_non_defaults() -> None:
    database_url = _test_database_url()
    _upgrade_test_database(database_url)

    engine = create_engine(database_url, pool_pre_ping=True)
    user_id = uuid4()
    default_hospital_id = uuid4()
    non_default_a_id = uuid4()
    non_default_b_id = uuid4()
    try:
        with engine.begin() as connection:
            _insert_membership_hospital(connection, hospital_id=default_hospital_id, short_name="Default OK")
            _insert_membership_hospital(connection, hospital_id=non_default_a_id, short_name="Nondefault A")
            _insert_membership_hospital(connection, hospital_id=non_default_b_id, short_name="Nondefault B")
            _insert_membership_user(connection, user_id=user_id, email_prefix="default-ok")
            _insert_hospital_membership(
                connection,
                membership_id=uuid4(),
                user_id=user_id,
                hospital_id=default_hospital_id,
                is_default=True,
            )
            _insert_hospital_membership(
                connection,
                membership_id=uuid4(),
                user_id=user_id,
                hospital_id=non_default_a_id,
                is_default=False,
            )
            _insert_hospital_membership(
                connection,
                membership_id=uuid4(),
                user_id=user_id,
                hospital_id=non_default_b_id,
                is_default=False,
            )
    finally:
        engine.dispose()


def test_user_default_hospital_membership_allows_different_users_each_with_default() -> None:
    database_url = _test_database_url()
    _upgrade_test_database(database_url)

    engine = create_engine(database_url, pool_pre_ping=True)
    hospital_id = uuid4()
    user_a_id = uuid4()
    user_b_id = uuid4()
    try:
        with engine.begin() as connection:
            _insert_membership_hospital(connection, hospital_id=hospital_id, short_name="Shared Default")
            _insert_membership_user(connection, user_id=user_a_id, email_prefix="shared-default-a")
            _insert_membership_user(connection, user_id=user_b_id, email_prefix="shared-default-b")
            _insert_hospital_membership(
                connection,
                membership_id=uuid4(),
                user_id=user_a_id,
                hospital_id=hospital_id,
                is_default=True,
            )
            _insert_hospital_membership(
                connection,
                membership_id=uuid4(),
                user_id=user_b_id,
                hospital_id=hospital_id,
                is_default=True,
            )
    finally:
        engine.dispose()


def test_visit_appointment_partial_unique_index_enforces_non_null_only() -> None:
    database_url = _test_database_url()
    _upgrade_test_database(database_url)

    engine = create_engine(database_url, pool_pre_ping=True)
    hospital_id = uuid4()
    user_id = uuid4()
    patient_id = uuid4()
    appointment_id = uuid4()
    try:
        indexes = {index["name"]: index for index in inspect(engine).get_indexes("visits")}
        appointment_index = indexes[VISIT_APPOINTMENT_UNIQUE_INDEX]
        assert tuple(appointment_index["column_names"] or ()) == ("hospital_id", "appointment_id")
        assert appointment_index["unique"] is True

        with engine.begin() as connection:
            connection.execute(
                text(
                    """
                    insert into hospitals (id, name, short_name, timezone, country, is_active)
                    values (:hospital_id, :hospital_name, 'Visit UQ', 'UTC', 'US', true)
                    """
                ),
                {"hospital_id": hospital_id, "hospital_name": f"Visit UQ Hospital {hospital_id}"},
            )
            connection.execute(
                text(
                    """
                    insert into users (id, email, hashed_password, full_name, role, is_active)
                    values (:user_id, :email, 'hashed', 'Visit UQ Doctor', cast('doctor' as user_role), true)
                    """
                ),
                {"user_id": user_id, "email": f"visit-uq-{user_id}@example.com"},
            )
            connection.execute(
                text(
                    """
                    insert into user_hospital_memberships (
                        id,
                        user_id,
                        hospital_id,
                        role,
                        is_active,
                        is_default
                    )
                    values (
                        :membership_id,
                        :user_id,
                        :hospital_id,
                        cast('doctor' as user_role),
                        true,
                        true
                    )
                    """
                ),
                {"membership_id": uuid4(), "user_id": user_id, "hospital_id": hospital_id},
            )
            connection.execute(
                text(
                    """
                    insert into patients (
                        id,
                        hospital_id,
                        medical_record_number,
                        first_name,
                        last_name,
                        date_of_birth,
                        status,
                        is_deleted
                    )
                    values (
                        :patient_id,
                        :hospital_id,
                        :mrn,
                        'Visit',
                        'AppointmentUnique',
                        '1990-01-01',
                        'active',
                        false
                    )
                    """
                ),
                {"patient_id": patient_id, "hospital_id": hospital_id, "mrn": f"TEST-MRN-VISIT-UQ-{patient_id}"},
            )
            connection.execute(
                text(
                    """
                    insert into appointments (
                        id,
                        hospital_id,
                        patient_id,
                        doctor_id,
                        care_setting,
                        appointment_datetime,
                        status
                    )
                    values (
                        :appointment_id,
                        :hospital_id,
                        :patient_id,
                        :doctor_id,
                        'ambulator',
                        :appointment_datetime,
                        'scheduled'
                    )
                    """
                ),
                {
                    "appointment_id": appointment_id,
                    "hospital_id": hospital_id,
                    "patient_id": patient_id,
                    "doctor_id": user_id,
                    "appointment_datetime": datetime(2026, 6, 11, 9, tzinfo=timezone.utc),
                },
            )
            connection.execute(
                text(
                    """
                    insert into visits (
                        id,
                        hospital_id,
                        patient_id,
                        appointment_id,
                        attending_doctor_id,
                        care_setting,
                        visit_type,
                        service_type,
                        reason_for_visit,
                        status
                    )
                    values (
                        :visit_id,
                        :hospital_id,
                        :patient_id,
                        :appointment_id,
                        :doctor_id,
                        'ambulator',
                        'outpatient',
                        'consultation',
                        'Initial check-in',
                        'checked_in'
                    )
                    """
                ),
                {
                    "visit_id": uuid4(),
                    "hospital_id": hospital_id,
                    "patient_id": patient_id,
                    "appointment_id": appointment_id,
                    "doctor_id": user_id,
                },
            )

        with pytest.raises(IntegrityError):
            with engine.begin() as connection:
                connection.execute(
                    text(
                        """
                        insert into visits (
                            id,
                            hospital_id,
                            patient_id,
                            appointment_id,
                            attending_doctor_id,
                            care_setting,
                            visit_type,
                            service_type,
                            reason_for_visit,
                            status
                        )
                        values (
                            :visit_id,
                            :hospital_id,
                            :patient_id,
                            :appointment_id,
                            :doctor_id,
                            'ambulator',
                            'outpatient',
                            'consultation',
                            'Concurrent duplicate check-in',
                            'checked_in'
                        )
                        """
                    ),
                    {
                        "visit_id": uuid4(),
                        "hospital_id": hospital_id,
                        "patient_id": patient_id,
                        "appointment_id": appointment_id,
                        "doctor_id": user_id,
                    },
                )

        with engine.begin() as connection:
            connection.execute(
                text(
                    """
                    insert into visits (
                        id,
                        hospital_id,
                        patient_id,
                        appointment_id,
                        attending_doctor_id,
                        care_setting,
                        visit_type,
                        service_type,
                        reason_for_visit,
                        status
                    )
                    values
                        (
                            :walk_in_visit_a_id,
                            :hospital_id,
                            :patient_id,
                            null,
                            :doctor_id,
                            'ambulator',
                            'outpatient',
                            'consultation',
                            'Walk-in A',
                            'checked_in'
                        ),
                        (
                            :walk_in_visit_b_id,
                            :hospital_id,
                            :patient_id,
                            null,
                            :doctor_id,
                            'ambulator',
                            'outpatient',
                            'consultation',
                            'Walk-in B',
                            'checked_in'
                        )
                    """
                ),
                {
                    "walk_in_visit_a_id": uuid4(),
                    "walk_in_visit_b_id": uuid4(),
                    "hospital_id": hospital_id,
                    "patient_id": patient_id,
                    "doctor_id": user_id,
                },
            )
    finally:
        engine.dispose()


def test_inventory_stock_lot_identity_rejects_duplicate_null_heavy_identity() -> None:
    database_url = _test_database_url()
    _upgrade_test_database(database_url)

    engine = create_engine(database_url, pool_pre_ping=True)
    hospital_id = uuid4()
    item_id = uuid4()
    department_a_id = uuid4()
    department_b_id = uuid4()
    location_a_id = uuid4()
    location_b_id = uuid4()
    try:
        constraints = {constraint["name"]: constraint for constraint in inspect(engine).get_unique_constraints("inventory_stock_lots")}
        stock_lot_constraint = constraints[STOCK_LOT_IDENTITY_CONSTRAINT]
        assert tuple(stock_lot_constraint["column_names"] or ()) == (
            "hospital_id",
            "item_id",
            "department_id",
            "location_id",
            "lot_number",
            "batch_number",
            "serial_number",
        )
        assert stock_lot_constraint["dialect_options"]["postgresql_nulls_not_distinct"] is True

        with engine.begin() as connection:
            _insert_inventory_stock_lot_fixture(
                connection,
                hospital_id=hospital_id,
                item_id=item_id,
                department_a_id=department_a_id,
                department_b_id=department_b_id,
                location_a_id=location_a_id,
                location_b_id=location_b_id,
            )
            _insert_inventory_stock_lot(
                connection,
                stock_lot_id=uuid4(),
                hospital_id=hospital_id,
                item_id=item_id,
            )

        with pytest.raises(IntegrityError):
            with engine.begin() as connection:
                _insert_inventory_stock_lot(
                    connection,
                    stock_lot_id=uuid4(),
                    hospital_id=hospital_id,
                    item_id=item_id,
                )
    finally:
        engine.dispose()


def test_inventory_stock_lot_identity_rejects_duplicate_fully_populated_identity() -> None:
    database_url = _test_database_url()
    _upgrade_test_database(database_url)

    engine = create_engine(database_url, pool_pre_ping=True)
    hospital_id = uuid4()
    item_id = uuid4()
    department_a_id = uuid4()
    department_b_id = uuid4()
    location_a_id = uuid4()
    location_b_id = uuid4()
    try:
        with engine.begin() as connection:
            _insert_inventory_stock_lot_fixture(
                connection,
                hospital_id=hospital_id,
                item_id=item_id,
                department_a_id=department_a_id,
                department_b_id=department_b_id,
                location_a_id=location_a_id,
                location_b_id=location_b_id,
            )
            _insert_inventory_stock_lot(
                connection,
                stock_lot_id=uuid4(),
                hospital_id=hospital_id,
                item_id=item_id,
                department_id=department_a_id,
                location_id=location_a_id,
                lot_number="LOT-FULL",
                batch_number="BATCH-FULL",
                serial_number="SERIAL-FULL",
            )

        with pytest.raises(IntegrityError):
            with engine.begin() as connection:
                _insert_inventory_stock_lot(
                    connection,
                    stock_lot_id=uuid4(),
                    hospital_id=hospital_id,
                    item_id=item_id,
                    department_id=department_a_id,
                    location_id=location_a_id,
                    lot_number="LOT-FULL",
                    batch_number="BATCH-FULL",
                    serial_number="SERIAL-FULL",
                )
    finally:
        engine.dispose()


def test_inventory_stock_lot_identity_allows_different_department_or_location() -> None:
    database_url = _test_database_url()
    _upgrade_test_database(database_url)

    engine = create_engine(database_url, pool_pre_ping=True)
    hospital_id = uuid4()
    item_id = uuid4()
    department_a_id = uuid4()
    department_b_id = uuid4()
    location_a_id = uuid4()
    location_b_id = uuid4()
    try:
        with engine.begin() as connection:
            _insert_inventory_stock_lot_fixture(
                connection,
                hospital_id=hospital_id,
                item_id=item_id,
                department_a_id=department_a_id,
                department_b_id=department_b_id,
                location_a_id=location_a_id,
                location_b_id=location_b_id,
            )
            _insert_inventory_stock_lot(
                connection,
                stock_lot_id=uuid4(),
                hospital_id=hospital_id,
                item_id=item_id,
                department_id=department_a_id,
                location_id=location_a_id,
                lot_number="LOT-SCOPE",
                batch_number="BATCH-SCOPE",
                serial_number="SERIAL-SCOPE",
            )
            _insert_inventory_stock_lot(
                connection,
                stock_lot_id=uuid4(),
                hospital_id=hospital_id,
                item_id=item_id,
                department_id=department_b_id,
                location_id=location_a_id,
                lot_number="LOT-SCOPE",
                batch_number="BATCH-SCOPE",
                serial_number="SERIAL-SCOPE",
            )
            _insert_inventory_stock_lot(
                connection,
                stock_lot_id=uuid4(),
                hospital_id=hospital_id,
                item_id=item_id,
                department_id=department_a_id,
                location_id=location_b_id,
                lot_number="LOT-SCOPE",
                batch_number="BATCH-SCOPE",
                serial_number="SERIAL-SCOPE",
            )
    finally:
        engine.dispose()


def test_patient_queries_are_scoped_by_hospital() -> None:
    database_url = _test_database_url()
    _upgrade_test_database(database_url)

    engine = create_engine(database_url, pool_pre_ping=True)
    hospital_a_id = uuid4()
    hospital_b_id = uuid4()
    user_id = uuid4()
    patient_a_id = uuid4()
    patient_b_id = uuid4()
    try:
        with Session(engine) as session:
            user = User(
                id=user_id,
                email=f"tenant-test-{user_id}@example.com",
                hashed_password="hashed",
                full_name="Tenant Test Admin",
                role=UserRole.admin,
                is_active=True,
            )
            hospital_a = Hospital(
                id=hospital_a_id,
                name="Tenant A Hospital",
                short_name="Tenant A",
                timezone="UTC",
                country="US",
                is_active=True,
            )
            hospital_b = Hospital(
                id=hospital_b_id,
                name="Tenant B Hospital",
                short_name="Tenant B",
                timezone="UTC",
                country="US",
                is_active=True,
            )
            session.add_all([user, hospital_a, hospital_b])
            session.flush()
            session.add_all(
                [
                    UserHospitalMembership(
                        user_id=user_id,
                        hospital_id=hospital_a_id,
                        role=UserRole.admin,
                        is_active=True,
                        is_default=True,
                    ),
                    UserHospitalMembership(
                        user_id=user_id,
                        hospital_id=hospital_b_id,
                        role=UserRole.admin,
                        is_active=True,
                        is_default=False,
                    ),
                    Patient(
                        id=patient_a_id,
                        hospital_id=hospital_a_id,
                        medical_record_number="TEST-MRN-TENANT",
                        first_name="Tenant",
                        last_name="Alpha",
                        date_of_birth=date(1990, 1, 1),
                        status="active",
                        is_deleted=False,
                    ),
                    Patient(
                        id=patient_b_id,
                        hospital_id=hospital_b_id,
                        medical_record_number="TEST-MRN-TENANT",
                        first_name="Tenant",
                        last_name="Beta",
                        date_of_birth=date(1990, 1, 1),
                        status="active",
                        is_deleted=False,
                    ),
                ]
            )
            session.commit()

            hospital_a_patients = get_patients(session, hospital_id=hospital_a_id, current_user=user)

            assert [patient.id for patient in hospital_a_patients] == [patient_a_id]
            assert count_patients(session, hospital_id=hospital_a_id, current_user=user) == 1
            assert get_patient_by_mrn(session, "TEST-MRN-TENANT", hospital_id=hospital_a_id).id == patient_a_id
            assert get_patient_by_mrn(session, "TEST-MRN-TENANT", hospital_id=hospital_b_id).id == patient_b_id
    finally:
        engine.dispose()


def test_audit_logs_follow_active_hospital() -> None:
    database_url = _test_database_url()
    _upgrade_test_database(database_url)

    engine = create_engine(database_url, pool_pre_ping=True)
    hospital_a_id = uuid4()
    hospital_b_id = uuid4()
    user_id = uuid4()
    try:
        with Session(engine) as session:
            user = User(
                id=user_id,
                email=f"tenant-audit-{user_id}@example.com",
                hashed_password="hashed",
                full_name="Tenant Audit Admin",
                role=UserRole.admin,
                is_active=True,
            )
            hospital_a = Hospital(
                id=hospital_a_id,
                name=f"Tenant A Audit {hospital_a_id}",
                short_name="Tenant A",
                timezone="UTC",
                country="US",
                is_active=True,
            )
            hospital_b = Hospital(
                id=hospital_b_id,
                name=f"Tenant B Audit {hospital_b_id}",
                short_name="Tenant B",
                timezone="UTC",
                country="US",
                is_active=True,
            )
            session.add_all([user, hospital_a, hospital_b])
            session.flush()
            session.add_all(
                [
                    UserHospitalMembership(
                        user_id=user_id,
                        hospital_id=hospital_a_id,
                        role=UserRole.admin,
                        is_active=True,
                        is_default=True,
                    ),
                    UserHospitalMembership(
                        user_id=user_id,
                        hospital_id=hospital_b_id,
                        role=UserRole.admin,
                        is_active=True,
                        is_default=False,
                    ),
                ]
            )
            session.commit()

            set_session_tenant(session, hospital_a_id)
            audit_a = record_audit_log(
                session,
                actor_id=user_id,
                action="tenant_a_action",
                entity_type="tenant_test",
            )

            set_session_tenant(session, hospital_b_id)
            audit_b = record_audit_log(
                session,
                actor_id=user_id,
                action="tenant_b_action",
                entity_type="tenant_test",
            )

            assert audit_a.hospital_id == hospital_a_id
            assert audit_b.hospital_id == hospital_b_id
            assert [log.id for log in get_audit_logs(session, hospital_id=hospital_b_id)] == [audit_b.id]

            set_session_tenant(session, hospital_a_id)
            assert [log.id for log in get_audit_logs(session, hospital_id=hospital_a_id)] == [audit_a.id]
    finally:
        engine.dispose()


def test_audit_logs_are_immutable_at_database_level() -> None:
    database_url = _test_database_url()
    _upgrade_test_database(database_url)

    engine = create_engine(database_url, pool_pre_ping=True)
    audit_id = uuid4()
    try:
        with engine.begin() as connection:
            connection.execute(
                text(
                    """
                    insert into audit_logs (
                        id,
                        hospital_id,
                        action,
                        entity_type,
                        entity_id
                    )
                    values (
                        :audit_id,
                        :hospital_id,
                        'immutability_test',
                        'audit_log',
                        :audit_id_text
                    )
                    """
                ),
                {
                    "audit_id": audit_id,
                    "hospital_id": DEFAULT_HOSPITAL_ID,
                    "audit_id_text": str(audit_id),
                },
            )

        with pytest.raises(DBAPIError, match="audit_logs rows are immutable"):
            with engine.begin() as connection:
                connection.execute(
                    text("update audit_logs set action = 'updated' where id = :audit_id"),
                    {"audit_id": audit_id},
                )

        with pytest.raises(DBAPIError, match="audit_logs rows are immutable"):
            with engine.begin() as connection:
                connection.execute(
                    text("delete from audit_logs where id = :audit_id"),
                    {"audit_id": audit_id},
                )

        with engine.begin() as connection:
            connection.execute(text("set local app.audit_logs_mutable = 'on'"))
            connection.execute(text("delete from audit_logs where id = :audit_id"), {"audit_id": audit_id})
    finally:
        engine.dispose()


def test_module_audit_events_are_immutable_at_database_level() -> None:
    database_url = _test_database_url()
    _upgrade_test_database(database_url)

    engine = create_engine(database_url, pool_pre_ping=True)
    try:
        for table_name in MODULE_AUDIT_EVENT_TABLES:
            event_id = uuid4()
            with engine.begin() as connection:
                _insert_module_audit_event(connection, table_name=table_name, event_id=event_id)

            with engine.begin() as connection:
                inserted_action = connection.execute(
                    text(f"select action from {table_name} where id = :event_id"),
                    {"event_id": event_id},
                ).scalar_one()
            assert inserted_action == "created"

            with pytest.raises(DBAPIError, match=f"{table_name} rows are immutable"):
                with engine.begin() as connection:
                    connection.execute(
                        text(f"update {table_name} set action = 'updated' where id = :event_id"),
                        {"event_id": event_id},
                    )

            with pytest.raises(DBAPIError, match=f"{table_name} rows are immutable"):
                with engine.begin() as connection:
                    connection.execute(
                        text(f"delete from {table_name} where id = :event_id"),
                        {"event_id": event_id},
                    )

            with engine.begin() as connection:
                connection.execute(text("set local app.module_audit_events_mutable = 'on'"))
                connection.execute(
                    text(f"update {table_name} set action = 'bypassed_update' where id = :event_id"),
                    {"event_id": event_id},
                )
                bypassed_action = connection.execute(
                    text(f"select action from {table_name} where id = :event_id"),
                    {"event_id": event_id},
                ).scalar_one()
                assert bypassed_action == "bypassed_update"
                connection.execute(
                    text(f"delete from {table_name} where id = :event_id"),
                    {"event_id": event_id},
                )

            with engine.begin() as connection:
                remaining_count = connection.execute(
                    text(f"select count(*) from {table_name} where id = :event_id"),
                    {"event_id": event_id},
                ).scalar_one()
            assert remaining_count == 0
    finally:
        engine.dispose()


def test_user_queries_are_scoped_by_hospital_membership() -> None:
    database_url = _test_database_url()
    _upgrade_test_database(database_url)

    engine = create_engine(database_url, pool_pre_ping=True)
    hospital_a_id = uuid4()
    hospital_b_id = uuid4()
    try:
        with Session(engine) as session:
            session.add_all(
                [
                    Hospital(
                        id=hospital_a_id,
                        name=f"Tenant A Users {hospital_a_id}",
                        short_name="Tenant A",
                        timezone="UTC",
                        country="US",
                        is_active=True,
                    ),
                    Hospital(
                        id=hospital_b_id,
                        name=f"Tenant B Users {hospital_b_id}",
                        short_name="Tenant B",
                        timezone="UTC",
                        country="US",
                        is_active=True,
                    ),
                ]
            )
            session.commit()

            user_a = create_user(
                session,
                UserCreate(
                    email=f"tenant-user-a-{hospital_a_id}@example.com",
                    password="Password123!",
                    full_name="Tenant A User",
                    role=UserRole.receptionist,
                ),
                hospital_id=hospital_a_id,
            )
            user_b = create_user(
                session,
                UserCreate(
                    email=f"tenant-user-b-{hospital_b_id}@example.com",
                    password="Password123!",
                    full_name="Tenant B User",
                    role=UserRole.receptionist,
                ),
                hospital_id=hospital_b_id,
            )

            assert [user.id for user in get_users_in_hospital(session, hospital_id=hospital_a_id)] == [user_a.id]
            assert get_user_in_hospital(session, user_id=user_a.id, hospital_id=hospital_a_id).id == user_a.id
            assert get_user_in_hospital(session, user_id=user_b.id, hospital_id=hospital_a_id) is None
    finally:
        engine.dispose()


def test_active_hospital_membership_controls_effective_user_role() -> None:
    database_url = _test_database_url()
    _upgrade_test_database(database_url)

    engine = create_engine(database_url, pool_pre_ping=True)
    hospital_a_id = uuid4()
    hospital_b_id = uuid4()
    user_id = uuid4()
    try:
        with Session(engine) as session:
            user = User(
                id=user_id,
                email=f"tenant-role-{user_id}@example.com",
                hashed_password="hashed",
                full_name="Tenant Role User",
                role=UserRole.admin,
                is_active=True,
            )
            hospital_a = Hospital(
                id=hospital_a_id,
                name=f"Tenant A Role {hospital_a_id}",
                short_name="Tenant A",
                timezone="UTC",
                country="US",
                is_active=True,
            )
            hospital_b = Hospital(
                id=hospital_b_id,
                name=f"Tenant B Role {hospital_b_id}",
                short_name="Tenant B",
                timezone="UTC",
                country="US",
                is_active=True,
            )
            session.add_all([user, hospital_a, hospital_b])
            session.flush()
            session.add_all(
                [
                    UserHospitalMembership(
                        user_id=user_id,
                        hospital_id=hospital_a_id,
                        role=UserRole.doctor,
                        is_active=True,
                        is_default=True,
                    ),
                    UserHospitalMembership(
                        user_id=user_id,
                        hospital_id=hospital_b_id,
                        role=UserRole.nurse,
                        is_active=True,
                        is_default=False,
                    ),
                ]
            )
            session.commit()

            set_session_tenant(session, hospital_a_id)
            set_session_membership_context(session, role=UserRole.doctor, is_active=True)

            assert get_user_role_in_active_hospital(session, user_id) == UserRole.doctor
            assert get_access_scope(session, user).role == UserRole.doctor

            set_session_tenant(session, hospital_b_id)
            set_session_membership_context(session, role=UserRole.nurse, is_active=True)

            assert get_user_role_in_active_hospital(session, user_id) == UserRole.nurse
            assert get_access_scope(session, user).role == UserRole.nurse
    finally:
        engine.dispose()


def test_database_rejects_cross_hospital_patient_references() -> None:
    database_url = _test_database_url()
    _upgrade_test_database(database_url)

    engine = create_engine(database_url, pool_pre_ping=True)
    hospital_a_id = uuid4()
    hospital_b_id = uuid4()
    user_id = uuid4()
    patient_b_id = uuid4()
    try:
        with engine.begin() as connection:
            connection.execute(
                text(
                    """
                    insert into hospitals (id, name, short_name, timezone, country, is_active)
                    values
                        (:hospital_a_id, :hospital_a_name, 'Tenant A', 'UTC', 'US', true),
                        (:hospital_b_id, :hospital_b_name, 'Tenant B', 'UTC', 'US', true)
                    """
                ),
                {
                    "hospital_a_id": hospital_a_id,
                    "hospital_b_id": hospital_b_id,
                    "hospital_a_name": f"Tenant A FK {hospital_a_id}",
                    "hospital_b_name": f"Tenant B FK {hospital_b_id}",
                },
            )
            connection.execute(
                text(
                    """
                    insert into users (id, email, hashed_password, full_name, role, is_active)
                    values (:user_id, :email, 'hashed', 'Tenant FK Doctor', cast('doctor' as user_role), true)
                    """
                ),
                {"user_id": user_id, "email": f"tenant-fk-{user_id}@example.com"},
            )
            connection.execute(
                text(
                    """
                    insert into user_hospital_memberships (id, user_id, hospital_id, role, is_active, is_default)
                    values (:membership_id, :user_id, :hospital_a_id, cast('doctor' as user_role), true, true)
                    """
                ),
                {"membership_id": uuid4(), "user_id": user_id, "hospital_a_id": hospital_a_id},
            )
            connection.execute(
                text(
                    """
                    insert into patients (
                        id,
                        hospital_id,
                        medical_record_number,
                        first_name,
                        last_name,
                        date_of_birth,
                        status,
                        is_deleted
                    )
                    values (
                        :patient_id,
                        :hospital_b_id,
                        :mrn,
                        'Tenant',
                        'PatientB',
                        '1990-01-01',
                        'active',
                        false
                    )
                    """
                ),
                {"patient_id": patient_b_id, "hospital_b_id": hospital_b_id, "mrn": f"TEST-MRN-FK-{patient_b_id}"},
            )

        with pytest.raises(IntegrityError):
            with engine.begin() as connection:
                connection.execute(
                    text(
                        """
                        insert into appointments (
                            id,
                            hospital_id,
                            patient_id,
                            doctor_id,
                            care_setting,
                            appointment_datetime,
                            status
                        )
                        values (
                            :appointment_id,
                            :hospital_a_id,
                            :patient_b_id,
                            :doctor_id,
                            'ambulator',
                            :appointment_datetime,
                            'scheduled'
                        )
                        """
                    ),
                    {
                        "appointment_id": uuid4(),
                        "hospital_a_id": hospital_a_id,
                        "patient_b_id": patient_b_id,
                        "doctor_id": user_id,
                        "appointment_datetime": datetime(2026, 5, 27, 12, tzinfo=timezone.utc),
                    },
                )
    finally:
        engine.dispose()


def test_database_rejects_ai_notification_tenant_integrity_violations() -> None:
    database_url = _test_database_url()
    _upgrade_test_database(database_url)

    engine = create_engine(database_url, pool_pre_ping=True)
    hospital_a_id = uuid4()
    hospital_b_id = uuid4()
    user_a_id = uuid4()
    user_b_id = uuid4()
    patient_a_id = uuid4()
    patient_b_id = uuid4()
    session_a_id = uuid4()
    message_a_id = uuid4()
    suggestion_a_id = uuid4()
    try:
        with engine.begin() as connection:
            _insert_membership_hospital(connection, hospital_id=hospital_a_id, short_name="AI FK A")
            _insert_membership_hospital(connection, hospital_id=hospital_b_id, short_name="AI FK B")
            _insert_membership_user(connection, user_id=user_a_id, email_prefix="ai-fk-a")
            _insert_membership_user(connection, user_id=user_b_id, email_prefix="ai-fk-b")
            _insert_hospital_membership(
                connection,
                membership_id=uuid4(),
                user_id=user_a_id,
                hospital_id=hospital_a_id,
                is_default=True,
            )
            _insert_hospital_membership(
                connection,
                membership_id=uuid4(),
                user_id=user_b_id,
                hospital_id=hospital_b_id,
                is_default=True,
            )
            _insert_patient(
                connection,
                patient_id=patient_a_id,
                hospital_id=hospital_a_id,
                medical_record_number=f"TEST-MRN-AI-FK-A-{patient_a_id}",
            )
            _insert_patient(
                connection,
                patient_id=patient_b_id,
                hospital_id=hospital_b_id,
                medical_record_number=f"TEST-MRN-AI-FK-B-{patient_b_id}",
            )
            connection.execute(
                text(
                    """
                    insert into ai_assistant_sessions (
                        id,
                        hospital_id,
                        requesting_user_id,
                        patient_id,
                        module_context,
                        status
                    )
                    values (
                        :session_id,
                        :hospital_id,
                        :requesting_user_id,
                        :patient_id,
                        'clinical',
                        'active'
                    )
                    """
                ),
                {
                    "session_id": session_a_id,
                    "hospital_id": hospital_a_id,
                    "requesting_user_id": user_a_id,
                    "patient_id": patient_a_id,
                },
            )
            connection.execute(
                text(
                    """
                    insert into ai_assistant_messages (
                        id,
                        hospital_id,
                        session_id,
                        sender,
                        content,
                        is_ai_generated
                    )
                    values (
                        :message_id,
                        :hospital_id,
                        :session_id,
                        'assistant',
                        'Tenant-safe response',
                        true
                    )
                    """
                ),
                {
                    "message_id": message_a_id,
                    "hospital_id": hospital_a_id,
                    "session_id": session_a_id,
                },
            )
            connection.execute(
                text(
                    """
                    insert into ai_suggestions (
                        id,
                        hospital_id,
                        session_id,
                        message_id,
                        requesting_user_id,
                        patient_id,
                        module_context,
                        suggestion_type,
                        title,
                        content,
                        status,
                        accepted_by_id
                    )
                    values (
                        :suggestion_id,
                        :hospital_id,
                        :session_id,
                        :message_id,
                        :requesting_user_id,
                        :patient_id,
                        'clinical',
                        'note',
                        'Tenant-safe suggestion',
                        'Use scoped context',
                        'accepted',
                        :accepted_by_id
                    )
                    """
                ),
                {
                    "suggestion_id": suggestion_a_id,
                    "hospital_id": hospital_a_id,
                    "session_id": session_a_id,
                    "message_id": message_a_id,
                    "requesting_user_id": user_a_id,
                    "patient_id": patient_a_id,
                    "accepted_by_id": user_a_id,
                },
            )
            connection.execute(
                text(
                    """
                    insert into ai_audit_events (
                        id,
                        hospital_id,
                        actor_id,
                        session_id,
                        suggestion_id,
                        patient_id,
                        module_context,
                        action
                    )
                    values (
                        :audit_id,
                        :hospital_id,
                        :actor_id,
                        :session_id,
                        :suggestion_id,
                        :patient_id,
                        'clinical',
                        'accepted'
                    )
                    """
                ),
                {
                    "audit_id": uuid4(),
                    "hospital_id": hospital_a_id,
                    "actor_id": user_a_id,
                    "session_id": session_a_id,
                    "suggestion_id": suggestion_a_id,
                    "patient_id": patient_a_id,
                },
            )
            connection.execute(
                text(
                    """
                    insert into notifications (
                        id,
                        hospital_id,
                        event_type,
                        title,
                        message,
                        target_user_id,
                        created_by_id
                    )
                    values (
                        :notification_id,
                        :hospital_id,
                        'tenant_integrity.valid',
                        'Valid tenant notification',
                        'Membership-scoped notification',
                        :target_user_id,
                        :created_by_id
                    )
                    """
                ),
                {
                    "notification_id": uuid4(),
                    "hospital_id": hospital_a_id,
                    "target_user_id": user_a_id,
                    "created_by_id": user_a_id,
                },
            )

        with pytest.raises(IntegrityError):
            with engine.begin() as connection:
                connection.execute(
                    text(
                        """
                        insert into ai_assistant_sessions (
                            id,
                            hospital_id,
                            requesting_user_id,
                            patient_id,
                            module_context,
                            status
                        )
                        values (
                            :session_id,
                            :hospital_id,
                            :requesting_user_id,
                            :patient_id,
                            'clinical',
                            'active'
                        )
                        """
                    ),
                    {
                        "session_id": uuid4(),
                        "hospital_id": hospital_a_id,
                        "requesting_user_id": user_a_id,
                        "patient_id": patient_b_id,
                    },
                )

        with pytest.raises(IntegrityError):
            with engine.begin() as connection:
                connection.execute(
                    text(
                        """
                        insert into ai_assistant_messages (
                            id,
                            hospital_id,
                            session_id,
                            sender,
                            content,
                            is_ai_generated
                        )
                        values (
                            :message_id,
                            :hospital_id,
                            :session_id,
                            'assistant',
                            'Cross-tenant session',
                            true
                        )
                        """
                    ),
                    {
                        "message_id": uuid4(),
                        "hospital_id": hospital_b_id,
                        "session_id": session_a_id,
                    },
                )

        with pytest.raises(IntegrityError):
            with engine.begin() as connection:
                connection.execute(
                    text(
                        """
                        insert into ai_assistant_sessions (
                            id,
                            hospital_id,
                            requesting_user_id,
                            patient_id,
                            module_context,
                            status
                        )
                        values (
                            :session_id,
                            :hospital_id,
                            :requesting_user_id,
                            :patient_id,
                            'clinical',
                            'active'
                        )
                        """
                    ),
                    {
                        "session_id": uuid4(),
                        "hospital_id": hospital_a_id,
                        "requesting_user_id": user_b_id,
                        "patient_id": patient_a_id,
                    },
                )

        with pytest.raises(IntegrityError):
            with engine.begin() as connection:
                connection.execute(
                    text(
                        """
                        insert into notifications (
                            id,
                            hospital_id,
                            event_type,
                            title,
                            message,
                            target_user_id
                        )
                        values (
                            :notification_id,
                            :hospital_id,
                            'tenant_integrity.invalid_target',
                            'Invalid target tenant',
                            'Target user is not a tenant member',
                            :target_user_id
                        )
                        """
                    ),
                    {
                        "notification_id": uuid4(),
                        "hospital_id": hospital_a_id,
                        "target_user_id": user_b_id,
                    },
                )

        with pytest.raises(IntegrityError):
            with engine.begin() as connection:
                connection.execute(
                    text(
                        """
                        insert into notifications (
                            id,
                            hospital_id,
                            event_type,
                            title,
                            message,
                            created_by_id
                        )
                        values (
                            :notification_id,
                            :hospital_id,
                            'tenant_integrity.invalid_creator',
                            'Invalid creator tenant',
                            'Creator is not a tenant member',
                            :created_by_id
                        )
                        """
                    ),
                    {
                        "notification_id": uuid4(),
                        "hospital_id": hospital_a_id,
                        "created_by_id": user_b_id,
                    },
                )
    finally:
        engine.dispose()


def test_database_rejects_user_notification_state_tenant_integrity_violations() -> None:
    database_url = _test_database_url()
    _upgrade_test_database(database_url)

    engine = create_engine(database_url, pool_pre_ping=True)
    hospital_a_id = uuid4()
    hospital_b_id = uuid4()
    user_a_id = uuid4()
    user_b_id = uuid4()
    notification_a_id = uuid4()
    try:
        with engine.begin() as connection:
            _insert_membership_hospital(connection, hospital_id=hospital_a_id, short_name="State FK A")
            _insert_membership_hospital(connection, hospital_id=hospital_b_id, short_name="State FK B")
            _insert_membership_user(connection, user_id=user_a_id, email_prefix="state-fk-a")
            _insert_membership_user(connection, user_id=user_b_id, email_prefix="state-fk-b")
            _insert_hospital_membership(
                connection,
                membership_id=uuid4(),
                user_id=user_a_id,
                hospital_id=hospital_a_id,
                is_default=True,
            )
            _insert_hospital_membership(
                connection,
                membership_id=uuid4(),
                user_id=user_b_id,
                hospital_id=hospital_b_id,
                is_default=True,
            )
            connection.execute(
                text(
                    """
                    insert into notifications (
                        id,
                        hospital_id,
                        event_type,
                        title,
                        message,
                        target_user_id
                    )
                    values (
                        :notification_id,
                        :hospital_id,
                        'tenant_integrity.state_valid',
                        'Valid notification state tenant',
                        'State row belongs to the same tenant as its notification and user.',
                        :target_user_id
                    )
                    """
                ),
                {
                    "notification_id": notification_a_id,
                    "hospital_id": hospital_a_id,
                    "target_user_id": user_a_id,
                },
            )

        with Session(engine) as session:
            state = UserNotificationState(notification_id=notification_a_id, user_id=user_a_id)
            session.add(state)
            session.commit()
            session.refresh(state)
            assert state.hospital_id == hospital_a_id

        with pytest.raises(IntegrityError):
            with engine.begin() as connection:
                connection.execute(
                    text(
                        """
                        insert into user_notification_states (
                            id,
                            hospital_id,
                            notification_id,
                            user_id
                        )
                        values (
                            :state_id,
                            :hospital_id,
                            :notification_id,
                            :user_id
                        )
                        """
                    ),
                    {
                        "state_id": uuid4(),
                        "hospital_id": hospital_b_id,
                        "notification_id": notification_a_id,
                        "user_id": user_b_id,
                    },
                )

        with pytest.raises(IntegrityError):
            with engine.begin() as connection:
                connection.execute(
                    text(
                        """
                        insert into user_notification_states (
                            id,
                            hospital_id,
                            notification_id,
                            user_id
                        )
                        values (
                            :state_id,
                            :hospital_id,
                            :notification_id,
                            :user_id
                        )
                        """
                    ),
                    {
                        "state_id": uuid4(),
                        "hospital_id": hospital_a_id,
                        "notification_id": notification_a_id,
                        "user_id": user_b_id,
                    },
                )
    finally:
        engine.dispose()


def test_database_rejects_module_audit_tenant_integrity_violations() -> None:
    database_url = _test_database_url()
    _upgrade_test_database(database_url)

    engine = create_engine(database_url, pool_pre_ping=True)
    hospital_a_id = uuid4()
    hospital_b_id = uuid4()
    user_a_id = uuid4()
    user_b_id = uuid4()
    patient_a_id = uuid4()
    patient_b_id = uuid4()
    try:
        with engine.begin() as connection:
            _insert_membership_hospital(connection, hospital_id=hospital_a_id, short_name="Audit FK A")
            _insert_membership_hospital(connection, hospital_id=hospital_b_id, short_name="Audit FK B")
            _insert_membership_user(connection, user_id=user_a_id, email_prefix="audit-fk-a")
            _insert_membership_user(connection, user_id=user_b_id, email_prefix="audit-fk-b")
            _insert_hospital_membership(
                connection,
                membership_id=uuid4(),
                user_id=user_a_id,
                hospital_id=hospital_a_id,
                is_default=True,
            )
            _insert_hospital_membership(
                connection,
                membership_id=uuid4(),
                user_id=user_b_id,
                hospital_id=hospital_b_id,
                is_default=True,
            )
            _insert_patient(
                connection,
                patient_id=patient_a_id,
                hospital_id=hospital_a_id,
                medical_record_number=f"TEST-MRN-AUDIT-FK-A-{patient_a_id}",
            )
            _insert_patient(
                connection,
                patient_id=patient_b_id,
                hospital_id=hospital_b_id,
                medical_record_number=f"TEST-MRN-AUDIT-FK-B-{patient_b_id}",
            )
            connection.execute(
                text(
                    """
                    insert into billing_audit_events (
                        id,
                        hospital_id,
                        actor_id,
                        entity_type,
                        entity_id,
                        action,
                        patient_id
                    )
                    values (
                        :audit_id,
                        :hospital_id,
                        :actor_id,
                        'tenant_integrity',
                        :entity_id,
                        'valid',
                        :patient_id
                    )
                    """
                ),
                {
                    "audit_id": uuid4(),
                    "hospital_id": hospital_a_id,
                    "actor_id": user_a_id,
                    "entity_id": str(patient_a_id),
                    "patient_id": patient_a_id,
                },
            )

        with pytest.raises(IntegrityError):
            with engine.begin() as connection:
                connection.execute(
                    text(
                        """
                        insert into billing_audit_events (
                            id,
                            hospital_id,
                            actor_id,
                            entity_type,
                            entity_id,
                            action,
                            patient_id
                        )
                        values (
                            :audit_id,
                            :hospital_id,
                            :actor_id,
                            'tenant_integrity',
                            :entity_id,
                            'invalid_patient',
                            :patient_id
                        )
                        """
                    ),
                    {
                        "audit_id": uuid4(),
                        "hospital_id": hospital_a_id,
                        "actor_id": user_a_id,
                        "entity_id": str(patient_b_id),
                        "patient_id": patient_b_id,
                    },
                )

        with pytest.raises(IntegrityError):
            with engine.begin() as connection:
                connection.execute(
                    text(
                        """
                        insert into billing_audit_events (
                            id,
                            hospital_id,
                            actor_id,
                            entity_type,
                            entity_id,
                            action,
                            patient_id
                        )
                        values (
                            :audit_id,
                            :hospital_id,
                            :actor_id,
                            'tenant_integrity',
                            :entity_id,
                            'invalid_actor',
                            :patient_id
                        )
                        """
                    ),
                    {
                        "audit_id": uuid4(),
                        "hospital_id": hospital_a_id,
                        "actor_id": user_b_id,
                        "entity_id": str(patient_a_id),
                        "patient_id": patient_a_id,
                    },
                )
    finally:
        engine.dispose()


def test_appointment_and_visit_queries_follow_active_hospital() -> None:
    database_url = _test_database_url()
    _upgrade_test_database(database_url)

    engine = create_engine(database_url, pool_pre_ping=True)
    hospital_a_id = uuid4()
    hospital_b_id = uuid4()
    user_id = uuid4()
    patient_a_id = uuid4()
    patient_b_id = uuid4()
    appointment_a_id = uuid4()
    appointment_b_id = uuid4()
    visit_a_id = uuid4()
    visit_b_id = uuid4()
    try:
        with Session(engine) as session:
            user = User(
                id=user_id,
                email=f"tenant-appt-{user_id}@example.com",
                hashed_password="hashed",
                full_name="Tenant Appointment Doctor",
                role=UserRole.doctor,
                is_active=True,
            )
            hospital_a = Hospital(
                id=hospital_a_id,
                name=f"Tenant A Appointments {hospital_a_id}",
                short_name="Tenant A",
                timezone="UTC",
                country="US",
                is_active=True,
            )
            hospital_b = Hospital(
                id=hospital_b_id,
                name=f"Tenant B Appointments {hospital_b_id}",
                short_name="Tenant B",
                timezone="UTC",
                country="US",
                is_active=True,
            )
            session.add_all([user, hospital_a, hospital_b])
            session.flush()
            session.add_all(
                [
                    UserHospitalMembership(
                        user_id=user_id,
                        hospital_id=hospital_a_id,
                        role=UserRole.doctor,
                        is_active=True,
                        is_default=True,
                    ),
                    UserHospitalMembership(
                        user_id=user_id,
                        hospital_id=hospital_b_id,
                        role=UserRole.doctor,
                        is_active=True,
                        is_default=False,
                    ),
                    Patient(
                        id=patient_a_id,
                        hospital_id=hospital_a_id,
                        medical_record_number=f"TEST-MRN-APPT-A-{patient_a_id}",
                        first_name="Tenant",
                        last_name="AppointmentA",
                        date_of_birth=date(1990, 1, 1),
                        status="active",
                        is_deleted=False,
                    ),
                    Patient(
                        id=patient_b_id,
                        hospital_id=hospital_b_id,
                        medical_record_number=f"TEST-MRN-APPT-B-{patient_b_id}",
                        first_name="Tenant",
                        last_name="AppointmentB",
                        date_of_birth=date(1990, 1, 1),
                        status="active",
                        is_deleted=False,
                    ),
                    Appointment(
                        id=appointment_a_id,
                        hospital_id=hospital_a_id,
                        patient_id=patient_a_id,
                        doctor_id=user_id,
                        appointment_datetime=datetime(2026, 5, 27, 10, tzinfo=timezone.utc),
                        status="scheduled",
                    ),
                    Appointment(
                        id=appointment_b_id,
                        hospital_id=hospital_b_id,
                        patient_id=patient_b_id,
                        doctor_id=user_id,
                        appointment_datetime=datetime(2026, 5, 27, 11, tzinfo=timezone.utc),
                        status="scheduled",
                    ),
                    Visit(
                        id=visit_a_id,
                        hospital_id=hospital_a_id,
                        patient_id=patient_a_id,
                        attending_doctor_id=user_id,
                        visit_type="outpatient",
                        reason_for_visit="Tenant A visit",
                        status="scheduled",
                    ),
                    Visit(
                        id=visit_b_id,
                        hospital_id=hospital_b_id,
                        patient_id=patient_b_id,
                        attending_doctor_id=user_id,
                        visit_type="outpatient",
                        reason_for_visit="Tenant B visit",
                        status="scheduled",
                    ),
                ]
            )
            session.commit()

            set_session_tenant(session, hospital_a_id)

            appointments = AppointmentRepository(session).list(skip=0, limit=20)
            visits = VisitRepository(session).list(skip=0, limit=20)

            assert [appointment.id for appointment in appointments] == [appointment_a_id]
            assert AppointmentRepository(session).get(appointment_b_id) is None
            assert [visit.id for visit in visits] == [visit_a_id]
            assert VisitRepository(session).get(visit_b_id) is None

            session.add(
                Appointment(
                    hospital_id=hospital_a_id,
                    patient_id=patient_b_id,
                    doctor_id=user_id,
                    appointment_datetime=datetime(2026, 5, 27, 12, tzinfo=timezone.utc),
                    status="scheduled",
                )
            )
            with pytest.raises(ValueError, match="reference another hospital"):
                session.flush()
            session.rollback()
    finally:
        engine.dispose()


def test_billing_and_claim_queries_follow_active_hospital() -> None:
    database_url = _test_database_url()
    _upgrade_test_database(database_url)

    engine = create_engine(database_url, pool_pre_ping=True)
    hospital_a_id = uuid4()
    hospital_b_id = uuid4()
    user_id = uuid4()
    patient_a_id = uuid4()
    patient_b_id = uuid4()
    visit_a_id = uuid4()
    visit_b_id = uuid4()
    provider_a_id = uuid4()
    provider_b_id = uuid4()
    policy_a_id = uuid4()
    policy_b_id = uuid4()
    claim_a_id = uuid4()
    claim_b_id = uuid4()
    invoice_a_id = uuid4()
    invoice_b_id = uuid4()
    try:
        with Session(engine) as session:
            user = User(
                id=user_id,
                email=f"tenant-billing-{user_id}@example.com",
                hashed_password="hashed",
                full_name="Tenant Billing Doctor",
                role=UserRole.doctor,
                is_active=True,
            )
            hospital_a = Hospital(
                id=hospital_a_id,
                name=f"Tenant A Billing {hospital_a_id}",
                short_name="Tenant A",
                timezone="UTC",
                country="US",
                is_active=True,
            )
            hospital_b = Hospital(
                id=hospital_b_id,
                name=f"Tenant B Billing {hospital_b_id}",
                short_name="Tenant B",
                timezone="UTC",
                country="US",
                is_active=True,
            )
            session.add_all([user, hospital_a, hospital_b])
            session.flush()
            session.add_all(
                [
                    UserHospitalMembership(
                        user_id=user_id,
                        hospital_id=hospital_a_id,
                        role=UserRole.doctor,
                        is_active=True,
                        is_default=True,
                    ),
                    UserHospitalMembership(
                        user_id=user_id,
                        hospital_id=hospital_b_id,
                        role=UserRole.doctor,
                        is_active=True,
                        is_default=False,
                    ),
                    Patient(
                        id=patient_a_id,
                        hospital_id=hospital_a_id,
                        medical_record_number=f"TEST-MRN-BILL-A-{patient_a_id}",
                        first_name="Tenant",
                        last_name="BillingA",
                        date_of_birth=date(1990, 1, 1),
                        status="active",
                        is_deleted=False,
                    ),
                    Patient(
                        id=patient_b_id,
                        hospital_id=hospital_b_id,
                        medical_record_number=f"TEST-MRN-BILL-B-{patient_b_id}",
                        first_name="Tenant",
                        last_name="BillingB",
                        date_of_birth=date(1990, 1, 1),
                        status="active",
                        is_deleted=False,
                    ),
                    Visit(
                        id=visit_a_id,
                        hospital_id=hospital_a_id,
                        patient_id=patient_a_id,
                        attending_doctor_id=user_id,
                        visit_type="outpatient",
                        reason_for_visit="Tenant A billable visit",
                        status="completed",
                    ),
                    Visit(
                        id=visit_b_id,
                        hospital_id=hospital_b_id,
                        patient_id=patient_b_id,
                        attending_doctor_id=user_id,
                        visit_type="outpatient",
                        reason_for_visit="Tenant B billable visit",
                        status="completed",
                    ),
                    InsuranceProvider(
                        id=provider_a_id,
                        hospital_id=hospital_a_id,
                        name=f"Tenant A Payer {provider_a_id}",
                        is_active=True,
                    ),
                    InsuranceProvider(
                        id=provider_b_id,
                        hospital_id=hospital_b_id,
                        name=f"Tenant B Payer {provider_b_id}",
                        is_active=True,
                    ),
                    PatientInsurancePolicy(
                        id=policy_a_id,
                        hospital_id=hospital_a_id,
                        patient_id=patient_a_id,
                        provider_id=provider_a_id,
                        plan_name="Tenant A Plan",
                        policy_number=f"POL-A-{policy_a_id}",
                        coverage_start=date(2026, 1, 1),
                    ),
                    PatientInsurancePolicy(
                        id=policy_b_id,
                        hospital_id=hospital_b_id,
                        patient_id=patient_b_id,
                        provider_id=provider_b_id,
                        plan_name="Tenant B Plan",
                        policy_number=f"POL-B-{policy_b_id}",
                        coverage_start=date(2026, 1, 1),
                    ),
                    InsuranceClaim(
                        id=claim_a_id,
                        hospital_id=hospital_a_id,
                        claim_number=f"CLM-A-{claim_a_id}",
                        patient_id=patient_a_id,
                        policy_id=policy_a_id,
                        provider_id=provider_a_id,
                        visit_id=visit_a_id,
                        status="pending",
                    ),
                    InsuranceClaim(
                        id=claim_b_id,
                        hospital_id=hospital_b_id,
                        claim_number=f"CLM-B-{claim_b_id}",
                        patient_id=patient_b_id,
                        policy_id=policy_b_id,
                        provider_id=provider_b_id,
                        visit_id=visit_b_id,
                        status="pending",
                    ),
                    BillingInvoice(
                        id=invoice_a_id,
                        hospital_id=hospital_a_id,
                        invoice_number=f"INV-A-{invoice_a_id}",
                        patient_id=patient_a_id,
                        visit_id=visit_a_id,
                        insurance_claim_id=claim_a_id,
                        status="draft",
                    ),
                    BillingInvoice(
                        id=invoice_b_id,
                        hospital_id=hospital_b_id,
                        invoice_number=f"INV-B-{invoice_b_id}",
                        patient_id=patient_b_id,
                        visit_id=visit_b_id,
                        insurance_claim_id=claim_b_id,
                        status="draft",
                    ),
                ]
            )
            session.commit()

            set_session_tenant(session, hospital_a_id)

            invoices = BillingRepository(session).list_invoices(
                skip=0,
                limit=20,
                q=None,
                patient_id=None,
                visit_id=None,
                insurance_claim_id=None,
                status=None,
                has_balance=None,
            )
            claims = InsuranceRepository(session).list_claims(
                skip=0,
                limit=20,
                q=None,
                patient_id=None,
                provider_id=None,
                status=None,
                appointment_id=None,
                visit_id=None,
            )

            assert [invoice.id for invoice in invoices] == [invoice_a_id]
            assert BillingRepository(session).get_invoice(invoice_b_id) is None
            assert [claim.id for claim in claims] == [claim_a_id]
            assert InsuranceRepository(session).get_claim(claim_b_id) is None
    finally:
        engine.dispose()


def test_ancillary_inventory_and_results_follow_active_hospital() -> None:
    database_url = _test_database_url()
    _upgrade_test_database(database_url)

    engine = create_engine(database_url, pool_pre_ping=True)
    hospital_a_id = uuid4()
    hospital_b_id = uuid4()
    user_id = uuid4()
    patient_a_id = uuid4()
    patient_b_id = uuid4()
    visit_a_id = uuid4()
    visit_b_id = uuid4()
    lab_order_a_id = uuid4()
    lab_order_b_id = uuid4()
    lab_test_a_id = uuid4()
    lab_test_b_id = uuid4()
    lab_result_a_id = uuid4()
    lab_result_b_id = uuid4()
    imaging_modality_a_id = uuid4()
    imaging_modality_b_id = uuid4()
    imaging_order_a_id = uuid4()
    imaging_order_b_id = uuid4()
    medication_a_id = uuid4()
    medication_b_id = uuid4()
    medication_order_a_id = uuid4()
    medication_order_b_id = uuid4()
    inventory_category_a_id = uuid4()
    inventory_category_b_id = uuid4()
    inventory_item_a_id = uuid4()
    inventory_item_b_id = uuid4()
    stock_location_a_id = uuid4()
    stock_location_b_id = uuid4()
    stock_lot_a_id = uuid4()
    stock_lot_b_id = uuid4()
    try:
        with Session(engine) as session:
            user = User(
                id=user_id,
                email=f"tenant-ancillary-{user_id}@example.com",
                hashed_password="hashed",
                full_name="Tenant Ancillary Doctor",
                role=UserRole.doctor,
                is_active=True,
            )
            hospital_a = Hospital(
                id=hospital_a_id,
                name=f"Tenant A Ancillary {hospital_a_id}",
                short_name="Tenant A",
                timezone="UTC",
                country="US",
                is_active=True,
            )
            hospital_b = Hospital(
                id=hospital_b_id,
                name=f"Tenant B Ancillary {hospital_b_id}",
                short_name="Tenant B",
                timezone="UTC",
                country="US",
                is_active=True,
            )
            session.add_all([user, hospital_a, hospital_b])
            session.flush()
            session.add_all(
                [
                    UserHospitalMembership(
                        user_id=user_id,
                        hospital_id=hospital_a_id,
                        role=UserRole.doctor,
                        is_active=True,
                        is_default=True,
                    ),
                    UserHospitalMembership(
                        user_id=user_id,
                        hospital_id=hospital_b_id,
                        role=UserRole.doctor,
                        is_active=True,
                        is_default=False,
                    ),
                    Patient(
                        id=patient_a_id,
                        hospital_id=hospital_a_id,
                        medical_record_number=f"TEST-MRN-ANC-A-{patient_a_id}",
                        first_name="Tenant",
                        last_name="AncillaryA",
                        date_of_birth=date(1990, 1, 1),
                        status="active",
                        is_deleted=False,
                    ),
                    Patient(
                        id=patient_b_id,
                        hospital_id=hospital_b_id,
                        medical_record_number=f"TEST-MRN-ANC-B-{patient_b_id}",
                        first_name="Tenant",
                        last_name="AncillaryB",
                        date_of_birth=date(1990, 1, 1),
                        status="active",
                        is_deleted=False,
                    ),
                    Visit(
                        id=visit_a_id,
                        hospital_id=hospital_a_id,
                        patient_id=patient_a_id,
                        attending_doctor_id=user_id,
                        visit_type="outpatient",
                        reason_for_visit="Tenant A ancillary visit",
                        status="with_provider",
                    ),
                    Visit(
                        id=visit_b_id,
                        hospital_id=hospital_b_id,
                        patient_id=patient_b_id,
                        attending_doctor_id=user_id,
                        visit_type="outpatient",
                        reason_for_visit="Tenant B ancillary visit",
                        status="with_provider",
                    ),
                    LabOrder(
                        id=lab_order_a_id,
                        hospital_id=hospital_a_id,
                        order_number=f"LAB-A-{lab_order_a_id}",
                        patient_id=patient_a_id,
                        visit_id=visit_a_id,
                        ordering_provider_id=user_id,
                        status="resulted",
                        priority="routine",
                        panel_code="BMP",
                        panel_name="Basic Metabolic Panel",
                        has_critical_result=True,
                    ),
                    LabOrder(
                        id=lab_order_b_id,
                        hospital_id=hospital_b_id,
                        order_number=f"LAB-B-{lab_order_b_id}",
                        patient_id=patient_b_id,
                        visit_id=visit_b_id,
                        ordering_provider_id=user_id,
                        status="resulted",
                        priority="routine",
                        panel_code="BMP",
                        panel_name="Basic Metabolic Panel",
                        has_critical_result=True,
                    ),
                    LabOrderTest(
                        id=lab_test_a_id,
                        hospital_id=hospital_a_id,
                        order_id=lab_order_a_id,
                        test_code="K",
                        test_name="Potassium",
                        sort_order=1,
                    ),
                    LabOrderTest(
                        id=lab_test_b_id,
                        hospital_id=hospital_b_id,
                        order_id=lab_order_b_id,
                        test_code="K",
                        test_name="Potassium",
                        sort_order=1,
                    ),
                    LabResult(
                        id=lab_result_a_id,
                        hospital_id=hospital_a_id,
                        order_id=lab_order_a_id,
                        order_test_id=lab_test_a_id,
                        value="6.8",
                        flag="critical_high",
                    ),
                    LabResult(
                        id=lab_result_b_id,
                        hospital_id=hospital_b_id,
                        order_id=lab_order_b_id,
                        order_test_id=lab_test_b_id,
                        value="6.9",
                        flag="critical_high",
                    ),
                    ImagingModalityCatalog(
                        id=imaging_modality_a_id,
                        hospital_id=hospital_a_id,
                        code="XR",
                        name="X-Ray",
                        is_active=True,
                    ),
                    ImagingModalityCatalog(
                        id=imaging_modality_b_id,
                        hospital_id=hospital_b_id,
                        code="XR",
                        name="X-Ray",
                        is_active=True,
                    ),
                    ImagingOrder(
                        id=imaging_order_a_id,
                        hospital_id=hospital_a_id,
                        order_number=f"IMG-A-{imaging_order_a_id}",
                        patient_id=patient_a_id,
                        visit_id=visit_a_id,
                        ordering_provider_id=user_id,
                        modality_id=imaging_modality_a_id,
                        modality_code="XR",
                        modality_name="X-Ray",
                        status="completed",
                        priority="routine",
                        body_part="Chest",
                        study_description="Chest X-Ray",
                    ),
                    ImagingOrder(
                        id=imaging_order_b_id,
                        hospital_id=hospital_b_id,
                        order_number=f"IMG-B-{imaging_order_b_id}",
                        patient_id=patient_b_id,
                        visit_id=visit_b_id,
                        ordering_provider_id=user_id,
                        modality_id=imaging_modality_b_id,
                        modality_code="XR",
                        modality_name="X-Ray",
                        status="completed",
                        priority="routine",
                        body_part="Chest",
                        study_description="Chest X-Ray",
                    ),
                    MedicationCatalog(
                        id=medication_a_id,
                        hospital_id=hospital_a_id,
                        code="AMOX",
                        name="Amoxicillin",
                        form="tablet",
                        strength="500 mg",
                        route="oral",
                        is_active=True,
                    ),
                    MedicationCatalog(
                        id=medication_b_id,
                        hospital_id=hospital_b_id,
                        code="AMOX",
                        name="Amoxicillin",
                        form="tablet",
                        strength="500 mg",
                        route="oral",
                        is_active=True,
                    ),
                    MedicationOrder(
                        id=medication_order_a_id,
                        hospital_id=hospital_a_id,
                        order_number=f"RX-A-{medication_order_a_id}",
                        patient_id=patient_a_id,
                        visit_id=visit_a_id,
                        prescribing_provider_id=user_id,
                        medication_id=medication_a_id,
                        medication_code="AMOX",
                        medication_name="Amoxicillin",
                        status="verified",
                        priority="routine",
                        dose="500",
                        route="oral",
                        frequency="BID",
                    ),
                    MedicationOrder(
                        id=medication_order_b_id,
                        hospital_id=hospital_b_id,
                        order_number=f"RX-B-{medication_order_b_id}",
                        patient_id=patient_b_id,
                        visit_id=visit_b_id,
                        prescribing_provider_id=user_id,
                        medication_id=medication_b_id,
                        medication_code="AMOX",
                        medication_name="Amoxicillin",
                        status="verified",
                        priority="routine",
                        dose="500",
                        route="oral",
                        frequency="BID",
                    ),
                    InventoryCategory(
                        id=inventory_category_a_id,
                        hospital_id=hospital_a_id,
                        code="SUP",
                        name="Supplies",
                        item_type="supply",
                        is_active=True,
                    ),
                    InventoryCategory(
                        id=inventory_category_b_id,
                        hospital_id=hospital_b_id,
                        code="SUP",
                        name="Supplies",
                        item_type="supply",
                        is_active=True,
                    ),
                    InventoryItem(
                        id=inventory_item_a_id,
                        hospital_id=hospital_a_id,
                        item_code=f"ITEM-A-{inventory_item_a_id}",
                        name="Syringe",
                        item_type="supply",
                        category_id=inventory_category_a_id,
                        low_stock_threshold=Decimal("1.00"),
                        reorder_quantity=Decimal("10.00"),
                        standard_unit_cost=Decimal("1.50"),
                        is_active=True,
                    ),
                    InventoryItem(
                        id=inventory_item_b_id,
                        hospital_id=hospital_b_id,
                        item_code=f"ITEM-B-{inventory_item_b_id}",
                        name="Syringe",
                        item_type="supply",
                        category_id=inventory_category_b_id,
                        low_stock_threshold=Decimal("1.00"),
                        reorder_quantity=Decimal("10.00"),
                        standard_unit_cost=Decimal("1.50"),
                        is_active=True,
                    ),
                    InventoryStockLocation(
                        id=stock_location_a_id,
                        hospital_id=hospital_a_id,
                        name="Tenant A Store",
                        code=f"STORE-A-{stock_location_a_id}",
                        care_setting="ambulator",
                        location_type="central_warehouse",
                        is_active=True,
                    ),
                    InventoryStockLocation(
                        id=stock_location_b_id,
                        hospital_id=hospital_b_id,
                        name="Tenant B Store",
                        code=f"STORE-B-{stock_location_b_id}",
                        care_setting="ambulator",
                        location_type="central_warehouse",
                        is_active=True,
                    ),
                    InventoryStockLot(
                        id=stock_lot_a_id,
                        hospital_id=hospital_a_id,
                        item_id=inventory_item_a_id,
                        location_id=stock_location_a_id,
                        care_setting="ambulator",
                        lot_number=f"LOT-A-{stock_lot_a_id}",
                        quantity_on_hand=Decimal("10.00"),
                        quantity_reserved=Decimal("0.00"),
                        unit_cost=Decimal("1.50"),
                        status="available",
                    ),
                    InventoryStockLot(
                        id=stock_lot_b_id,
                        hospital_id=hospital_b_id,
                        item_id=inventory_item_b_id,
                        location_id=stock_location_b_id,
                        care_setting="ambulator",
                        lot_number=f"LOT-B-{stock_lot_b_id}",
                        quantity_on_hand=Decimal("10.00"),
                        quantity_reserved=Decimal("0.00"),
                        unit_cost=Decimal("1.50"),
                        status="available",
                    ),
                ]
            )
            session.commit()

            set_session_tenant(session, hospital_a_id)
            stamped_category = InventoryCategory(code=f"STAMP-{uuid4().hex[:8]}", name="Stamped", item_type="supply")
            session.add(stamped_category)
            session.flush()
            assert stamped_category.hospital_id == hospital_a_id

            lab_repository = LaboratoryRepository(session)
            imaging_repository = ImagingRepository(session)
            pharmacy_repository = PharmacyRepository(session)
            inventory_repository = InventoryRepository(session)

            lab_orders = lab_repository.list_orders(
                skip=0,
                limit=20,
                q=None,
                patient_id=None,
                visit_id=None,
                status_filter=None,
                priority=None,
                panel_code=None,
                critical=None,
                requested_from=None,
                requested_to=None,
                doctor_scope_id=None,
            )
            assert [order.id for order in lab_orders] == [lab_order_a_id]
            assert lab_repository.get_order(lab_order_b_id) is None
            assert lab_repository.get_result(lab_result_b_id) is None
            assert [result.id for result in lab_repository.list_critical_results(None)] == [lab_result_a_id]

            imaging_orders = imaging_repository.list_orders(
                skip=0,
                limit=20,
                q=None,
                patient_id=None,
                visit_id=None,
                status_filter=None,
                priority=None,
                modality_code=None,
                critical=None,
                scheduled_from=None,
                scheduled_to=None,
                doctor_scope_id=None,
            )
            assert [order.id for order in imaging_orders] == [imaging_order_a_id]
            assert imaging_repository.get_order(imaging_order_b_id) is None

            medication_orders = pharmacy_repository.list_orders(
                skip=0,
                limit=20,
                q=None,
                patient_id=None,
                visit_id=None,
                admission_id=None,
                status_filter=None,
                priority=None,
                controlled_substance=None,
                warning=None,
                due_before=None,
                doctor_scope_id=None,
            )
            assert [order.id for order in medication_orders] == [medication_order_a_id]
            assert pharmacy_repository.get_order(medication_order_b_id) is None

            stock_lots = inventory_repository.list_stock_lots(
                skip=0,
                limit=20,
                q=None,
                item_id=None,
                department_id=None,
            )
            assert [lot.id for lot in stock_lots] == [stock_lot_a_id]
            assert inventory_repository.get_stock_lot(stock_lot_b_id) is None

            session.add(
                LabOrder(
                    hospital_id=hospital_a_id,
                    order_number=f"LAB-CROSS-{uuid4()}",
                    patient_id=patient_b_id,
                    visit_id=visit_a_id,
                    ordering_provider_id=user_id,
                    status="requested",
                    priority="routine",
                    panel_code="BMP",
                    panel_name="Basic Metabolic Panel",
                )
            )
            with pytest.raises(ValueError, match="reference another hospital"):
                session.flush()
            session.rollback()
    finally:
        engine.dispose()
