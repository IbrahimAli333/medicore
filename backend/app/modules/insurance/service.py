from __future__ import annotations

import secrets
from datetime import date, datetime, timezone
from decimal import Decimal
from typing import Any, Optional
from uuid import UUID

from fastapi import HTTPException, Request, status
from sqlalchemy.orm import Session

from app.models.patient import Patient
from app.modules.appointments.models import Appointment
from app.modules.insurance.models import InsuranceAuthorization, InsuranceClaim, PatientInsurancePolicy
from app.modules.insurance.repository import InsuranceRepository
from app.modules.insurance.schemas import (
    AuthorizationStatus,
    ClaimStatus,
    ClaimStatusBreakdown,
    ClaimStatusUpdate,
    EligibilityStatus,
    EligibilityVerificationRead,
    InsuranceAuthorizationCreate,
    InsuranceAuthorizationUpdate,
    InsuranceClaimCreate,
    InsuranceClaimUpdate,
    InsuranceDashboardRead,
    InsuranceProviderCreate,
    InsuranceProviderUpdate,
    PatientInsurancePolicyCreate,
    PatientInsurancePolicyUpdate,
    insurance_authorization_date_error,
    insurance_claim_money_error,
    policy_coverage_date_error,
)
from app.modules.notifications.events import record_claim_update
from app.modules.visits.models import Visit
from app.services.audit import record_audit_log


CLAIM_STATUS_TRANSITIONS = {
    ClaimStatus.pending.value: {ClaimStatus.submitted.value},
    ClaimStatus.submitted.value: {
        ClaimStatus.approved.value,
        ClaimStatus.partially_approved.value,
        ClaimStatus.denied.value,
    },
    ClaimStatus.approved.value: set(),
    ClaimStatus.partially_approved.value: set(),
    ClaimStatus.denied.value: set(),
}


def _claim_status_value(status_value: ClaimStatus | str) -> str:
    return status_value.value if hasattr(status_value, "value") else str(status_value)


def reject_direct_claim_status_update(payload: InsuranceClaimUpdate) -> None:
    if payload.status is not None:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Use claim workflow endpoints to change status",
        )


def validate_claim_status_transition(current_status: str, next_status: ClaimStatus | str) -> None:
    next_status_value = _claim_status_value(next_status)
    if current_status == next_status_value:
        return
    if next_status_value not in CLAIM_STATUS_TRANSITIONS.get(current_status, set()):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Cannot move insurance claim from {current_status} to {next_status_value}",
        )


CLAIM_MONEY_FIELDS = {
    "billed_amount",
    "allowed_amount",
    "payer_paid_amount",
    "patient_responsibility_amount",
    "deductible_amount",
    "copay_amount",
    "coinsurance_amount",
}


class InsuranceService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.repository = InsuranceRepository(db)

    def _audit(
        self,
        request: Request,
        *,
        actor_id: Optional[UUID],
        action: str,
        entity_type: str,
        entity_id: Optional[UUID | str],
        patient_id: Optional[UUID] = None,
        claim_id: Optional[UUID] = None,
        policy_id: Optional[UUID] = None,
        details: Optional[dict[str, Any]] = None,
    ) -> None:
        record_audit_log(
            self.db,
            actor_id=actor_id,
            action=action,
            entity_type=entity_type,
            entity_id=entity_id,
            request=request,
            details=details,
        )
        self.repository.add_audit_event(
            actor_id=actor_id,
            entity_type=entity_type,
            entity_id=str(entity_id) if entity_id else None,
            action=action,
            patient_id=patient_id,
            claim_id=claim_id,
            policy_id=policy_id,
            details=details,
        )

    def list_providers(
        self,
        *,
        skip: int,
        limit: int,
        q: Optional[str],
        is_active: Optional[bool],
    ):
        return self.repository.list_providers(skip=skip, limit=limit, q=q, is_active=is_active)

    def get_provider(self, provider_id: UUID):
        provider = self.repository.get_provider(provider_id)
        if not provider:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Insurance provider not found")
        return provider

    def create_provider(self, payload: InsuranceProviderCreate, actor_id: UUID, request: Request):
        if self.repository.get_provider_by_name(payload.name):
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Insurance provider name already exists")
        if payload.payer_id and self.repository.get_provider_by_payer_id(payload.payer_id):
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Payer ID already exists")
        provider = self.repository.create_provider(payload, actor_id)
        self._audit(
            request,
            actor_id=actor_id,
            action="create_insurance_provider",
            entity_type="insurance_provider",
            entity_id=provider.id,
            details={"name": provider.name, "payer_id": provider.payer_id},
        )
        return provider

    def update_provider(
        self,
        provider_id: UUID,
        payload: InsuranceProviderUpdate,
        actor_id: UUID,
        request: Request,
    ):
        provider = self.get_provider(provider_id)
        if payload.name:
            existing = self.repository.get_provider_by_name(payload.name)
            if existing and existing.id != provider.id:
                raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Insurance provider name already exists")
        if payload.payer_id:
            existing = self.repository.get_provider_by_payer_id(payload.payer_id)
            if existing and existing.id != provider.id:
                raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Payer ID already exists")
        provider = self.repository.update_provider(provider, payload, actor_id)
        self._audit(
            request,
            actor_id=actor_id,
            action="update_insurance_provider",
            entity_type="insurance_provider",
            entity_id=provider.id,
            details={"is_active": provider.is_active},
        )
        return provider

    def deactivate_provider(self, provider_id: UUID, actor_id: UUID, request: Request):
        provider = self.get_provider(provider_id)
        provider = self.repository.update_provider(provider, InsuranceProviderUpdate(is_active=False), actor_id)
        self._audit(
            request,
            actor_id=actor_id,
            action="deactivate_insurance_provider",
            entity_type="insurance_provider",
            entity_id=provider.id,
            details={"name": provider.name},
        )
        return provider

    def _validate_patient(self, patient_id: UUID) -> Patient:
        patient = self.db.get(Patient, patient_id)
        if not patient or getattr(patient, "is_deleted", False):
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Patient not found")
        return patient

    def _validate_provider(self, provider_id: UUID):
        provider = self.repository.get_provider(provider_id)
        if not provider:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Insurance provider not found")
        return provider

    @staticmethod
    def _validate_policy_coverage_dates(coverage_start: date, coverage_end: Optional[date]) -> None:
        error = policy_coverage_date_error(coverage_start, coverage_end)
        if error:
            raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=error)

    @classmethod
    def _validate_policy_update_coverage_dates(
        cls,
        policy: PatientInsurancePolicy,
        payload: PatientInsurancePolicyUpdate,
    ) -> None:
        if "coverage_start" in payload.model_fields_set and payload.coverage_start is None:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail="coverage_start cannot be null",
            )
        coverage_start = payload.coverage_start or policy.coverage_start
        coverage_end = payload.coverage_end if "coverage_end" in payload.model_fields_set else policy.coverage_end
        cls._validate_policy_coverage_dates(coverage_start, coverage_end)

    @staticmethod
    def _validate_claim_money(
        *,
        billed_amount: Decimal,
        allowed_amount: Decimal,
        payer_paid_amount: Decimal,
        patient_responsibility_amount: Decimal,
        deductible_amount: Decimal,
        copay_amount: Decimal,
        coinsurance_amount: Decimal,
    ) -> None:
        error = insurance_claim_money_error(
            billed_amount=billed_amount,
            allowed_amount=allowed_amount,
            payer_paid_amount=payer_paid_amount,
            patient_responsibility_amount=patient_responsibility_amount,
            deductible_amount=deductible_amount,
            copay_amount=copay_amount,
            coinsurance_amount=coinsurance_amount,
        )
        if error:
            raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=error)

    @classmethod
    def _validate_claim_payload_money(cls, payload: InsuranceClaimCreate | InsuranceClaimUpdate) -> None:
        cls._validate_claim_money(
            billed_amount=payload.billed_amount,
            allowed_amount=payload.allowed_amount,
            payer_paid_amount=payload.payer_paid_amount,
            patient_responsibility_amount=payload.patient_responsibility_amount,
            deductible_amount=payload.deductible_amount,
            copay_amount=payload.copay_amount,
            coinsurance_amount=payload.coinsurance_amount,
        )

    @classmethod
    def _validate_claim_update_money(cls, claim: InsuranceClaim, payload: InsuranceClaimUpdate) -> None:
        if not (payload.model_fields_set & CLAIM_MONEY_FIELDS):
            return
        cls._validate_claim_money(
            billed_amount=payload.billed_amount if payload.billed_amount is not None else claim.billed_amount,
            allowed_amount=payload.allowed_amount if payload.allowed_amount is not None else claim.allowed_amount,
            payer_paid_amount=(
                payload.payer_paid_amount if payload.payer_paid_amount is not None else claim.payer_paid_amount
            ),
            patient_responsibility_amount=(
                payload.patient_responsibility_amount
                if payload.patient_responsibility_amount is not None
                else claim.patient_responsibility_amount
            ),
            deductible_amount=payload.deductible_amount if payload.deductible_amount is not None else claim.deductible_amount,
            copay_amount=payload.copay_amount if payload.copay_amount is not None else claim.copay_amount,
            coinsurance_amount=(
                payload.coinsurance_amount if payload.coinsurance_amount is not None else claim.coinsurance_amount
            ),
        )

    @classmethod
    def _validate_existing_claim_money(cls, claim: InsuranceClaim) -> None:
        cls._validate_claim_money(
            billed_amount=claim.billed_amount,
            allowed_amount=claim.allowed_amount,
            payer_paid_amount=claim.payer_paid_amount,
            patient_responsibility_amount=claim.patient_responsibility_amount,
            deductible_amount=claim.deductible_amount,
            copay_amount=claim.copay_amount,
            coinsurance_amount=claim.coinsurance_amount,
        )

    @staticmethod
    def _validate_authorization_dates(
        requested_at: Optional[datetime],
        approved_at: Optional[datetime],
        expires_at: Optional[datetime],
    ) -> None:
        error = insurance_authorization_date_error(requested_at, approved_at, expires_at)
        if error:
            raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=error)

    @classmethod
    def _validate_authorization_update_dates(
        cls,
        authorization: InsuranceAuthorization,
        payload: InsuranceAuthorizationUpdate,
    ) -> None:
        requested_at = (
            payload.requested_at if "requested_at" in payload.model_fields_set else authorization.requested_at
        )
        approved_at = payload.approved_at if "approved_at" in payload.model_fields_set else authorization.approved_at
        expires_at = payload.expires_at if "expires_at" in payload.model_fields_set else authorization.expires_at
        cls._validate_authorization_dates(requested_at, approved_at, expires_at)

    def _validate_appointment(self, appointment_id: Optional[UUID], patient_id: UUID) -> None:
        if not appointment_id:
            return
        appointment = self.db.get(Appointment, appointment_id)
        if not appointment:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Appointment not found")
        if appointment.patient_id != patient_id:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail="Appointment does not belong to this patient",
            )

    def _validate_visit(self, visit_id: Optional[UUID], patient_id: UUID) -> None:
        if not visit_id:
            return
        visit = self.db.get(Visit, visit_id)
        if not visit:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Visit not found")
        if visit.patient_id != patient_id:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail="Visit does not belong to this patient",
            )

    def list_policies(
        self,
        *,
        skip: int,
        limit: int,
        q: Optional[str],
        patient_id: Optional[UUID],
        provider_id: Optional[UUID],
        status_filter: Optional[str],
        eligibility_status: Optional[str],
    ):
        return self.repository.list_policies(
            skip=skip,
            limit=limit,
            q=q,
            patient_id=patient_id,
            provider_id=provider_id,
            status=status_filter,
            eligibility_status=eligibility_status,
        )

    def get_policy(self, policy_id: UUID) -> PatientInsurancePolicy:
        policy = self.repository.get_policy(policy_id)
        if not policy:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Insurance policy not found")
        return policy

    def create_policy(self, payload: PatientInsurancePolicyCreate, actor_id: UUID, request: Request):
        self._validate_policy_coverage_dates(payload.coverage_start, payload.coverage_end)
        self._validate_patient(payload.patient_id)
        self._validate_provider(payload.provider_id)
        policy = self.repository.create_policy(payload, actor_id)
        self._audit(
            request,
            actor_id=actor_id,
            action="create_patient_insurance_policy",
            entity_type="insurance_policy",
            entity_id=policy.id,
            patient_id=policy.patient_id,
            policy_id=policy.id,
            details={"provider_id": str(policy.provider_id), "policy_number": policy.policy_number},
        )
        return policy

    def update_policy(
        self,
        policy_id: UUID,
        payload: PatientInsurancePolicyUpdate,
        actor_id: UUID,
        request: Request,
    ):
        policy = self.get_policy(policy_id)
        if payload.provider_id:
            self._validate_provider(payload.provider_id)
        self._validate_policy_update_coverage_dates(policy, payload)
        policy = self.repository.update_policy(policy, payload, actor_id)
        self._audit(
            request,
            actor_id=actor_id,
            action="update_patient_insurance_policy",
            entity_type="insurance_policy",
            entity_id=policy.id,
            patient_id=policy.patient_id,
            policy_id=policy.id,
            details={"status": policy.status, "eligibility_status": policy.eligibility_status},
        )
        return policy

    def verify_eligibility(self, policy_id: UUID, actor_id: UUID, request: Request) -> EligibilityVerificationRead:
        policy = self.get_policy(policy_id)
        today = date.today()
        is_eligible = (
            policy.status == "active"
            and policy.coverage_start <= today
            and (policy.coverage_end is None or policy.coverage_end >= today)
        )
        checked_at = datetime.now(timezone.utc)
        reference = f"ELG-{checked_at:%Y%m%d}-{secrets.token_hex(3).upper()}"
        policy.eligibility_status = EligibilityStatus.eligible.value if is_eligible else EligibilityStatus.ineligible.value
        policy.eligibility_checked_at = checked_at
        policy.eligibility_reference = reference
        policy.eligibility_notes = "Coverage active for service date." if is_eligible else "Coverage not active for today's date."
        policy.updated_by_id = actor_id
        self.db.add(policy)
        self.db.commit()
        self.db.refresh(policy)
        self._audit(
            request,
            actor_id=actor_id,
            action="verify_insurance_eligibility",
            entity_type="eligibility_verification",
            entity_id=reference,
            patient_id=policy.patient_id,
            policy_id=policy.id,
            details={"status": policy.eligibility_status, "reference": reference},
        )
        return EligibilityVerificationRead(
            policy_id=policy.id,
            status=EligibilityStatus(policy.eligibility_status),
            checked_at=checked_at,
            reference=reference,
            notes=policy.eligibility_notes,
        )

    def _validate_policy_for_patient(self, policy_id: UUID, patient_id: UUID) -> PatientInsurancePolicy:
        policy = self.get_policy(policy_id)
        if policy.patient_id != patient_id:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail="Insurance policy does not belong to this patient",
            )
        return policy

    def list_authorizations(
        self,
        *,
        skip: int,
        limit: int,
        q: Optional[str],
        patient_id: Optional[UUID],
        policy_id: Optional[UUID],
        status_filter: Optional[str],
    ):
        return self.repository.list_authorizations(
            skip=skip,
            limit=limit,
            q=q,
            patient_id=patient_id,
            policy_id=policy_id,
            status=status_filter,
        )

    def get_authorization(self, authorization_id: UUID) -> InsuranceAuthorization:
        authorization = self.repository.get_authorization(authorization_id)
        if not authorization:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Insurance authorization not found")
        return authorization

    def create_authorization(self, payload: InsuranceAuthorizationCreate, actor_id: UUID, request: Request):
        self._validate_authorization_dates(payload.requested_at, payload.approved_at, payload.expires_at)
        self._validate_patient(payload.patient_id)
        self._validate_policy_for_patient(payload.policy_id, payload.patient_id)
        self._validate_appointment(payload.appointment_id, payload.patient_id)
        self._validate_visit(payload.visit_id, payload.patient_id)
        authorization = self.repository.create_authorization(payload, actor_id)
        self._audit(
            request,
            actor_id=actor_id,
            action="create_insurance_authorization",
            entity_type="insurance_authorization",
            entity_id=authorization.id,
            patient_id=authorization.patient_id,
            policy_id=authorization.policy_id,
            details={"status": authorization.status, "service_type": authorization.service_type},
        )
        return authorization

    def update_authorization(
        self,
        authorization_id: UUID,
        payload: InsuranceAuthorizationUpdate,
        actor_id: UUID,
        request: Request,
    ):
        authorization = self.get_authorization(authorization_id)
        if payload.status == AuthorizationStatus.approved and not payload.approved_at:
            payload = payload.model_copy(update={"approved_at": datetime.now(timezone.utc)})
        self._validate_authorization_update_dates(authorization, payload)
        authorization = self.repository.update_authorization(authorization, payload, actor_id)
        self._audit(
            request,
            actor_id=actor_id,
            action="update_insurance_authorization",
            entity_type="insurance_authorization",
            entity_id=authorization.id,
            patient_id=authorization.patient_id,
            policy_id=authorization.policy_id,
            details={"status": authorization.status},
        )
        return authorization

    def _generate_claim_number(self) -> str:
        today = datetime.now(timezone.utc)
        for _ in range(10):
            claim_number = f"CLM-{today:%Y%m%d}-{secrets.token_hex(3).upper()}"
            if not self.repository.get_claim_by_number(claim_number):
                return claim_number
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Could not generate claim number")

    @staticmethod
    def _responsibility_from_components(
        deductible: Decimal,
        copay: Decimal,
        coinsurance: Decimal,
        current: Decimal,
    ) -> Decimal:
        component_total = deductible + copay + coinsurance
        return component_total if component_total > 0 else current

    def list_claims(
        self,
        *,
        skip: int,
        limit: int,
        q: Optional[str],
        patient_id: Optional[UUID],
        provider_id: Optional[UUID],
        status_filter: Optional[str],
        appointment_id: Optional[UUID],
        visit_id: Optional[UUID],
    ):
        return self.repository.list_claims(
            skip=skip,
            limit=limit,
            q=q,
            patient_id=patient_id,
            provider_id=provider_id,
            status=status_filter,
            appointment_id=appointment_id,
            visit_id=visit_id,
        )

    def get_claim(self, claim_id: UUID) -> InsuranceClaim:
        claim = self.repository.get_claim(claim_id)
        if not claim:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Insurance claim not found")
        return claim

    def create_claim(self, payload: InsuranceClaimCreate, actor_id: UUID, request: Request):
        self._validate_patient(payload.patient_id)
        policy = self._validate_policy_for_patient(payload.policy_id, payload.patient_id)
        provider_id = payload.provider_id or policy.provider_id
        self._validate_provider(provider_id)
        if provider_id != policy.provider_id:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail="Claim provider must match the policy provider",
            )
        self._validate_appointment(payload.appointment_id, payload.patient_id)
        self._validate_visit(payload.visit_id, payload.patient_id)
        if payload.authorization_id:
            authorization = self.get_authorization(payload.authorization_id)
            if authorization.patient_id != payload.patient_id or authorization.policy_id != payload.policy_id:
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                    detail="Authorization does not match this patient policy",
                )
        patient_responsibility = self._responsibility_from_components(
            payload.deductible_amount,
            payload.copay_amount,
            payload.coinsurance_amount,
            payload.patient_responsibility_amount,
        )
        claim_payload = payload.model_copy(
            update={
                "provider_id": provider_id,
                "patient_responsibility_amount": patient_responsibility,
            }
        )
        self._validate_claim_payload_money(claim_payload)
        claim = self.repository.create_claim(self._generate_claim_number(), claim_payload, actor_id)
        self._audit(
            request,
            actor_id=actor_id,
            action="create_insurance_claim",
            entity_type="insurance_claim",
            entity_id=claim.id,
            patient_id=claim.patient_id,
            claim_id=claim.id,
            policy_id=claim.policy_id,
            details={"claim_number": claim.claim_number, "status": claim.status},
        )
        record_claim_update(self.db, claim=claim, actor_id=actor_id, action="created")
        return claim

    def update_claim(self, claim_id: UUID, payload: InsuranceClaimUpdate, actor_id: UUID, request: Request):
        claim = self.get_claim(claim_id)
        reject_direct_claim_status_update(payload)
        if payload.policy_id:
            policy = self._validate_policy_for_patient(payload.policy_id, claim.patient_id)
            if not payload.provider_id:
                payload = payload.model_copy(update={"provider_id": policy.provider_id})
        if payload.provider_id:
            self._validate_provider(payload.provider_id)
        if payload.appointment_id:
            self._validate_appointment(payload.appointment_id, claim.patient_id)
        if payload.visit_id:
            self._validate_visit(payload.visit_id, claim.patient_id)
        if payload.authorization_id:
            authorization = self.get_authorization(payload.authorization_id)
            policy_id = payload.policy_id or claim.policy_id
            if authorization.patient_id != claim.patient_id or authorization.policy_id != policy_id:
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                    detail="Authorization does not match this patient policy",
                )
        self._validate_claim_update_money(claim, payload)
        claim = self.repository.update_claim(claim, payload, actor_id)
        self._audit(
            request,
            actor_id=actor_id,
            action="update_insurance_claim",
            entity_type="insurance_claim",
            entity_id=claim.id,
            patient_id=claim.patient_id,
            claim_id=claim.id,
            policy_id=claim.policy_id,
            details={"claim_number": claim.claim_number, "status": claim.status},
        )
        record_claim_update(self.db, claim=claim, actor_id=actor_id, action="updated")
        return claim

    def submit_claim(self, claim_id: UUID, actor_id: UUID, request: Request):
        claim = self.get_claim(claim_id)
        validate_claim_status_transition(claim.status, ClaimStatus.submitted)
        self._validate_existing_claim_money(claim)
        payload = InsuranceClaimUpdate(status=ClaimStatus.submitted, submitted_at=datetime.now(timezone.utc))
        claim = self.repository.update_claim(claim, payload, actor_id)
        self._audit(
            request,
            actor_id=actor_id,
            action="submit_insurance_claim",
            entity_type="insurance_claim",
            entity_id=claim.id,
            patient_id=claim.patient_id,
            claim_id=claim.id,
            policy_id=claim.policy_id,
            details={"claim_number": claim.claim_number, "status": claim.status},
        )
        record_claim_update(self.db, claim=claim, actor_id=actor_id, action="submitted")
        return claim

    def update_claim_status(
        self,
        claim_id: UUID,
        payload: ClaimStatusUpdate,
        actor_id: UUID,
        request: Request,
    ):
        claim = self.get_claim(claim_id)
        validate_claim_status_transition(claim.status, payload.status)
        if payload.status == ClaimStatus.denied and not (payload.denial_reason or claim.denial_reason):
            raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail="denial_reason is required")
        update_data: dict[str, Any] = {
            "status": payload.status,
            "denial_reason": payload.denial_reason,
            "notes": payload.notes if payload.notes is not None else claim.notes,
        }
        for field in (
            "allowed_amount",
            "payer_paid_amount",
            "deductible_amount",
            "copay_amount",
            "coinsurance_amount",
        ):
            value = getattr(payload, field)
            if value is not None:
                update_data[field] = value
        adjudicated_statuses = {ClaimStatus.approved, ClaimStatus.denied, ClaimStatus.partially_approved}
        if payload.status in adjudicated_statuses:
            update_data["adjudicated_at"] = datetime.now(timezone.utc)
        deductible = update_data.get("deductible_amount", claim.deductible_amount)
        copay = update_data.get("copay_amount", claim.copay_amount)
        coinsurance = update_data.get("coinsurance_amount", claim.coinsurance_amount)
        update_data["patient_responsibility_amount"] = self._responsibility_from_components(
            deductible,
            copay,
            coinsurance,
            claim.patient_responsibility_amount,
        )
        self._validate_claim_update_money(claim, InsuranceClaimUpdate(**update_data))
        claim = self.repository.update_claim(claim, InsuranceClaimUpdate(**update_data), actor_id)
        self._audit(
            request,
            actor_id=actor_id,
            action="update_insurance_claim_status",
            entity_type="insurance_claim",
            entity_id=claim.id,
            patient_id=claim.patient_id,
            claim_id=claim.id,
            policy_id=claim.policy_id,
            details={"claim_number": claim.claim_number, "status": claim.status},
        )
        record_claim_update(self.db, claim=claim, actor_id=actor_id, action="status_changed")
        return claim

    def list_audit_events(
        self,
        *,
        skip: int,
        limit: int,
        entity_type: Optional[str],
        entity_id: Optional[str],
        patient_id: Optional[UUID],
        claim_id: Optional[UUID],
        policy_id: Optional[UUID],
    ):
        return self.repository.list_audit_events(
            skip=skip,
            limit=limit,
            entity_type=entity_type,
            entity_id=entity_id,
            patient_id=patient_id,
            claim_id=claim_id,
            policy_id=policy_id,
        )

    def dashboard(self) -> InsuranceDashboardRead:
        status_counts = {status.value: 0 for status in ClaimStatus}
        for status_name, count in self.repository.claim_status_breakdown():
            if status_name in status_counts:
                status_counts[status_name] = count
        return InsuranceDashboardRead(
            total_claims=self.repository.count_claims(),
            pending_claims=status_counts[ClaimStatus.pending.value],
            submitted_claims=status_counts[ClaimStatus.submitted.value],
            approved_claims=status_counts[ClaimStatus.approved.value],
            denied_claims=status_counts[ClaimStatus.denied.value],
            partially_approved_claims=status_counts[ClaimStatus.partially_approved.value],
            total_billed_amount=self.repository.sum_claim_field("billed_amount"),
            total_allowed_amount=self.repository.sum_claim_field("allowed_amount"),
            total_payer_paid_amount=self.repository.sum_claim_field("payer_paid_amount"),
            total_patient_responsibility_amount=self.repository.sum_claim_field("patient_responsibility_amount"),
            active_policies=self.repository.count_active_policies(),
            active_providers=self.repository.count_active_providers(),
            status_breakdown=[
                ClaimStatusBreakdown(status=ClaimStatus(status_name), count=count)
                for status_name, count in status_counts.items()
            ],
            recent_claims=self.repository.list_claims(
                skip=0,
                limit=5,
                q=None,
                patient_id=None,
                provider_id=None,
                status=None,
                appointment_id=None,
                visit_id=None,
            ),
        )
