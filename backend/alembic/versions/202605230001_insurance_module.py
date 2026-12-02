"""insurance module

Revision ID: 202605230001
Revises: 202605220004
Create Date: 2026-05-23 00:00:00.000000
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "202605230001"
down_revision: Union[str, None] = "202605220004"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "insurance_providers",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("name", sa.String(length=255), nullable=False),
        sa.Column("payer_id", sa.String(length=100), nullable=True),
        sa.Column("phone", sa.String(length=50), nullable=True),
        sa.Column("email", sa.String(length=255), nullable=True),
        sa.Column("address", sa.Text(), nullable=True),
        sa.Column("edi_endpoint", sa.String(length=512), nullable=True),
        sa.Column("is_active", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        sa.Column("created_by_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("updated_by_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["created_by_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["updated_by_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_insurance_providers_created_by_id"), "insurance_providers", ["created_by_id"], unique=False)
    op.create_index(op.f("ix_insurance_providers_is_active"), "insurance_providers", ["is_active"], unique=False)
    op.create_index(op.f("ix_insurance_providers_name"), "insurance_providers", ["name"], unique=True)
    op.create_index(op.f("ix_insurance_providers_payer_id"), "insurance_providers", ["payer_id"], unique=True)
    op.create_index(op.f("ix_insurance_providers_updated_by_id"), "insurance_providers", ["updated_by_id"], unique=False)

    op.create_table(
        "patient_insurance_policies",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("patient_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("provider_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("plan_name", sa.String(length=255), nullable=False),
        sa.Column("policy_number", sa.String(length=100), nullable=False),
        sa.Column("group_number", sa.String(length=100), nullable=True),
        sa.Column("subscriber_name", sa.String(length=255), nullable=True),
        sa.Column("subscriber_relationship", sa.String(length=50), nullable=True),
        sa.Column("coverage_start", sa.Date(), nullable=False),
        sa.Column("coverage_end", sa.Date(), nullable=True),
        sa.Column("is_primary", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        sa.Column("status", sa.String(length=50), server_default="active", nullable=False),
        sa.Column("eligibility_status", sa.String(length=50), server_default="not_checked", nullable=False),
        sa.Column("eligibility_checked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("eligibility_reference", sa.String(length=100), nullable=True),
        sa.Column("eligibility_notes", sa.Text(), nullable=True),
        sa.Column("created_by_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("updated_by_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["created_by_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["patient_id"], ["patients.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["provider_id"], ["insurance_providers.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["updated_by_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_patient_insurance_policies_created_by_id"), "patient_insurance_policies", ["created_by_id"], unique=False)
    op.create_index(op.f("ix_patient_insurance_policies_eligibility_status"), "patient_insurance_policies", ["eligibility_status"], unique=False)
    op.create_index(op.f("ix_patient_insurance_policies_is_primary"), "patient_insurance_policies", ["is_primary"], unique=False)
    op.create_index("ix_patient_insurance_policies_patient_primary", "patient_insurance_policies", ["patient_id", "is_primary"], unique=False)
    op.create_index("ix_patient_insurance_policies_patient_status", "patient_insurance_policies", ["patient_id", "status"], unique=False)
    op.create_index(op.f("ix_patient_insurance_policies_patient_id"), "patient_insurance_policies", ["patient_id"], unique=False)
    op.create_index(op.f("ix_patient_insurance_policies_plan_name"), "patient_insurance_policies", ["plan_name"], unique=False)
    op.create_index(op.f("ix_patient_insurance_policies_policy_number"), "patient_insurance_policies", ["policy_number"], unique=False)
    op.create_index("ix_patient_insurance_policies_provider_status", "patient_insurance_policies", ["provider_id", "status"], unique=False)
    op.create_index(op.f("ix_patient_insurance_policies_provider_id"), "patient_insurance_policies", ["provider_id"], unique=False)
    op.create_index(op.f("ix_patient_insurance_policies_status"), "patient_insurance_policies", ["status"], unique=False)
    op.create_index(op.f("ix_patient_insurance_policies_updated_by_id"), "patient_insurance_policies", ["updated_by_id"], unique=False)

    op.create_table(
        "insurance_authorizations",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("policy_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("patient_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("appointment_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("visit_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("authorization_number", sa.String(length=100), nullable=True),
        sa.Column("service_type", sa.String(length=100), nullable=False),
        sa.Column("status", sa.String(length=50), server_default="pending", nullable=False),
        sa.Column("requested_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("approved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("created_by_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("updated_by_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["appointment_id"], ["appointments.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["created_by_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["patient_id"], ["patients.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["policy_id"], ["patient_insurance_policies.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["updated_by_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["visit_id"], ["visits.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_insurance_authorizations_appointment_id"), "insurance_authorizations", ["appointment_id"], unique=False)
    op.create_index(op.f("ix_insurance_authorizations_authorization_number"), "insurance_authorizations", ["authorization_number"], unique=False)
    op.create_index(op.f("ix_insurance_authorizations_created_by_id"), "insurance_authorizations", ["created_by_id"], unique=False)
    op.create_index("ix_insurance_authorizations_patient_status", "insurance_authorizations", ["patient_id", "status"], unique=False)
    op.create_index(op.f("ix_insurance_authorizations_patient_id"), "insurance_authorizations", ["patient_id"], unique=False)
    op.create_index("ix_insurance_authorizations_policy_status", "insurance_authorizations", ["policy_id", "status"], unique=False)
    op.create_index(op.f("ix_insurance_authorizations_policy_id"), "insurance_authorizations", ["policy_id"], unique=False)
    op.create_index(op.f("ix_insurance_authorizations_service_type"), "insurance_authorizations", ["service_type"], unique=False)
    op.create_index(op.f("ix_insurance_authorizations_status"), "insurance_authorizations", ["status"], unique=False)
    op.create_index(op.f("ix_insurance_authorizations_updated_by_id"), "insurance_authorizations", ["updated_by_id"], unique=False)
    op.create_index(op.f("ix_insurance_authorizations_visit_id"), "insurance_authorizations", ["visit_id"], unique=False)

    op.create_table(
        "insurance_claims",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("claim_number", sa.String(length=64), nullable=False),
        sa.Column("patient_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("policy_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("provider_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("appointment_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("visit_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("authorization_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("status", sa.String(length=50), server_default="pending", nullable=False),
        sa.Column("service_date", sa.Date(), nullable=True),
        sa.Column("diagnosis_code", sa.String(length=50), nullable=True),
        sa.Column("procedure_code", sa.String(length=50), nullable=True),
        sa.Column("billed_amount", sa.Numeric(12, 2), server_default="0.00", nullable=False),
        sa.Column("allowed_amount", sa.Numeric(12, 2), server_default="0.00", nullable=False),
        sa.Column("payer_paid_amount", sa.Numeric(12, 2), server_default="0.00", nullable=False),
        sa.Column("patient_responsibility_amount", sa.Numeric(12, 2), server_default="0.00", nullable=False),
        sa.Column("deductible_amount", sa.Numeric(12, 2), server_default="0.00", nullable=False),
        sa.Column("copay_amount", sa.Numeric(12, 2), server_default="0.00", nullable=False),
        sa.Column("coinsurance_amount", sa.Numeric(12, 2), server_default="0.00", nullable=False),
        sa.Column("denial_reason", sa.Text(), nullable=True),
        sa.Column("submitted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("adjudicated_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("created_by_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("updated_by_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["appointment_id"], ["appointments.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["authorization_id"], ["insurance_authorizations.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["created_by_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["patient_id"], ["patients.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["policy_id"], ["patient_insurance_policies.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["provider_id"], ["insurance_providers.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["updated_by_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["visit_id"], ["visits.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_insurance_claims_appointment_id"), "insurance_claims", ["appointment_id"], unique=False)
    op.create_index("ix_insurance_claims_appointment_status", "insurance_claims", ["appointment_id", "status"], unique=False)
    op.create_index(op.f("ix_insurance_claims_authorization_id"), "insurance_claims", ["authorization_id"], unique=False)
    op.create_index(op.f("ix_insurance_claims_claim_number"), "insurance_claims", ["claim_number"], unique=True)
    op.create_index(op.f("ix_insurance_claims_created_by_id"), "insurance_claims", ["created_by_id"], unique=False)
    op.create_index("ix_insurance_claims_patient_status", "insurance_claims", ["patient_id", "status"], unique=False)
    op.create_index(op.f("ix_insurance_claims_patient_id"), "insurance_claims", ["patient_id"], unique=False)
    op.create_index("ix_insurance_claims_provider_status", "insurance_claims", ["provider_id", "status"], unique=False)
    op.create_index(op.f("ix_insurance_claims_provider_id"), "insurance_claims", ["provider_id"], unique=False)
    op.create_index(op.f("ix_insurance_claims_policy_id"), "insurance_claims", ["policy_id"], unique=False)
    op.create_index(op.f("ix_insurance_claims_service_date"), "insurance_claims", ["service_date"], unique=False)
    op.create_index(op.f("ix_insurance_claims_status"), "insurance_claims", ["status"], unique=False)
    op.create_index(op.f("ix_insurance_claims_updated_by_id"), "insurance_claims", ["updated_by_id"], unique=False)
    op.create_index(op.f("ix_insurance_claims_visit_id"), "insurance_claims", ["visit_id"], unique=False)
    op.create_index("ix_insurance_claims_visit_status", "insurance_claims", ["visit_id", "status"], unique=False)

    op.create_table(
        "insurance_audit_events",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("actor_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("entity_type", sa.String(length=100), nullable=False),
        sa.Column("entity_id", sa.String(length=64), nullable=True),
        sa.Column("action", sa.String(length=100), nullable=False),
        sa.Column("patient_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("claim_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("policy_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("details", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["actor_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["claim_id"], ["insurance_claims.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["patient_id"], ["patients.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["policy_id"], ["patient_insurance_policies.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_insurance_audit_events_action"), "insurance_audit_events", ["action"], unique=False)
    op.create_index(op.f("ix_insurance_audit_events_actor_id"), "insurance_audit_events", ["actor_id"], unique=False)
    op.create_index(op.f("ix_insurance_audit_events_claim_id"), "insurance_audit_events", ["claim_id"], unique=False)
    op.create_index("ix_insurance_audit_events_claim_created", "insurance_audit_events", ["claim_id", "created_at"], unique=False)
    op.create_index("ix_insurance_audit_events_entity", "insurance_audit_events", ["entity_type", "entity_id"], unique=False)
    op.create_index(op.f("ix_insurance_audit_events_entity_id"), "insurance_audit_events", ["entity_id"], unique=False)
    op.create_index(op.f("ix_insurance_audit_events_entity_type"), "insurance_audit_events", ["entity_type"], unique=False)
    op.create_index("ix_insurance_audit_events_patient_created", "insurance_audit_events", ["patient_id", "created_at"], unique=False)
    op.create_index(op.f("ix_insurance_audit_events_patient_id"), "insurance_audit_events", ["patient_id"], unique=False)
    op.create_index(op.f("ix_insurance_audit_events_policy_id"), "insurance_audit_events", ["policy_id"], unique=False)


def downgrade() -> None:
    op.drop_index(op.f("ix_insurance_audit_events_policy_id"), table_name="insurance_audit_events")
    op.drop_index(op.f("ix_insurance_audit_events_patient_id"), table_name="insurance_audit_events")
    op.drop_index("ix_insurance_audit_events_patient_created", table_name="insurance_audit_events")
    op.drop_index(op.f("ix_insurance_audit_events_entity_type"), table_name="insurance_audit_events")
    op.drop_index(op.f("ix_insurance_audit_events_entity_id"), table_name="insurance_audit_events")
    op.drop_index("ix_insurance_audit_events_entity", table_name="insurance_audit_events")
    op.drop_index("ix_insurance_audit_events_claim_created", table_name="insurance_audit_events")
    op.drop_index(op.f("ix_insurance_audit_events_claim_id"), table_name="insurance_audit_events")
    op.drop_index(op.f("ix_insurance_audit_events_actor_id"), table_name="insurance_audit_events")
    op.drop_index(op.f("ix_insurance_audit_events_action"), table_name="insurance_audit_events")
    op.drop_table("insurance_audit_events")

    op.drop_index("ix_insurance_claims_visit_status", table_name="insurance_claims")
    op.drop_index(op.f("ix_insurance_claims_visit_id"), table_name="insurance_claims")
    op.drop_index(op.f("ix_insurance_claims_updated_by_id"), table_name="insurance_claims")
    op.drop_index(op.f("ix_insurance_claims_status"), table_name="insurance_claims")
    op.drop_index(op.f("ix_insurance_claims_service_date"), table_name="insurance_claims")
    op.drop_index(op.f("ix_insurance_claims_policy_id"), table_name="insurance_claims")
    op.drop_index(op.f("ix_insurance_claims_provider_id"), table_name="insurance_claims")
    op.drop_index("ix_insurance_claims_provider_status", table_name="insurance_claims")
    op.drop_index(op.f("ix_insurance_claims_patient_id"), table_name="insurance_claims")
    op.drop_index("ix_insurance_claims_patient_status", table_name="insurance_claims")
    op.drop_index(op.f("ix_insurance_claims_created_by_id"), table_name="insurance_claims")
    op.drop_index(op.f("ix_insurance_claims_claim_number"), table_name="insurance_claims")
    op.drop_index(op.f("ix_insurance_claims_authorization_id"), table_name="insurance_claims")
    op.drop_index("ix_insurance_claims_appointment_status", table_name="insurance_claims")
    op.drop_index(op.f("ix_insurance_claims_appointment_id"), table_name="insurance_claims")
    op.drop_table("insurance_claims")

    op.drop_index(op.f("ix_insurance_authorizations_visit_id"), table_name="insurance_authorizations")
    op.drop_index(op.f("ix_insurance_authorizations_updated_by_id"), table_name="insurance_authorizations")
    op.drop_index(op.f("ix_insurance_authorizations_status"), table_name="insurance_authorizations")
    op.drop_index(op.f("ix_insurance_authorizations_service_type"), table_name="insurance_authorizations")
    op.drop_index(op.f("ix_insurance_authorizations_policy_id"), table_name="insurance_authorizations")
    op.drop_index("ix_insurance_authorizations_policy_status", table_name="insurance_authorizations")
    op.drop_index(op.f("ix_insurance_authorizations_patient_id"), table_name="insurance_authorizations")
    op.drop_index("ix_insurance_authorizations_patient_status", table_name="insurance_authorizations")
    op.drop_index(op.f("ix_insurance_authorizations_created_by_id"), table_name="insurance_authorizations")
    op.drop_index(op.f("ix_insurance_authorizations_authorization_number"), table_name="insurance_authorizations")
    op.drop_index(op.f("ix_insurance_authorizations_appointment_id"), table_name="insurance_authorizations")
    op.drop_table("insurance_authorizations")

    op.drop_index(op.f("ix_patient_insurance_policies_updated_by_id"), table_name="patient_insurance_policies")
    op.drop_index(op.f("ix_patient_insurance_policies_status"), table_name="patient_insurance_policies")
    op.drop_index(op.f("ix_patient_insurance_policies_provider_id"), table_name="patient_insurance_policies")
    op.drop_index("ix_patient_insurance_policies_provider_status", table_name="patient_insurance_policies")
    op.drop_index(op.f("ix_patient_insurance_policies_policy_number"), table_name="patient_insurance_policies")
    op.drop_index(op.f("ix_patient_insurance_policies_plan_name"), table_name="patient_insurance_policies")
    op.drop_index(op.f("ix_patient_insurance_policies_patient_id"), table_name="patient_insurance_policies")
    op.drop_index("ix_patient_insurance_policies_patient_status", table_name="patient_insurance_policies")
    op.drop_index("ix_patient_insurance_policies_patient_primary", table_name="patient_insurance_policies")
    op.drop_index(op.f("ix_patient_insurance_policies_is_primary"), table_name="patient_insurance_policies")
    op.drop_index(op.f("ix_patient_insurance_policies_eligibility_status"), table_name="patient_insurance_policies")
    op.drop_index(op.f("ix_patient_insurance_policies_created_by_id"), table_name="patient_insurance_policies")
    op.drop_table("patient_insurance_policies")

    op.drop_index(op.f("ix_insurance_providers_updated_by_id"), table_name="insurance_providers")
    op.drop_index(op.f("ix_insurance_providers_payer_id"), table_name="insurance_providers")
    op.drop_index(op.f("ix_insurance_providers_name"), table_name="insurance_providers")
    op.drop_index(op.f("ix_insurance_providers_is_active"), table_name="insurance_providers")
    op.drop_index(op.f("ix_insurance_providers_created_by_id"), table_name="insurance_providers")
    op.drop_table("insurance_providers")
