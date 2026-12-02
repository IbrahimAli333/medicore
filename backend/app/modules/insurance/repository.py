from __future__ import annotations

from decimal import Decimal
from typing import Any, Optional
from uuid import UUID

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, selectinload

from app.models.patient import Patient
from app.modules.insurance.models import (
    InsuranceAuditEvent,
    InsuranceAuthorization,
    InsuranceClaim,
    InsuranceProvider,
    PatientInsurancePolicy,
)
from app.modules.insurance.schemas import (
    InsuranceAuthorizationCreate,
    InsuranceAuthorizationUpdate,
    InsuranceClaimCreate,
    InsuranceClaimUpdate,
    InsuranceProviderCreate,
    InsuranceProviderUpdate,
    PatientInsurancePolicyCreate,
    PatientInsurancePolicyUpdate,
)


class InsuranceRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def get_provider(self, provider_id: UUID) -> Optional[InsuranceProvider]:
        return self.db.get(InsuranceProvider, provider_id)

    def get_provider_by_name(self, name: str) -> Optional[InsuranceProvider]:
        return self.db.scalar(select(InsuranceProvider).where(func.lower(InsuranceProvider.name) == name.lower()))

    def get_provider_by_payer_id(self, payer_id: str) -> Optional[InsuranceProvider]:
        return self.db.scalar(select(InsuranceProvider).where(InsuranceProvider.payer_id == payer_id))

    def list_providers(
        self,
        *,
        skip: int,
        limit: int,
        q: Optional[str],
        is_active: Optional[bool],
    ) -> list[InsuranceProvider]:
        statement = select(InsuranceProvider)
        if is_active is not None:
            statement = statement.where(InsuranceProvider.is_active.is_(is_active))
        if q:
            search = f"%{q.strip()}%"
            statement = statement.where(
                or_(
                    InsuranceProvider.name.ilike(search),
                    InsuranceProvider.payer_id.ilike(search),
                    InsuranceProvider.email.ilike(search),
                    InsuranceProvider.phone.ilike(search),
                )
            )
        statement = statement.order_by(InsuranceProvider.name).offset(skip).limit(limit)
        return list(self.db.scalars(statement).all())

    def create_provider(self, payload: InsuranceProviderCreate, actor_id: Optional[UUID]) -> InsuranceProvider:
        provider = InsuranceProvider(**payload.model_dump(), created_by_id=actor_id, updated_by_id=actor_id)
        self.db.add(provider)
        self.db.flush()
        self.db.refresh(provider)
        return provider

    def update_provider(
        self,
        provider: InsuranceProvider,
        payload: InsuranceProviderUpdate,
        actor_id: Optional[UUID],
    ) -> InsuranceProvider:
        for field, value in payload.model_dump(exclude_unset=True).items():
            setattr(provider, field, value)
        provider.updated_by_id = actor_id
        self.db.add(provider)
        self.db.flush()
        self.db.refresh(provider)
        return provider

    def get_policy(self, policy_id: UUID) -> Optional[PatientInsurancePolicy]:
        return self.db.scalar(
            select(PatientInsurancePolicy)
            .options(
                selectinload(PatientInsurancePolicy.patient),
                selectinload(PatientInsurancePolicy.provider),
            )
            .where(PatientInsurancePolicy.id == policy_id)
        )

    def list_policies(
        self,
        *,
        skip: int,
        limit: int,
        q: Optional[str],
        patient_id: Optional[UUID],
        provider_id: Optional[UUID],
        status: Optional[str],
        eligibility_status: Optional[str],
    ) -> list[PatientInsurancePolicy]:
        statement = select(PatientInsurancePolicy).options(
            selectinload(PatientInsurancePolicy.patient),
            selectinload(PatientInsurancePolicy.provider),
        )
        if patient_id:
            statement = statement.where(PatientInsurancePolicy.patient_id == patient_id)
        if provider_id:
            statement = statement.where(PatientInsurancePolicy.provider_id == provider_id)
        if status:
            statement = statement.where(PatientInsurancePolicy.status == status)
        if eligibility_status:
            statement = statement.where(PatientInsurancePolicy.eligibility_status == eligibility_status)
        if q:
            search = f"%{q.strip()}%"
            statement = statement.join(PatientInsurancePolicy.patient).join(PatientInsurancePolicy.provider)
            statement = statement.where(
                or_(
                    PatientInsurancePolicy.plan_name.ilike(search),
                    PatientInsurancePolicy.policy_number.ilike(search),
                    PatientInsurancePolicy.group_number.ilike(search),
                    Patient.medical_record_number.ilike(search),
                    Patient.first_name.ilike(search),
                    Patient.last_name.ilike(search),
                    InsuranceProvider.name.ilike(search),
                    InsuranceProvider.payer_id.ilike(search),
                )
            )
        statement = statement.order_by(PatientInsurancePolicy.created_at.desc()).offset(skip).limit(limit)
        return list(self.db.scalars(statement).all())

    def create_policy(
        self,
        payload: PatientInsurancePolicyCreate,
        actor_id: Optional[UUID],
    ) -> PatientInsurancePolicy:
        policy = PatientInsurancePolicy(**payload.model_dump(), created_by_id=actor_id, updated_by_id=actor_id)
        self.db.add(policy)
        self.db.flush()
        return self.get_policy(policy.id) or policy

    def update_policy(
        self,
        policy: PatientInsurancePolicy,
        payload: PatientInsurancePolicyUpdate,
        actor_id: Optional[UUID],
    ) -> PatientInsurancePolicy:
        for field, value in payload.model_dump(exclude_unset=True).items():
            setattr(policy, field, value)
        policy.updated_by_id = actor_id
        self.db.add(policy)
        self.db.flush()
        return self.get_policy(policy.id) or policy

    def get_authorization(self, authorization_id: UUID) -> Optional[InsuranceAuthorization]:
        return self.db.scalar(
            select(InsuranceAuthorization)
            .options(
                selectinload(InsuranceAuthorization.patient),
                selectinload(InsuranceAuthorization.visit),
                selectinload(InsuranceAuthorization.policy).selectinload(PatientInsurancePolicy.provider),
                selectinload(InsuranceAuthorization.policy).selectinload(PatientInsurancePolicy.patient),
            )
            .where(InsuranceAuthorization.id == authorization_id)
        )

    def list_authorizations(
        self,
        *,
        skip: int,
        limit: int,
        q: Optional[str],
        patient_id: Optional[UUID],
        policy_id: Optional[UUID],
        status: Optional[str],
    ) -> list[InsuranceAuthorization]:
        statement = select(InsuranceAuthorization).options(
            selectinload(InsuranceAuthorization.patient),
            selectinload(InsuranceAuthorization.visit),
            selectinload(InsuranceAuthorization.policy).selectinload(PatientInsurancePolicy.provider),
            selectinload(InsuranceAuthorization.policy).selectinload(PatientInsurancePolicy.patient),
        )
        if patient_id:
            statement = statement.where(InsuranceAuthorization.patient_id == patient_id)
        if policy_id:
            statement = statement.where(InsuranceAuthorization.policy_id == policy_id)
        if status:
            statement = statement.where(InsuranceAuthorization.status == status)
        if q:
            search = f"%{q.strip()}%"
            statement = statement.join(InsuranceAuthorization.patient)
            statement = statement.where(
                or_(
                    InsuranceAuthorization.authorization_number.ilike(search),
                    InsuranceAuthorization.service_type.ilike(search),
                    Patient.medical_record_number.ilike(search),
                    Patient.first_name.ilike(search),
                    Patient.last_name.ilike(search),
                )
            )
        statement = statement.order_by(InsuranceAuthorization.created_at.desc()).offset(skip).limit(limit)
        return list(self.db.scalars(statement).all())

    def create_authorization(
        self,
        payload: InsuranceAuthorizationCreate,
        actor_id: Optional[UUID],
    ) -> InsuranceAuthorization:
        authorization = InsuranceAuthorization(**payload.model_dump(), created_by_id=actor_id, updated_by_id=actor_id)
        self.db.add(authorization)
        self.db.flush()
        return self.get_authorization(authorization.id) or authorization

    def update_authorization(
        self,
        authorization: InsuranceAuthorization,
        payload: InsuranceAuthorizationUpdate,
        actor_id: Optional[UUID],
    ) -> InsuranceAuthorization:
        for field, value in payload.model_dump(exclude_unset=True).items():
            setattr(authorization, field, value)
        authorization.updated_by_id = actor_id
        self.db.add(authorization)
        self.db.flush()
        return self.get_authorization(authorization.id) or authorization

    def get_claim(self, claim_id: UUID) -> Optional[InsuranceClaim]:
        return self.db.scalar(
            select(InsuranceClaim)
            .options(
                selectinload(InsuranceClaim.patient),
                selectinload(InsuranceClaim.provider),
                selectinload(InsuranceClaim.appointment),
                selectinload(InsuranceClaim.visit),
                selectinload(InsuranceClaim.policy).selectinload(PatientInsurancePolicy.patient),
                selectinload(InsuranceClaim.policy).selectinload(PatientInsurancePolicy.provider),
                selectinload(InsuranceClaim.authorization)
                .selectinload(InsuranceAuthorization.policy)
                .selectinload(PatientInsurancePolicy.provider),
                selectinload(InsuranceClaim.authorization)
                .selectinload(InsuranceAuthorization.policy)
                .selectinload(PatientInsurancePolicy.patient),
            )
            .where(InsuranceClaim.id == claim_id)
        )

    def get_claim_by_number(self, claim_number: str) -> Optional[InsuranceClaim]:
        return self.db.scalar(select(InsuranceClaim).where(InsuranceClaim.claim_number == claim_number))

    def list_claims(
        self,
        *,
        skip: int,
        limit: int,
        q: Optional[str],
        patient_id: Optional[UUID],
        provider_id: Optional[UUID],
        status: Optional[str],
        appointment_id: Optional[UUID],
        visit_id: Optional[UUID],
    ) -> list[InsuranceClaim]:
        statement = select(InsuranceClaim).options(
            selectinload(InsuranceClaim.patient),
            selectinload(InsuranceClaim.provider),
            selectinload(InsuranceClaim.appointment),
            selectinload(InsuranceClaim.visit),
            selectinload(InsuranceClaim.policy).selectinload(PatientInsurancePolicy.provider),
            selectinload(InsuranceClaim.policy).selectinload(PatientInsurancePolicy.patient),
            selectinload(InsuranceClaim.authorization),
        )
        if patient_id:
            statement = statement.where(InsuranceClaim.patient_id == patient_id)
        if provider_id:
            statement = statement.where(InsuranceClaim.provider_id == provider_id)
        if status:
            statement = statement.where(InsuranceClaim.status == status)
        if appointment_id:
            statement = statement.where(InsuranceClaim.appointment_id == appointment_id)
        if visit_id:
            statement = statement.where(InsuranceClaim.visit_id == visit_id)
        if q:
            search = f"%{q.strip()}%"
            statement = statement.join(InsuranceClaim.patient).join(InsuranceClaim.provider)
            statement = statement.where(
                or_(
                    InsuranceClaim.claim_number.ilike(search),
                    InsuranceClaim.diagnosis_code.ilike(search),
                    InsuranceClaim.procedure_code.ilike(search),
                    Patient.medical_record_number.ilike(search),
                    Patient.first_name.ilike(search),
                    Patient.last_name.ilike(search),
                    InsuranceProvider.name.ilike(search),
                    InsuranceProvider.payer_id.ilike(search),
                )
            )
        statement = statement.order_by(InsuranceClaim.created_at.desc()).offset(skip).limit(limit)
        return list(self.db.scalars(statement).all())

    def create_claim(self, claim_number: str, payload: InsuranceClaimCreate, actor_id: Optional[UUID]) -> InsuranceClaim:
        data = payload.model_dump()
        claim = InsuranceClaim(**data, claim_number=claim_number, created_by_id=actor_id, updated_by_id=actor_id)
        self.db.add(claim)
        self.db.flush()
        return self.get_claim(claim.id) or claim

    def update_claim(
        self,
        claim: InsuranceClaim,
        payload: InsuranceClaimUpdate,
        actor_id: Optional[UUID],
    ) -> InsuranceClaim:
        for field, value in payload.model_dump(exclude_unset=True).items():
            setattr(claim, field, value)
        claim.updated_by_id = actor_id
        self.db.add(claim)
        self.db.flush()
        return self.get_claim(claim.id) or claim

    def add_audit_event(
        self,
        *,
        actor_id: Optional[UUID],
        entity_type: str,
        entity_id: Optional[str],
        action: str,
        patient_id: Optional[UUID] = None,
        claim_id: Optional[UUID] = None,
        policy_id: Optional[UUID] = None,
        details: Optional[dict[str, Any]] = None,
    ) -> InsuranceAuditEvent:
        event = InsuranceAuditEvent(
            actor_id=actor_id,
            entity_type=entity_type,
            entity_id=entity_id,
            action=action,
            patient_id=patient_id,
            claim_id=claim_id,
            policy_id=policy_id,
            details=details,
        )
        self.db.add(event)
        self.db.flush()
        self.db.refresh(event)
        return event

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
    ) -> list[InsuranceAuditEvent]:
        statement = select(InsuranceAuditEvent).options(selectinload(InsuranceAuditEvent.actor))
        if entity_type:
            statement = statement.where(InsuranceAuditEvent.entity_type == entity_type)
        if entity_id:
            statement = statement.where(InsuranceAuditEvent.entity_id == entity_id)
        if patient_id:
            statement = statement.where(InsuranceAuditEvent.patient_id == patient_id)
        if claim_id:
            statement = statement.where(InsuranceAuditEvent.claim_id == claim_id)
        if policy_id:
            statement = statement.where(InsuranceAuditEvent.policy_id == policy_id)
        statement = statement.order_by(InsuranceAuditEvent.created_at.desc()).offset(skip).limit(limit)
        return list(self.db.scalars(statement).all())

    def count_claims(self, status: Optional[str] = None) -> int:
        statement = select(func.count(InsuranceClaim.id))
        if status:
            statement = statement.where(InsuranceClaim.status == status)
        return int(self.db.scalar(statement) or 0)

    def sum_claim_field(self, field_name: str) -> Decimal:
        field = getattr(InsuranceClaim, field_name)
        return self.db.scalar(select(func.coalesce(func.sum(field), Decimal("0.00")))) or Decimal("0.00")

    def count_active_policies(self) -> int:
        return int(
            self.db.scalar(
                select(func.count(PatientInsurancePolicy.id)).where(PatientInsurancePolicy.status == "active")
            )
            or 0
        )

    def count_active_providers(self) -> int:
        return int(
            self.db.scalar(select(func.count(InsuranceProvider.id)).where(InsuranceProvider.is_active.is_(True))) or 0
        )

    def claim_status_breakdown(self) -> list[tuple[str, int]]:
        rows = self.db.execute(select(InsuranceClaim.status, func.count(InsuranceClaim.id)).group_by(InsuranceClaim.status))
        return [(str(status), int(count)) for status, count in rows.all()]
