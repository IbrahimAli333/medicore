from __future__ import annotations

from collections import Counter
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from typing import Any, Optional
from uuid import UUID

from fastapi import HTTPException, Request, status
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.models.enums import Permission, UserRole
from app.models.patient import Patient
from app.models.user import User
from app.modules.ai_assistant.models import AIAssistantSession, AISuggestion
from app.modules.ai_assistant.repository import AIAssistantRepository
from app.modules.ai_assistant.schemas import (
    AINoteDraftRequest,
    AINoteDraftType,
    AIOperationalSummaryRequest,
    AIOperationalSummaryType,
    AISafetyRuleRead,
    AISuggestionDecision,
)
from app.modules.billing.models import BillingInvoice
from app.modules.clinical.repository import ClinicalRepository
from app.modules.emergency.repository import EmergencyRepository
from app.modules.inpatient.models import InpatientBed, InpatientWard
from app.modules.inpatient.occupancy import occupancy_rate
from app.modules.inpatient.repository import InpatientRepository
from app.modules.insurance.models import InsuranceClaim, InsuranceProvider
from app.modules.inventory.models import InventoryItem, InventoryStockLocation, InventoryStockLot
from app.modules.notifications.service import NotificationService
from app.modules.surgery.models import SurgicalCase
from app.modules.surgery.repository import SurgeryRepository
from app.services.access_control import (
    can_access_inpatient_admission,
    can_access_patient,
    can_access_surgical_case,
    deny_access,
    get_access_scope,
    has_permission_in_scope,
)
from app.services.audit import record_audit_log


AI_DRAFT_LABEL = "AI-GENERATED DRAFT - Provider review and manual signature required."
AI_SAFETY_FLAGS = {
    "draft_only": True,
    "provider_review_required": True,
    "no_orders_placed": True,
    "no_autonomous_diagnosis": True,
    "rbac_scope_enforced": True,
    "phi_minimized": True,
}

CLINICAL_AI_ROLES = {UserRole.admin, UserRole.doctor, UserRole.nurse}
REVENUE_AI_ROLES = {UserRole.admin, UserRole.finance_staff, UserRole.billing_officer, UserRole.insurance_officer}


def _value(value: Any) -> Any:
    return value.value if hasattr(value, "value") else value


def _tr(en: str, az: str, ru: str) -> dict[str, str]:
    return {"en": en, "az": az, "ru": ru}


def _json_value(value: Any) -> Any:
    if isinstance(value, UUID):
        return str(value)
    if isinstance(value, Decimal):
        return float(value)
    if isinstance(value, datetime):
        return value.isoformat()
    return value


def _json_dict(values: dict[str, Any]) -> dict[str, Any]:
    return {key: _json_value(value) for key, value in values.items()}


class AIAssistantService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.repository = AIAssistantRepository(db)

    def safety_rules(self) -> list[AISafetyRuleRead]:
        return [
            AISafetyRuleRead(
                key="internal_only",
                label="Internal clinical/operational assistant only",
                description="The assistant is not exposed as a public chatbot or patient portal.",
            ),
            AISafetyRuleRead(
                key="draft_only",
                label="Draft-only clinical text",
                description="AI output is saved as a suggestion and must be reviewed, edited, and manually signed by a provider.",
            ),
            AISafetyRuleRead(
                key="no_automation",
                label="No hidden automation",
                description="The assistant never places orders, signs notes, prescribes treatment, or changes workflow state.",
            ),
            AISafetyRuleRead(
                key="scoped_context",
                label="Scoped context",
                description="The assistant can only use records the requesting user already has permission to access.",
            ),
            AISafetyRuleRead(
                key="audit_trail",
                label="Audited suggestions",
                description="Generated, accepted, and rejected suggestions are captured in AI audit events and the activity feed.",
            ),
        ]

    def _ensure_view(self, current_user: User, request: Optional[Request]) -> None:
        if not has_permission_in_scope(self.db, current_user, Permission.ai_view):
            deny_access(self.db, current_user, request, reason="ai_view_denied", entity_type="ai_assistant")

    def _ensure_use(self, current_user: User, request: Optional[Request]) -> None:
        if not has_permission_in_scope(self.db, current_user, Permission.ai_use):
            deny_access(self.db, current_user, request, reason="ai_use_denied", entity_type="ai_assistant")

    def _ensure_manage(self, current_user: User, request: Optional[Request]) -> None:
        if not has_permission_in_scope(self.db, current_user, Permission.ai_manage):
            deny_access(self.db, current_user, request, reason="ai_manage_denied", entity_type="ai_assistant")

    def _can_manage_ai(self, current_user: User) -> bool:
        return has_permission_in_scope(self.db, current_user, Permission.ai_manage)

    def _ensure_patient_scope(self, patient_id: Optional[UUID], current_user: User, request: Optional[Request]) -> Optional[Patient]:
        if not patient_id:
            return None
        patient = self.db.get(Patient, patient_id)
        if not patient or getattr(patient, "is_deleted", False):
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Patient not found")
        if not can_access_patient(self.db, current_user, patient):
            deny_access(
                self.db,
                current_user,
                request,
                reason="ai_patient_scope_denied",
                entity_type="patient",
                entity_id=patient.id,
            )
        return patient

    def _ensure_operational_permission(
        self,
        summary_type: AIOperationalSummaryType,
        current_user: User,
        request: Optional[Request],
    ) -> None:
        permission_map: dict[AIOperationalSummaryType, Permission] = {
            AIOperationalSummaryType.inventory_shortage_warning: Permission.inventory_view,
            AIOperationalSummaryType.bed_occupancy_summary: Permission.inpatient_view,
            AIOperationalSummaryType.ed_bottleneck_summary: Permission.emergency_view,
            AIOperationalSummaryType.or_scheduling_conflict_summary: Permission.surgery_view,
            AIOperationalSummaryType.critical_alert_summary: Permission.notifications_view,
            AIOperationalSummaryType.billing_denial_trend_summary: Permission.billing_view,
        }
        permission = permission_map[summary_type]
        if not has_permission_in_scope(self.db, current_user, permission):
            deny_access(
                self.db,
                current_user,
                request,
                reason="ai_operational_scope_denied",
                entity_type="ai_operational_summary",
                details={"summary_type": summary_type.value, "permission": permission.value},
            )
        if current_user.role in {UserRole.finance_staff, UserRole.billing_officer, UserRole.insurance_officer}:
            if summary_type != AIOperationalSummaryType.billing_denial_trend_summary:
                deny_access(
                    self.db,
                    current_user,
                    request,
                    reason="ai_finance_summary_restricted",
                    entity_type="ai_operational_summary",
                    details={"summary_type": summary_type.value},
                )

    def _ensure_clinical_draft_permission(
        self,
        payload: AINoteDraftRequest,
        current_user: User,
        request: Optional[Request],
    ) -> Patient:
        if current_user.role not in CLINICAL_AI_ROLES:
            deny_access(
                self.db,
                current_user,
                request,
                reason="ai_clinical_draft_role_denied",
                entity_type="ai_note_draft",
                details={"draft_type": payload.draft_type.value},
            )
        if not has_permission_in_scope(self.db, current_user, Permission.clinical_view):
            deny_access(self.db, current_user, request, reason="ai_clinical_scope_denied", entity_type="ai_note_draft")
        patient = self._ensure_patient_scope(payload.patient_id, current_user, request)
        assert patient is not None
        if payload.admission_id:
            admission = InpatientRepository(self.db).get_admission(payload.admission_id)
            if not admission or admission.patient_id != payload.patient_id:
                raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Admission not found")
            if not can_access_inpatient_admission(self.db, current_user, admission):
                deny_access(
                    self.db,
                    current_user,
                    request,
                    reason="ai_admission_scope_denied",
                    entity_type="inpatient_admission",
                    entity_id=admission.id,
                )
        if payload.surgical_case_id:
            surgical_case = SurgeryRepository(self.db).get_case(payload.surgical_case_id)
            if not surgical_case or surgical_case.patient_id != payload.patient_id:
                raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Surgical case not found")
            if not can_access_surgical_case(self.db, current_user, surgical_case):
                deny_access(
                    self.db,
                    current_user,
                    request,
                    reason="ai_surgery_scope_denied",
                    entity_type="surgical_case",
                    entity_id=surgical_case.id,
                )
        if payload.draft_type == AINoteDraftType.operative_note_draft and not payload.surgical_case_id:
            raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail="Operative note drafts require surgical_case_id")
        return patient

    def _audit(
        self,
        request: Optional[Request],
        *,
        actor_id: Optional[UUID],
        action: str,
        entity_type: str,
        entity_id: Optional[UUID | str],
        module_context: str,
        session_id: Optional[UUID] = None,
        suggestion_id: Optional[UUID] = None,
        patient_id: Optional[UUID] = None,
        details: Optional[dict[str, object]] = None,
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
            action=action,
            module_context=module_context,
            session_id=session_id,
            suggestion_id=suggestion_id,
            patient_id=patient_id,
            details=details,
        )
        self.db.commit()

    def _emit_ai_event(
        self,
        *,
        event_type: str,
        priority: str,
        title: dict[str, str],
        message: dict[str, str],
        suggestion: Optional[AISuggestion],
        actor_id: Optional[UUID],
        category: str = "clinical",
        metadata_json: Optional[dict[str, Any]] = None,
    ) -> None:
        service = NotificationService(self.db)
        patient_id = suggestion.patient_id if suggestion else None
        source_entity_id = suggestion.id if suggestion else None
        service.safe_emit_activity(
            event_type=event_type,
            priority=priority,
            category=category,
            source_module="ai",
            source_entity_type="ai_suggestion" if suggestion else "ai_assistant",
            source_entity_id=source_entity_id,
            title_i18n=title,
            description_i18n=message,
            actor_id=actor_id,
            patient_id=patient_id,
            metadata_json=metadata_json,
        )
        service.safe_emit_notification(
            event_type=event_type,
            priority=priority,
            category=category,
            source_module="ai",
            source_entity_type="ai_suggestion" if suggestion else "ai_assistant",
            source_entity_id=source_entity_id,
            title_i18n=title,
            message_i18n=message,
            patient_id=patient_id,
            target_user_id=actor_id,
            target_roles=[UserRole.admin] if event_type == "ai.operational_alert" else None,
            created_by_id=actor_id,
            metadata_json=metadata_json,
        )

    def _session_scope_payload(self, current_user: User, patient: Optional[Patient], module_context: str) -> dict[str, Any]:
        scope = get_access_scope(self.db, current_user)
        return {
            "module_context": module_context,
            "requesting_user_id": str(current_user.id),
            "role": current_user.role.value,
            "staff_profile_id": str(scope.staff_profile_id) if scope.staff_profile_id else None,
            "department_id": str(scope.department_id) if scope.department_id else None,
            "assigned_modules": sorted(scope.assigned_modules),
            "patient_id": str(patient.id) if patient else None,
            "safety_flags": AI_SAFETY_FLAGS,
        }

    def create_session(
        self,
        payload,
        current_user: User,
        request: Request,
    ) -> AIAssistantSession:
        self._ensure_use(current_user, request)
        patient = self._ensure_patient_scope(payload.patient_id, current_user, request)
        session = AIAssistantSession(
            requesting_user_id=current_user.id,
            patient_id=payload.patient_id,
            module_context=payload.module_context,
            title=payload.title,
            status="active",
            safety_scope_json=self._session_scope_payload(current_user, patient, payload.module_context),
        )
        self.db.add(session)
        self.db.commit()
        self.db.refresh(session)
        self._audit(
            request,
            actor_id=current_user.id,
            action="ai_session_created",
            entity_type="ai_assistant_session",
            entity_id=session.id,
            module_context=session.module_context,
            session_id=session.id,
            patient_id=session.patient_id,
            details={"title": session.title, "safety_flags": AI_SAFETY_FLAGS},
        )
        return self.repository.get_session(session.id) or session

    def _get_scoped_session(self, session_id: UUID, current_user: User, request: Optional[Request]) -> AIAssistantSession:
        session = self.repository.get_session(session_id)
        if not session:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="AI assistant session not found")
        if session.requesting_user_id != current_user.id and not self._can_manage_ai(current_user):
            deny_access(
                self.db,
                current_user,
                request,
                reason="ai_session_owner_denied",
                entity_type="ai_assistant_session",
                entity_id=session.id,
            )
        self._ensure_patient_scope(session.patient_id, current_user, request)
        return session

    def list_sessions(
        self,
        *,
        current_user: User,
        request: Optional[Request],
        skip: int,
        limit: int,
        patient_id: Optional[UUID],
        module_context: Optional[str],
        status_filter: Optional[str],
    ) -> list[AIAssistantSession]:
        self._ensure_view(current_user, request)
        self._ensure_patient_scope(patient_id, current_user, request)
        sessions = self.repository.list_sessions(
            skip=skip,
            limit=limit,
            current_user=current_user,
            manage_all=self._can_manage_ai(current_user),
            patient_id=patient_id,
            module_context=module_context,
            status_filter=status_filter,
        )
        return [session for session in sessions if self._session_patient_visible(session, current_user)]

    def get_session(self, session_id: UUID, current_user: User, request: Request) -> AIAssistantSession:
        self._ensure_view(current_user, request)
        return self._get_scoped_session(session_id, current_user, request)

    def add_message(self, session_id: UUID, payload, current_user: User, request: Request):
        self._ensure_use(current_user, request)
        session = self._get_scoped_session(session_id, current_user, request)
        message = self.repository.add_message(
            session_id=session.id,
            sender="user",
            content=payload.content,
            is_ai_generated=False,
            metadata_json=payload.metadata_json,
        )
        session.updated_at = datetime.now(timezone.utc)
        self.db.add(session)
        self.db.commit()
        self.db.refresh(message)
        self._audit(
            request,
            actor_id=current_user.id,
            action="ai_message_created",
            entity_type="ai_assistant_message",
            entity_id=message.id,
            module_context=session.module_context,
            session_id=session.id,
            patient_id=session.patient_id,
            details={"sender": "user"},
        )
        return message

    def list_suggestions(
        self,
        *,
        current_user: User,
        request: Optional[Request],
        skip: int,
        limit: int,
        patient_id: Optional[UUID],
        module_context: Optional[str],
        suggestion_type: Optional[str],
        status_filter: Optional[str],
    ) -> list[AISuggestion]:
        self._ensure_view(current_user, request)
        self._ensure_patient_scope(patient_id, current_user, request)
        suggestions = self.repository.list_suggestions(
            skip=skip,
            limit=limit,
            current_user=current_user,
            manage_all=self._can_manage_ai(current_user),
            patient_id=patient_id,
            module_context=module_context,
            suggestion_type=suggestion_type,
            status_filter=status_filter,
        )
        return [suggestion for suggestion in suggestions if self._suggestion_patient_visible(suggestion, current_user)]

    def _session_patient_visible(self, session: AIAssistantSession, current_user: User) -> bool:
        if not session.patient_id:
            return True
        patient = session.patient or self.db.get(Patient, session.patient_id)
        return bool(patient and can_access_patient(self.db, current_user, patient))

    def _suggestion_patient_visible(self, suggestion: AISuggestion, current_user: User) -> bool:
        if not suggestion.patient_id:
            return True
        patient = suggestion.patient or self.db.get(Patient, suggestion.patient_id)
        return bool(patient and can_access_patient(self.db, current_user, patient))

    def _get_scoped_suggestion(self, suggestion_id: UUID, current_user: User, request: Optional[Request]) -> AISuggestion:
        suggestion = self.repository.get_suggestion(suggestion_id)
        if not suggestion:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="AI suggestion not found")
        if suggestion.requesting_user_id != current_user.id and not self._can_manage_ai(current_user):
            deny_access(
                self.db,
                current_user,
                request,
                reason="ai_suggestion_owner_denied",
                entity_type="ai_suggestion",
                entity_id=suggestion.id,
            )
        if not self._suggestion_patient_visible(suggestion, current_user):
            deny_access(
                self.db,
                current_user,
                request,
                reason="ai_suggestion_patient_denied",
                entity_type="ai_suggestion",
                entity_id=suggestion.id,
            )
        return suggestion

    def generate_note_draft(
        self,
        payload: AINoteDraftRequest,
        current_user: User,
        request: Request,
    ) -> AISuggestion:
        self._ensure_use(current_user, request)
        patient = self._ensure_clinical_draft_permission(payload, current_user, request)
        session = self._session_for_generation(
            session_id=payload.session_id,
            current_user=current_user,
            request=request,
            patient=patient,
            module_context=payload.module_context,
            title=f"{payload.draft_type.value.replace('_', ' ').title()} - {patient.medical_record_number}",
        )
        context = self._clinical_context(payload, patient, current_user)
        title, content = self._compose_note_draft(payload, patient, context)
        suggestion = self._create_suggestion(
            session=session,
            current_user=current_user,
            patient_id=patient.id,
            module_context=payload.module_context,
            suggestion_type=payload.draft_type.value,
            title=title,
            content=content,
            source_context=context,
        )
        self._emit_ai_event(
            event_type="ai.draft_generated",
            priority="info",
            title=_tr("AI draft generated", "AI qaralama yaradıldı", "AI-черновик создан"),
            message=_tr(
                f"{title} is ready for manual review.",
                f"{title} əl ilə yoxlama üçün hazırdır.",
                f"{title} готов к ручной проверке.",
            ),
            suggestion=suggestion,
            actor_id=current_user.id,
            metadata_json={"suggestion_type": suggestion.suggestion_type},
        )
        self._audit(
            request,
            actor_id=current_user.id,
            action="ai_draft_generated",
            entity_type="ai_suggestion",
            entity_id=suggestion.id,
            module_context=suggestion.module_context,
            session_id=session.id,
            suggestion_id=suggestion.id,
            patient_id=suggestion.patient_id,
            details={"suggestion_type": suggestion.suggestion_type, "safety_flags": AI_SAFETY_FLAGS},
        )
        return self.repository.get_suggestion(suggestion.id) or suggestion

    def generate_operational_summary(
        self,
        payload: AIOperationalSummaryRequest,
        current_user: User,
        request: Request,
    ) -> AISuggestion:
        self._ensure_use(current_user, request)
        self._ensure_operational_permission(payload.summary_type, current_user, request)
        module_context = payload.module_context or self._module_context_for_summary(payload.summary_type)
        session = self._session_for_generation(
            session_id=payload.session_id,
            current_user=current_user,
            request=request,
            patient=None,
            module_context=module_context,
            title=f"{payload.summary_type.value.replace('_', ' ').title()}",
        )
        title, content, context = self._compose_operational_summary(payload, current_user, request)
        suggestion = self._create_suggestion(
            session=session,
            current_user=current_user,
            patient_id=None,
            module_context=module_context,
            suggestion_type=payload.summary_type.value,
            title=title,
            content=content,
            source_context=context,
        )
        self._emit_ai_event(
            event_type="ai.operational_alert",
            priority="warning" if context.get("priority") in {"warning", "critical"} else "info",
            category="operational",
            title=_tr("AI operational summary", "AI əməliyyat xülasəsi", "Операционная сводка AI"),
            message=_tr(
                f"{title} is ready for review.",
                f"{title} yoxlama üçün hazırdır.",
                f"{title} готова к проверке.",
            ),
            suggestion=suggestion,
            actor_id=current_user.id,
            metadata_json={"summary_type": suggestion.suggestion_type},
        )
        self._audit(
            request,
            actor_id=current_user.id,
            action="ai_operational_summary_generated",
            entity_type="ai_suggestion",
            entity_id=suggestion.id,
            module_context=suggestion.module_context,
            session_id=session.id,
            suggestion_id=suggestion.id,
            details={"suggestion_type": suggestion.suggestion_type, "safety_flags": AI_SAFETY_FLAGS},
        )
        return self.repository.get_suggestion(suggestion.id) or suggestion

    def _session_for_generation(
        self,
        *,
        session_id: Optional[UUID],
        current_user: User,
        request: Request,
        patient: Optional[Patient],
        module_context: str,
        title: str,
    ) -> AIAssistantSession:
        if session_id:
            return self._get_scoped_session(session_id, current_user, request)
        session = AIAssistantSession(
            requesting_user_id=current_user.id,
            patient_id=patient.id if patient else None,
            module_context=module_context,
            title=title[:255],
            status="active",
            safety_scope_json=self._session_scope_payload(current_user, patient, module_context),
        )
        self.db.add(session)
        self.db.flush()
        return session

    def _create_suggestion(
        self,
        *,
        session: AIAssistantSession,
        current_user: User,
        patient_id: Optional[UUID],
        module_context: str,
        suggestion_type: str,
        title: str,
        content: str,
        source_context: dict[str, Any],
    ) -> AISuggestion:
        message = self.repository.add_message(
            session_id=session.id,
            sender="assistant",
            content=content,
            is_ai_generated=True,
            metadata_json={"suggestion_type": suggestion_type, "ai_generated": True, "safety_flags": AI_SAFETY_FLAGS},
        )
        suggestion = AISuggestion(
            session_id=session.id,
            message_id=message.id,
            requesting_user_id=current_user.id,
            patient_id=patient_id,
            module_context=module_context,
            suggestion_type=suggestion_type,
            title=title,
            content=content,
            status="pending",
            safety_flags_json=AI_SAFETY_FLAGS,
            source_context_json=source_context,
        )
        session.updated_at = datetime.now(timezone.utc)
        self.db.add_all([session, suggestion])
        self.db.commit()
        self.db.refresh(suggestion)
        return suggestion

    def _clinical_context(self, payload: AINoteDraftRequest, patient: Patient, current_user: User) -> dict[str, Any]:
        clinical = ClinicalRepository(self.db)
        notes = clinical.list_notes(skip=0, limit=5, current_user=current_user, patient_id=patient.id)
        orders = clinical.list_orders(skip=0, limit=5, current_user=current_user, patient_id=patient.id, active_only=True)
        context: dict[str, Any] = {
            "patient": {
                "id": str(patient.id),
                "mrn": patient.medical_record_number,
                "name": f"{patient.first_name} {patient.last_name}",
                "allergies": patient.allergies,
            },
            "recent_notes": [
                {
                    "id": str(note.id),
                    "title": note.title,
                    "note_type": note.note_type,
                    "status": note.status,
                    "created_at": note.created_at.isoformat(),
                }
                for note in notes
            ],
            "active_orders": [
                {
                    "id": str(order.id),
                    "title": order.title,
                    "order_type": order.order_type,
                    "status": order.status,
                    "priority": order.priority,
                }
                for order in orders
            ],
            "prompt_supplied": bool(payload.prompt),
            "prompt": payload.prompt,
        }
        if payload.surgical_case_id:
            surgical_case = SurgeryRepository(self.db).get_case(payload.surgical_case_id)
            if surgical_case:
                context["surgical_case"] = {
                    "id": str(surgical_case.id),
                    "case_number": surgical_case.case_number,
                    "procedure_type": surgical_case.procedure_type,
                    "specialty": surgical_case.surgical_specialty,
                    "status": surgical_case.status,
                    "diagnosis": surgical_case.diagnosis,
                    "procedure_summary": surgical_case.procedure_summary,
                    "complications": len(surgical_case.complications or []),
                }
        if payload.admission_id:
            admission = InpatientRepository(self.db).get_admission(payload.admission_id)
            if admission:
                context["admission"] = {
                    "id": str(admission.id),
                    "admission_number": admission.admission_number,
                    "status": admission.status,
                    "reason": admission.admission_reason,
                    "is_icu": admission.is_icu,
                    "isolation_required": admission.isolation_required,
                }
        return context

    def _compose_note_draft(
        self,
        payload: AINoteDraftRequest,
        patient: Patient,
        context: dict[str, Any],
    ) -> tuple[str, str]:
        patient_line = f"{patient.first_name} {patient.last_name} (MRN {patient.medical_record_number})"
        allergies = patient.allergies or "not documented in available context"
        active_orders = context.get("active_orders", [])
        recent_notes = context.get("recent_notes", [])
        prompt = payload.prompt or "No additional prompt supplied."
        if payload.draft_type == AINoteDraftType.soap_note_draft:
            title = "SOAP note drafting assistance"
            body = (
                f"{AI_DRAFT_LABEL}\n\n"
                f"Patient: {patient_line}\n"
                f"Allergies in accessible chart: {allergies}\n\n"
                "Subjective:\n"
                f"- Draft prompt/context: {prompt}\n"
                "- Confirm chief complaint, symptom chronology, medication history, and patient-reported concerns before signing.\n\n"
                "Objective:\n"
                "- Review current vitals, exam findings, lab results, imaging reports, and medication administration record manually.\n"
                f"- Accessible active orders referenced: {len(active_orders)}.\n\n"
                "Assessment:\n"
                "- No autonomous diagnosis generated. Provider must document clinical assessment based on direct review.\n\n"
                "Plan:\n"
                "- Enter orders manually only if clinically indicated.\n"
                "- Reconcile medications, allergies, pending studies, follow-up, and disposition before signature."
            )
        elif payload.draft_type == AINoteDraftType.discharge_summary_draft:
            title = "Discharge summary drafting assistance"
            body = (
                f"{AI_DRAFT_LABEL}\n\n"
                f"Patient: {patient_line}\n"
                f"Accessible recent notes reviewed: {len(recent_notes)}\n\n"
                "Hospital Course Draft:\n"
                f"- {prompt}\n"
                "- Verify diagnoses, procedures, complications, pending tests, and consultant recommendations manually.\n\n"
                "Discharge Instructions Draft:\n"
                "- Medication list, follow-up appointments, return precautions, and patient education require provider review.\n"
                "- This draft does not discharge the patient or place follow-up orders."
            )
        elif payload.draft_type == AINoteDraftType.operative_note_draft:
            case = context.get("surgical_case") or {}
            title = "Operative note drafting assistance"
            body = (
                f"{AI_DRAFT_LABEL}\n\n"
                f"Patient: {patient_line}\n"
                f"Case: {case.get('case_number', '-')}, {case.get('procedure_type', '-')}\n"
                f"Specialty: {case.get('specialty', '-')}\n\n"
                "Procedure Summary Draft:\n"
                f"- {case.get('procedure_summary') or prompt}\n\n"
                "Intra-op Documentation Reminders:\n"
                "- Confirm procedure start/end, wound class, specimens, implants/devices, estimated blood loss, complications, counts, and anesthesia events.\n"
                "- This draft is not an operative note until edited and signed manually."
            )
        elif payload.draft_type == AINoteDraftType.progress_note_summary:
            title = "Progress note summarization assistance"
            note_titles = ", ".join(note["title"] for note in recent_notes[:3]) or "No recent accessible notes"
            body = (
                f"{AI_DRAFT_LABEL}\n\n"
                f"Patient: {patient_line}\n"
                f"Recent accessible notes: {note_titles}\n\n"
                "Progress Summary Draft:\n"
                f"- {prompt}\n"
                f"- Active orders requiring review: {len(active_orders)}.\n"
                "- Provider must confirm interval events, exam, results, assessment, and plan."
            )
        elif payload.draft_type == AINoteDraftType.nursing_handoff_summary:
            title = "Nursing handoff summarization assistance"
            body = (
                f"{AI_DRAFT_LABEL}\n\n"
                f"Patient: {patient_line}\n"
                f"Allergies: {allergies}\n\n"
                "Handoff Draft:\n"
                f"- Situation: {prompt}\n"
                f"- Background: {len(recent_notes)} recent accessible notes and {len(active_orders)} active orders were referenced.\n"
                "- Assessment: Nursing assessment must be entered by the nurse after bedside review.\n"
                "- Recommendations: Verify meds, lines/tubes, fall/isolation risk, pending labs/imaging, and escalation criteria."
            )
        else:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail=f"Unsupported note draft type: {payload.draft_type}",
            )
        return title, body

    def _module_context_for_summary(self, summary_type: AIOperationalSummaryType) -> str:
        return {
            AIOperationalSummaryType.inventory_shortage_warning: "inventory",
            AIOperationalSummaryType.bed_occupancy_summary: "inpatient",
            AIOperationalSummaryType.ed_bottleneck_summary: "emergency",
            AIOperationalSummaryType.or_scheduling_conflict_summary: "surgery",
            AIOperationalSummaryType.critical_alert_summary: "notifications",
            AIOperationalSummaryType.billing_denial_trend_summary: "billing",
        }[summary_type]

    def _compose_operational_summary(
        self,
        payload: AIOperationalSummaryRequest,
        current_user: User,
        request: Request,
    ) -> tuple[str, str, dict[str, Any]]:
        if payload.summary_type == AIOperationalSummaryType.inventory_shortage_warning:
            return self._inventory_shortage_summary(payload, current_user, request)
        if payload.summary_type == AIOperationalSummaryType.bed_occupancy_summary:
            return self._bed_occupancy_summary(payload, current_user, request)
        if payload.summary_type == AIOperationalSummaryType.ed_bottleneck_summary:
            return self._ed_bottleneck_summary(payload, current_user)
        if payload.summary_type == AIOperationalSummaryType.or_scheduling_conflict_summary:
            return self._or_scheduling_summary(payload, current_user)
        if payload.summary_type == AIOperationalSummaryType.critical_alert_summary:
            return self._critical_alert_summary(current_user)
        return self._billing_denial_summary()

    def _inventory_shortage_summary(
        self,
        payload: AIOperationalSummaryRequest,
        current_user: User,
        request: Request,
    ) -> tuple[str, str, dict[str, Any]]:
        available = func.coalesce(func.sum(InventoryStockLot.quantity_on_hand - InventoryStockLot.quantity_reserved), 0)
        statement = (
            select(InventoryItem, available.label("available_quantity"))
            .outerjoin(InventoryStockLot, InventoryStockLot.item_id == InventoryItem.id)
            .outerjoin(InventoryStockLocation, InventoryStockLocation.id == InventoryStockLot.location_id)
            .where(InventoryItem.is_active.is_(True), InventoryItem.low_stock_threshold > 0)
            .group_by(InventoryItem.id)
            .having(available <= InventoryItem.low_stock_threshold)
            .order_by(available.asc(), InventoryItem.name.asc())
            .limit(10)
        )
        scope = get_access_scope(self.db, current_user)
        if current_user.role in {UserRole.admin, UserRole.inventory_manager}:
            if payload.department_id:
                statement = statement.where(
                    or_(
                        InventoryStockLot.department_id == payload.department_id,
                        InventoryStockLocation.department_id == payload.department_id,
                    )
                )
        else:
            scope_conditions = []
            if current_user.role == UserRole.pharmacist:
                scope_conditions.append(
                    or_(
                        InventoryStockLocation.care_setting == "pharmacy",
                        InventoryStockLocation.location_type == "pharmacy",
                    )
                )
            if scope.department_id:
                scope_conditions.append(
                    or_(
                        InventoryStockLot.department_id == scope.department_id,
                        InventoryStockLocation.department_id == scope.department_id,
                    )
                )
            if not scope_conditions:
                deny_access(self.db, current_user, request, reason="ai_inventory_scope_denied", entity_type="inventory_stock_lot")
            if payload.department_id:
                if scope.department_id and payload.department_id != scope.department_id:
                    deny_access(
                        self.db,
                        current_user,
                        request,
                        reason="ai_inventory_department_scope_denied",
                        entity_type="inventory_stock_lot",
                    )
                statement = statement.where(
                    or_(
                        InventoryStockLot.department_id == payload.department_id,
                        InventoryStockLocation.department_id == payload.department_id,
                    )
                )
            statement = statement.where(or_(*scope_conditions))
        rows = self.db.execute(statement).all()
        items = [
            {
                "item_id": str(item.id),
                "item": item.name,
                "item_code": item.item_code,
                "available_quantity": float(quantity or 0),
                "threshold": float(item.low_stock_threshold),
                "reorder_quantity": float(item.reorder_quantity),
            }
            for item, quantity in rows
        ]
        title = "Inventory shortage warning"
        priority = "warning" if items else "info"
        lines = [f"{AI_DRAFT_LABEL}", "", "Inventory shortage summary:"]
        if not items:
            lines.append("- No active low-stock items were found in the accessible inventory scope.")
        else:
            for item in items:
                lines.append(
                    f"- {item['item']} ({item['item_code']}): {item['available_quantity']} available, threshold {item['threshold']}, reorder {item['reorder_quantity']}."
                )
            lines.append("- Review transfer or purchase order workflows manually; no stock movement was created.")
        context = {"items": items, "priority": priority, "department_id": str(payload.department_id) if payload.department_id else None}
        return title, "\n".join(lines), context

    def _bed_occupancy_summary(
        self,
        payload: AIOperationalSummaryRequest,
        current_user: User,
        request: Request,
    ) -> tuple[str, str, dict[str, Any]]:
        scope = get_access_scope(self.db, current_user)
        department_id = payload.department_id or scope.department_id
        if payload.department_id and current_user.role not in {UserRole.admin, UserRole.receptionist} and scope.department_id and payload.department_id != scope.department_id:
            deny_access(self.db, current_user, request, reason="ai_bed_department_scope_denied", entity_type="inpatient_bed")
        statement = select(InpatientBed.status, func.count(InpatientBed.id)).join(InpatientWard)
        if department_id:
            statement = statement.where(InpatientWard.department_id == department_id)
        rows = self.db.execute(statement.group_by(InpatientBed.status)).all()
        counts = {status_value: count for status_value, count in rows}
        total = sum(counts.values())
        out_of_service = counts.get("maintenance", 0) + counts.get("out_of_service", 0)
        occupancy = occupancy_rate(
            occupied_beds=counts.get("occupied", 0),
            total_beds=total,
            out_of_service_beds=out_of_service,
        )
        title = "Bed occupancy summary"
        priority = "critical" if occupancy >= 95 else "warning" if occupancy >= 85 else "info"
        content = (
            f"{AI_DRAFT_LABEL}\n\n"
            "Bed occupancy summary:\n"
            f"- Total beds: {total}\n"
            f"- Occupied beds: {counts.get('occupied', 0)}\n"
            f"- Available beds: {counts.get('available', 0)}\n"
            f"- Cleaning/maintenance/out of service: {counts.get('cleaning', 0) + out_of_service}\n"
            f"- Occupancy: {occupancy}%\n"
            "- This is a summary only; no bed assignments or transfers were created."
        )
        return title, content, {"counts": counts, "total": total, "occupancy": occupancy, "priority": priority}

    def _ed_bottleneck_summary(
        self,
        payload: AIOperationalSummaryRequest,
        current_user: User,
    ) -> tuple[str, str, dict[str, Any]]:
        encounters = EmergencyRepository(self.db).active_encounters(current_user=current_user, department_id=payload.department_id)
        queue_counts = Counter(getattr(encounter, "queue_name", None) or encounter.status for encounter in encounters)
        critical = [encounter for encounter in encounters if encounter.acuity_score in {1, 2} or encounter.trauma_flag or encounter.sepsis_flag or encounter.stroke_flag]
        delayed = [
            encounter
            for encounter in encounters
            if getattr(encounter, "timer_summary", None) and getattr(encounter.timer_summary, "breached_thresholds", [])
        ]
        title = "ED bottleneck summary"
        priority = "critical" if critical and delayed else "warning" if delayed else "info"
        lines = [
            AI_DRAFT_LABEL,
            "",
            "ED bottleneck summary:",
            f"- Active ED encounters in scope: {len(encounters)}",
            f"- Critical patients: {len(critical)}",
            f"- Encounters with timer threshold breaches: {len(delayed)}",
            f"- Queue distribution: {dict(queue_counts)}",
            "- Escalations and assignments must be handled in the ED workflow; no queue state was changed.",
        ]
        return title, "\n".join(lines), {"active": len(encounters), "critical": len(critical), "delayed": len(delayed), "queues": dict(queue_counts), "priority": priority}

    def _or_scheduling_summary(
        self,
        payload: AIOperationalSummaryRequest,
        current_user: User,
    ) -> tuple[str, str, dict[str, Any]]:
        repo = SurgeryRepository(self.db)
        cases = repo.active_cases(current_user=current_user, department_id=payload.department_id)
        delayed = [case for case in cases if getattr(case, "timer_summary", None) and "or_delay" in case.timer_summary.breached_thresholds]
        blocked = [case for case in cases if case.pre_op_status in {"incomplete", "blocked"}]
        emergency = [case for case in cases if case.case_type == "emergency" or case.priority in {"emergent", "stat"}]
        title = "OR scheduling conflict summary"
        priority = "critical" if delayed and emergency else "warning" if delayed or blocked else "info"
        lines = [
            AI_DRAFT_LABEL,
            "",
            "OR scheduling conflict summary:",
            f"- Active surgical cases in scope: {len(cases)}",
            f"- Delayed cases: {len(delayed)}",
            f"- Pre-op incomplete/blocked: {len(blocked)}",
            f"- Emergency/stat cases awaiting flow: {len(emergency)}",
            "- Scheduling conflicts remain prevented by the OR scheduler; this summary did not reschedule any case.",
        ]
        return title, "\n".join(lines), {"active": len(cases), "delayed": len(delayed), "blocked": len(blocked), "emergency": len(emergency), "priority": priority}

    def _critical_alert_summary(self, current_user: User) -> tuple[str, str, dict[str, Any]]:
        notifications = NotificationService(self.db).list_notifications(
            current_user=current_user,
            skip=0,
            limit=25,
            read=False,
            priority="critical",
            source_module=None,
            patient_id=None,
            include_dismissed=False,
            include_archived=False,
        )
        modules = Counter(notification.source_module or "unknown" for notification in notifications)
        title = "Unread critical alert summary"
        priority = "critical" if notifications else "info"
        lines = [
            AI_DRAFT_LABEL,
            "",
            "Unread critical alert summary:",
            f"- Critical unread alerts visible to this user: {len(notifications)}",
            f"- Module distribution: {dict(modules)}",
            "- Acknowledge and act on alerts in the notifications workspace; no alerts were marked read.",
        ]
        return title, "\n".join(lines), {"count": len(notifications), "modules": dict(modules), "priority": priority}

    def _billing_denial_summary(self) -> tuple[str, str, dict[str, Any]]:
        since = datetime.now(timezone.utc) - timedelta(days=30)
        rows = self.db.execute(
            select(InsuranceProvider.name, func.count(InsuranceClaim.id))
            .join(InsuranceProvider, InsuranceProvider.id == InsuranceClaim.provider_id)
            .where(
                InsuranceClaim.created_at >= since,
                or_(InsuranceClaim.status == "denied", InsuranceClaim.denial_reason.is_not(None)),
            )
            .group_by(InsuranceProvider.name)
            .order_by(func.count(InsuranceClaim.id).desc())
            .limit(10)
        ).all()
        total_denials = sum(count for _, count in rows)
        invoice_denials = self.db.scalar(select(func.count(BillingInvoice.id)).where(BillingInvoice.status.in_(["denied", "rejected"]))) or 0
        title = "Billing denial trend summary"
        priority = "warning" if total_denials or invoice_denials else "info"
        lines = [
            AI_DRAFT_LABEL,
            "",
            "Billing denial trend summary:",
            f"- Insurance claim denials in the last 30 days: {total_denials}",
            f"- Denied/rejected invoices currently visible in billing ledger: {invoice_denials}",
        ]
        if rows:
            lines.append("- Top payer denial counts:")
            for provider, count in rows:
                lines.append(f"  - {provider}: {count}")
        else:
            lines.append("- No payer denial concentration found in the last 30 days.")
        lines.append("- This summary does not rebill, resubmit, or alter any claim.")
        context = {"claim_denials_30d": total_denials, "invoice_denials": invoice_denials, "by_provider": [{"provider": provider, "count": count} for provider, count in rows], "priority": priority}
        return title, "\n".join(lines), context

    def accept_suggestion(
        self,
        suggestion_id: UUID,
        payload: AISuggestionDecision,
        current_user: User,
        request: Request,
    ) -> AISuggestion:
        self._ensure_use(current_user, request)
        suggestion = self._get_scoped_suggestion(suggestion_id, current_user, request)
        if suggestion.status != "pending":
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Suggestion is already decided")
        now = datetime.now(timezone.utc)
        suggestion.status = "accepted"
        suggestion.accepted_by_id = current_user.id
        suggestion.accepted_at = now
        suggestion.review_note = payload.review_note
        self.db.add(suggestion)
        self.db.commit()
        self.db.refresh(suggestion)
        self._emit_ai_event(
            event_type="ai.suggestion_accepted",
            priority="info",
            title=_tr("AI suggestion accepted", "AI təklifi qəbul edildi", "AI-предложение принято"),
            message=_tr(
                f"{suggestion.title} was accepted for manual use.",
                f"{suggestion.title} əl ilə istifadə üçün qəbul edildi.",
                f"{suggestion.title} принято для ручного использования.",
            ),
            suggestion=suggestion,
            actor_id=current_user.id,
            metadata_json={"suggestion_type": suggestion.suggestion_type},
        )
        self._audit(
            request,
            actor_id=current_user.id,
            action="ai_suggestion_accepted",
            entity_type="ai_suggestion",
            entity_id=suggestion.id,
            module_context=suggestion.module_context,
            session_id=suggestion.session_id,
            suggestion_id=suggestion.id,
            patient_id=suggestion.patient_id,
            details={"review_note": payload.review_note, "no_downstream_action": True},
        )
        return self.repository.get_suggestion(suggestion.id) or suggestion

    def reject_suggestion(
        self,
        suggestion_id: UUID,
        payload: AISuggestionDecision,
        current_user: User,
        request: Request,
    ) -> AISuggestion:
        self._ensure_use(current_user, request)
        suggestion = self._get_scoped_suggestion(suggestion_id, current_user, request)
        if suggestion.status != "pending":
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Suggestion is already decided")
        now = datetime.now(timezone.utc)
        suggestion.status = "rejected"
        suggestion.rejected_by_id = current_user.id
        suggestion.rejected_at = now
        suggestion.review_note = payload.review_note
        self.db.add(suggestion)
        self.db.commit()
        self.db.refresh(suggestion)
        self._emit_ai_event(
            event_type="ai.suggestion_rejected",
            priority="info",
            title=_tr("AI suggestion rejected", "AI təklifi rədd edildi", "AI-предложение отклонено"),
            message=_tr(
                f"{suggestion.title} was rejected.",
                f"{suggestion.title} rədd edildi.",
                f"{suggestion.title} отклонено.",
            ),
            suggestion=suggestion,
            actor_id=current_user.id,
            metadata_json={"suggestion_type": suggestion.suggestion_type},
        )
        self._audit(
            request,
            actor_id=current_user.id,
            action="ai_suggestion_rejected",
            entity_type="ai_suggestion",
            entity_id=suggestion.id,
            module_context=suggestion.module_context,
            session_id=suggestion.session_id,
            suggestion_id=suggestion.id,
            patient_id=suggestion.patient_id,
            details={"review_note": payload.review_note},
        )
        return self.repository.get_suggestion(suggestion.id) or suggestion

    def list_audit_events(
        self,
        *,
        current_user: User,
        request: Request,
        skip: int,
        limit: int,
        patient_id: Optional[UUID],
        module_context: Optional[str],
        action: Optional[str],
        created_from: Optional[datetime],
        created_to: Optional[datetime],
    ):
        self._ensure_manage(current_user, request)
        return self.repository.list_audit_events(
            skip=skip,
            limit=limit,
            patient_id=patient_id,
            module_context=module_context,
            action=action,
            created_from=created_from,
            created_to=created_to,
        )
