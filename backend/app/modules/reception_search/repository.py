from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta, timezone
from typing import Optional
from uuid import UUID

from sqlalchemy import Select, func, or_, select
from sqlalchemy.orm import Session, selectinload

from app.models.patient import Patient
from app.models.user import User
from app.modules.billing.models import BillingInvoice
from app.modules.inpatient.models import InpatientAdmission
from app.modules.insurance.models import (
    InsuranceAuthorization,
    InsuranceClaim,
    PatientInsurancePolicy,
)
from app.modules.reception_search.schemas import (
    ReceptionBillingSummary,
    ReceptionInsuranceSummary,
    ReceptionRecordKind,
    ReceptionSearchRow,
)
from app.modules.visits.models import Visit
from app.services.access_control import (
    filter_inpatient_admission_statement,
    filter_patient_statement,
    filter_visit_statement,
)


@dataclass(frozen=True)
class ReceptionSearchFilters:
    hospital_id: UUID
    current_user: User
    include_billing: bool = False
    include_insurance: bool = False
    q: Optional[str] = None
    date_from: Optional[date] = None
    date_to: Optional[date] = None
    patient_id: Optional[UUID] = None
    department_id: Optional[UUID] = None
    doctor_id: Optional[UUID] = None
    care_setting: Optional[str] = None
    visit_type: Optional[str] = None
    visit_status: Optional[str] = None
    admission_status: Optional[str] = None
    invoice_status: Optional[str] = None
    has_balance: Optional[bool] = None
    insured: Optional[bool] = None


class ReceptionSearchRepository:
    """Read-only fan-out search across existing target tables.

    Patient, visit, and inpatient queries reuse the existing scoped-access
    predicates. Billing and insurance data is only queried when the caller has
    those module permissions; no audit or workflow side effects happen here.
    """

    def __init__(self, db: Session) -> None:
        self.db = db

    def search(
        self,
        *,
        filters: ReceptionSearchFilters,
        skip: int,
        limit: int,
    ) -> tuple[list[ReceptionSearchRow], int]:
        fetch_limit = skip + limit
        source_rows: list[ReceptionSearchRow] = []
        total = 0

        for statement, mapper in self._source_queries(filters):
            total += self._count(statement)
            rows = list(self.db.scalars(statement.limit(fetch_limit)).unique().all())
            source_rows.extend(mapper(row) for row in rows)

        source_rows.sort(key=lambda row: (row.entry_date, row.record_kind.value, str(row.record_id)), reverse=True)
        page_rows = source_rows[skip : skip + limit]
        self._attach_summaries(page_rows, filters)
        return page_rows, total

    def _source_queries(
        self,
        filters: ReceptionSearchFilters,
    ) -> Iterable[tuple[Select, object]]:
        if self._include_patient_records(filters):
            yield self._patient_statement(filters), self._patient_row
        if self._include_visit_records(filters):
            yield self._visit_statement(filters), self._visit_row
        if self._include_admission_records(filters):
            yield self._admission_statement(filters), self._admission_row
        if filters.include_billing and self._include_invoice_records(filters):
            yield self._invoice_statement(filters), self._invoice_row

    def _include_patient_records(self, filters: ReceptionSearchFilters) -> bool:
        return not any(
            (
                filters.department_id,
                filters.doctor_id,
                filters.care_setting,
                filters.visit_type,
                filters.visit_status,
                filters.admission_status,
                filters.invoice_status,
                filters.has_balance is not None,
            )
        )

    def _include_visit_records(self, filters: ReceptionSearchFilters) -> bool:
        return not any((filters.admission_status, filters.invoice_status, filters.has_balance is not None))

    def _include_admission_records(self, filters: ReceptionSearchFilters) -> bool:
        if filters.visit_status or filters.visit_type or filters.invoice_status or filters.has_balance is not None:
            return False
        if filters.care_setting and filters.care_setting not in {"stasionar", "icu", "ward"}:
            return False
        return True

    def _include_invoice_records(self, filters: ReceptionSearchFilters) -> bool:
        return filters.admission_status is None

    def _base_patient_filters(
        self,
        statement: Select,
        filters: ReceptionSearchFilters,
        *,
        include_q: bool = True,
    ) -> Select:
        statement = statement.where(Patient.hospital_id == filters.hospital_id)
        statement = statement.where(Patient.is_deleted.is_(False))
        if filters.patient_id:
            statement = statement.where(Patient.id == filters.patient_id)
        if include_q and filters.q:
            search = f"%{filters.q.strip()}%"
            statement = statement.where(
                or_(
                    Patient.medical_record_number.ilike(search),
                    Patient.first_name.ilike(search),
                    Patient.middle_name.ilike(search),
                    Patient.last_name.ilike(search),
                    Patient.phone.ilike(search),
                    Patient.email.ilike(search),
                )
            )
        if filters.insured is not None:
            statement = statement.where(self._insured_predicate(filters))
        return statement

    def _insured_predicate(self, filters: ReceptionSearchFilters):
        legacy_insured = or_(
            Patient.insurance_provider_id.is_not(None),
            Patient.insurance_provider_name.is_not(None),
            Patient.insurance_policy_number.is_not(None),
        )
        if not filters.include_insurance:
            return legacy_insured if filters.insured else ~legacy_insured

        policy_exists = (
            select(PatientInsurancePolicy.id)
            .where(
                PatientInsurancePolicy.hospital_id == filters.hospital_id,
                PatientInsurancePolicy.patient_id == Patient.id,
                PatientInsurancePolicy.status == "active",
            )
            .exists()
        )
        insured = or_(legacy_insured, policy_exists)
        return insured if filters.insured else ~insured

    @staticmethod
    def _date_bounds(filters: ReceptionSearchFilters) -> tuple[Optional[datetime], Optional[datetime]]:
        start = datetime.combine(filters.date_from, time.min, tzinfo=timezone.utc) if filters.date_from else None
        end = (
            datetime.combine(filters.date_to + timedelta(days=1), time.min, tzinfo=timezone.utc)
            if filters.date_to
            else None
        )
        return start, end

    def _apply_datetime_range(self, statement: Select, column, filters: ReceptionSearchFilters) -> Select:
        start, end = self._date_bounds(filters)
        if start is not None:
            statement = statement.where(column >= start)
        if end is not None:
            statement = statement.where(column < end)
        return statement

    def _count(self, statement: Select) -> int:
        subquery = statement.order_by(None).subquery()
        return int(self.db.scalar(select(func.count()).select_from(subquery)) or 0)

    def _patient_statement(self, filters: ReceptionSearchFilters) -> Select:
        statement = self._base_patient_filters(select(Patient), filters)
        statement = self._apply_datetime_range(statement, Patient.created_at, filters)
        statement = filter_patient_statement(statement, self.db, filters.current_user)
        return statement.order_by(Patient.created_at.desc(), Patient.id.desc())

    def _visit_statement(self, filters: ReceptionSearchFilters) -> Select:
        entry_date = func.coalesce(Visit.admitted_at, Visit.created_at)
        statement = (
            select(Visit)
            .join(Visit.patient)
            .options(
                selectinload(Visit.patient),
                selectinload(Visit.attending_doctor),
                selectinload(Visit.department),
            )
            .where(Visit.hospital_id == filters.hospital_id)
        )
        statement = self._base_patient_filters(statement, filters, include_q=False)
        if filters.department_id:
            statement = statement.where(Visit.department_id == filters.department_id)
        if filters.doctor_id:
            statement = statement.where(Visit.attending_doctor_id == filters.doctor_id)
        if filters.care_setting:
            statement = statement.where(Visit.care_setting == filters.care_setting)
        if filters.visit_type:
            statement = statement.where(Visit.visit_type == filters.visit_type)
        if filters.visit_status:
            statement = statement.where(Visit.status == filters.visit_status)
        if filters.q:
            search = f"%{filters.q.strip()}%"
            statement = statement.where(
                or_(
                    Visit.reason_for_visit.ilike(search),
                    Visit.notes.ilike(search),
                    Visit.visit_type.ilike(search),
                    Visit.service_type.ilike(search),
                    Patient.medical_record_number.ilike(search),
                    Patient.first_name.ilike(search),
                    Patient.middle_name.ilike(search),
                    Patient.last_name.ilike(search),
                )
            )
        statement = self._apply_datetime_range(statement, entry_date, filters)
        statement = filter_visit_statement(statement, self.db, filters.current_user)
        return statement.order_by(entry_date.desc(), Visit.created_at.desc(), Visit.id.desc())

    def _admission_statement(self, filters: ReceptionSearchFilters) -> Select:
        entry_date = func.coalesce(InpatientAdmission.admitted_at, InpatientAdmission.created_at)
        statement = (
            select(InpatientAdmission)
            .join(InpatientAdmission.patient)
            .options(
                selectinload(InpatientAdmission.patient),
                selectinload(InpatientAdmission.department),
                selectinload(InpatientAdmission.attending_physician),
            )
            .where(InpatientAdmission.hospital_id == filters.hospital_id)
        )
        statement = self._base_patient_filters(statement, filters, include_q=False)
        if filters.department_id:
            statement = statement.where(InpatientAdmission.department_id == filters.department_id)
        if filters.doctor_id:
            statement = statement.where(InpatientAdmission.attending_physician_id == filters.doctor_id)
        if filters.admission_status:
            statement = statement.where(InpatientAdmission.status == filters.admission_status)
        if filters.care_setting == "icu":
            statement = statement.where(InpatientAdmission.is_icu.is_(True))
        if filters.q:
            search = f"%{filters.q.strip()}%"
            statement = statement.where(
                or_(
                    InpatientAdmission.admission_number.ilike(search),
                    InpatientAdmission.admission_reason.ilike(search),
                    Patient.medical_record_number.ilike(search),
                    Patient.first_name.ilike(search),
                    Patient.middle_name.ilike(search),
                    Patient.last_name.ilike(search),
                )
            )
        statement = self._apply_datetime_range(statement, entry_date, filters)
        statement = filter_inpatient_admission_statement(statement, self.db, filters.current_user)
        return statement.order_by(entry_date.desc(), InpatientAdmission.created_at.desc(), InpatientAdmission.id.desc())

    def _invoice_statement(self, filters: ReceptionSearchFilters) -> Select:
        statement = (
            select(BillingInvoice)
            .join(BillingInvoice.patient)
            .join(BillingInvoice.visit)
            .outerjoin(BillingInvoice.insurance_claim)
            .options(
                selectinload(BillingInvoice.patient),
                selectinload(BillingInvoice.visit).selectinload(Visit.department),
                selectinload(BillingInvoice.visit).selectinload(Visit.attending_doctor),
                selectinload(BillingInvoice.insurance_claim),
            )
            .where(BillingInvoice.hospital_id == filters.hospital_id)
        )
        statement = self._base_patient_filters(statement, filters, include_q=False)
        if filters.department_id:
            statement = statement.where(Visit.department_id == filters.department_id)
        if filters.doctor_id:
            statement = statement.where(Visit.attending_doctor_id == filters.doctor_id)
        if filters.care_setting:
            statement = statement.where(Visit.care_setting == filters.care_setting)
        if filters.visit_type:
            statement = statement.where(Visit.visit_type == filters.visit_type)
        if filters.visit_status:
            statement = statement.where(Visit.status == filters.visit_status)
        if filters.invoice_status:
            statement = statement.where(BillingInvoice.status == filters.invoice_status)
        if filters.has_balance is not None:
            statement = statement.where(
                BillingInvoice.balance_amount > 0
                if filters.has_balance
                else BillingInvoice.balance_amount <= 0
            )
        if filters.q:
            search = f"%{filters.q.strip()}%"
            statement = statement.where(
                or_(
                    BillingInvoice.invoice_number.ilike(search),
                    Patient.medical_record_number.ilike(search),
                    Patient.first_name.ilike(search),
                    Patient.middle_name.ilike(search),
                    Patient.last_name.ilike(search),
                    InsuranceClaim.claim_number.ilike(search),
                )
            )
        statement = self._apply_datetime_range(statement, BillingInvoice.created_at, filters)
        return statement.order_by(BillingInvoice.created_at.desc(), BillingInvoice.id.desc())

    def _attach_summaries(self, rows: list[ReceptionSearchRow], filters: ReceptionSearchFilters) -> None:
        if not rows:
            return
        if filters.include_billing:
            self._attach_billing_summaries(rows, filters.hospital_id)
        if filters.include_insurance:
            self._attach_insurance_summaries(rows, filters.hospital_id)

    @staticmethod
    def _ids(values: Iterable[Optional[UUID]]) -> set[UUID]:
        return {value for value in values if value is not None}

    def _attach_billing_summaries(self, rows: list[ReceptionSearchRow], hospital_id: UUID) -> None:
        invoice_ids = self._ids(row.invoice_id for row in rows)
        visit_ids = self._ids(row.visit_id for row in rows)
        patient_ids = self._ids(row.patient_id for row in rows)
        clauses = []
        if invoice_ids:
            clauses.append(BillingInvoice.id.in_(invoice_ids))
        if visit_ids:
            clauses.append(BillingInvoice.visit_id.in_(visit_ids))
        if patient_ids:
            clauses.append(BillingInvoice.patient_id.in_(patient_ids))
        if not clauses:
            return

        invoices = list(
            self.db.scalars(
                select(BillingInvoice)
                .options(selectinload(BillingInvoice.insurance_claim))
                .where(BillingInvoice.hospital_id == hospital_id, or_(*clauses))
                .order_by(BillingInvoice.created_at.desc())
            ).all()
        )
        by_id = {invoice.id: invoice for invoice in invoices}
        by_visit: dict[UUID, BillingInvoice] = {}
        by_patient: dict[UUID, BillingInvoice] = {}
        for invoice in invoices:
            by_visit.setdefault(invoice.visit_id, invoice)
            by_patient.setdefault(invoice.patient_id, invoice)

        for row in rows:
            invoice = (
                by_id.get(row.invoice_id)
                if row.invoice_id
                else by_visit.get(row.visit_id) if row.visit_id else None
            )
            invoice = invoice or by_patient.get(row.patient_id)
            if invoice:
                row.billing_summary = self._billing_summary(invoice)
                if row.invoice_id is None and row.record_kind != ReceptionRecordKind.invoice:
                    row.invoice_id = invoice.id

    def _attach_insurance_summaries(self, rows: list[ReceptionSearchRow], hospital_id: UUID) -> None:
        claim_ids = self._ids(row.claim_id for row in rows)
        visit_ids = self._ids(row.visit_id for row in rows)
        patient_ids = self._ids(row.patient_id for row in rows)

        claims = self._insurance_claims(hospital_id, claim_ids, visit_ids, patient_ids)
        policies = self._insurance_policies(hospital_id, patient_ids)
        authorizations = self._insurance_authorizations(hospital_id, visit_ids, patient_ids)

        claims_by_id = {claim.id: claim for claim in claims}
        claims_by_visit: dict[UUID, InsuranceClaim] = {}
        claims_by_patient: dict[UUID, InsuranceClaim] = {}
        for claim in claims:
            if claim.visit_id:
                claims_by_visit.setdefault(claim.visit_id, claim)
            claims_by_patient.setdefault(claim.patient_id, claim)

        policies_by_patient: dict[UUID, PatientInsurancePolicy] = {}
        for policy in policies:
            policies_by_patient.setdefault(policy.patient_id, policy)

        auth_by_visit: dict[UUID, InsuranceAuthorization] = {}
        auth_by_patient: dict[UUID, InsuranceAuthorization] = {}
        for authorization in authorizations:
            if authorization.visit_id:
                auth_by_visit.setdefault(authorization.visit_id, authorization)
            auth_by_patient.setdefault(authorization.patient_id, authorization)

        for row in rows:
            claim = claims_by_id.get(row.claim_id) if row.claim_id else None
            claim = claim or (claims_by_visit.get(row.visit_id) if row.visit_id else None)
            claim = claim or claims_by_patient.get(row.patient_id)
            policy = claim.policy if claim and claim.policy else policies_by_patient.get(row.patient_id)
            authorization = (
                auth_by_visit.get(row.visit_id)
                if row.visit_id
                else None
            ) or auth_by_patient.get(row.patient_id)
            row.insurance_summary = self._insurance_summary(row, claim, policy, authorization)
            if claim:
                row.claim_id = claim.id
                row.claim_number = claim.claim_number

    def _insurance_claims(
        self,
        hospital_id: UUID,
        claim_ids: set[UUID],
        visit_ids: set[UUID],
        patient_ids: set[UUID],
    ) -> list[InsuranceClaim]:
        clauses = []
        if claim_ids:
            clauses.append(InsuranceClaim.id.in_(claim_ids))
        if visit_ids:
            clauses.append(InsuranceClaim.visit_id.in_(visit_ids))
        if patient_ids:
            clauses.append(InsuranceClaim.patient_id.in_(patient_ids))
        if not clauses:
            return []
        return list(
            self.db.scalars(
                select(InsuranceClaim)
                .options(
                    selectinload(InsuranceClaim.provider),
                    selectinload(InsuranceClaim.policy).selectinload(PatientInsurancePolicy.provider),
                )
                .where(InsuranceClaim.hospital_id == hospital_id, or_(*clauses))
                .order_by(InsuranceClaim.created_at.desc())
            )
            .unique()
            .all()
        )

    def _insurance_policies(self, hospital_id: UUID, patient_ids: set[UUID]) -> list[PatientInsurancePolicy]:
        if not patient_ids:
            return []
        return list(
            self.db.scalars(
                select(PatientInsurancePolicy)
                .options(selectinload(PatientInsurancePolicy.provider))
                .where(
                    PatientInsurancePolicy.hospital_id == hospital_id,
                    PatientInsurancePolicy.patient_id.in_(patient_ids),
                )
                .order_by(PatientInsurancePolicy.is_primary.desc(), PatientInsurancePolicy.created_at.desc())
            ).all()
        )

    def _insurance_authorizations(
        self,
        hospital_id: UUID,
        visit_ids: set[UUID],
        patient_ids: set[UUID],
    ) -> list[InsuranceAuthorization]:
        clauses = []
        if visit_ids:
            clauses.append(InsuranceAuthorization.visit_id.in_(visit_ids))
        if patient_ids:
            clauses.append(InsuranceAuthorization.patient_id.in_(patient_ids))
        if not clauses:
            return []
        return list(
            self.db.scalars(
                select(InsuranceAuthorization)
                .where(InsuranceAuthorization.hospital_id == hospital_id, or_(*clauses))
                .order_by(InsuranceAuthorization.created_at.desc())
            ).all()
        )

    def _patient_row(self, patient: Patient) -> ReceptionSearchRow:
        return ReceptionSearchRow(
            patient_id=patient.id,
            patient_mrn=patient.medical_record_number,
            patient_display_name=_patient_name(patient),
            patient_gender=patient.gender,
            patient_dob=patient.date_of_birth,
            record_kind=ReceptionRecordKind.patient,
            record_id=patient.id,
            record_number=patient.medical_record_number,
            entry_date=patient.created_at,
            status=patient.status,
        )

    def _visit_row(self, visit: Visit) -> ReceptionSearchRow:
        patient = visit.patient
        return ReceptionSearchRow(
            patient_id=visit.patient_id,
            patient_mrn=patient.medical_record_number if patient else "",
            patient_display_name=_patient_name(patient),
            patient_gender=patient.gender if patient else None,
            patient_dob=patient.date_of_birth if patient else None,
            record_kind=ReceptionRecordKind.visit,
            record_id=visit.id,
            record_number=_encounter_label(visit),
            entry_date=visit.admitted_at or visit.created_at,
            department_id=visit.department_id,
            department_name=visit.department.name if visit.department else None,
            doctor_id=visit.attending_doctor_id,
            doctor_name=visit.attending_doctor.full_name if visit.attending_doctor else None,
            care_setting=visit.care_setting,
            visit_type=visit.visit_type,
            status=visit.status,
            visit_id=visit.id,
        )

    def _admission_row(self, admission: InpatientAdmission) -> ReceptionSearchRow:
        patient = admission.patient
        return ReceptionSearchRow(
            patient_id=admission.patient_id,
            patient_mrn=patient.medical_record_number if patient else "",
            patient_display_name=_patient_name(patient),
            patient_gender=patient.gender if patient else None,
            patient_dob=patient.date_of_birth if patient else None,
            record_kind=ReceptionRecordKind.inpatient_admission,
            record_id=admission.id,
            record_number=admission.admission_number,
            entry_date=admission.admitted_at or admission.created_at,
            department_id=admission.department_id,
            department_name=admission.department.name if admission.department else None,
            doctor_id=admission.attending_physician_id,
            doctor_name=admission.attending_physician.full_name if admission.attending_physician else None,
            care_setting="icu" if admission.is_icu else "stasionar",
            status=admission.status,
            visit_id=admission.visit_id,
            admission_id=admission.id,
        )

    def _invoice_row(self, invoice: BillingInvoice) -> ReceptionSearchRow:
        patient = invoice.patient
        visit = invoice.visit
        claim = invoice.insurance_claim
        return ReceptionSearchRow(
            patient_id=invoice.patient_id,
            patient_mrn=patient.medical_record_number if patient else "",
            patient_display_name=_patient_name(patient),
            patient_gender=patient.gender if patient else None,
            patient_dob=patient.date_of_birth if patient else None,
            record_kind=ReceptionRecordKind.invoice,
            record_id=invoice.id,
            record_number=invoice.invoice_number,
            entry_date=invoice.created_at,
            department_id=visit.department_id if visit else None,
            department_name=visit.department.name if visit and visit.department else None,
            doctor_id=visit.attending_doctor_id if visit else None,
            doctor_name=visit.attending_doctor.full_name if visit and visit.attending_doctor else None,
            care_setting=visit.care_setting if visit else None,
            visit_type=visit.visit_type if visit else None,
            status=invoice.status,
            visit_id=invoice.visit_id,
            invoice_id=invoice.id,
            claim_id=invoice.insurance_claim_id,
            claim_number=claim.claim_number if claim else None,
            billing_summary=self._billing_summary(invoice),
        )

    @staticmethod
    def _billing_summary(invoice: BillingInvoice) -> ReceptionBillingSummary:
        return ReceptionBillingSummary(
            invoice_id=invoice.id,
            invoice_number=invoice.invoice_number,
            invoice_status=invoice.status,
            subtotal_amount=invoice.subtotal_amount,
            paid_amount=invoice.paid_amount,
            refunded_amount=invoice.refunded_amount,
            balance_amount=invoice.balance_amount,
            has_balance=invoice.balance_amount > 0,
        )

    @staticmethod
    def _insurance_summary(
        row: ReceptionSearchRow,
        claim: Optional[InsuranceClaim],
        policy: Optional[PatientInsurancePolicy],
        authorization: Optional[InsuranceAuthorization],
    ) -> Optional[ReceptionInsuranceSummary]:
        provider_name = None
        if claim and claim.provider:
            provider_name = claim.provider.name
        elif policy and policy.provider:
            provider_name = policy.provider.name

        if not any((provider_name, policy, authorization, claim)):
            return None

        return ReceptionInsuranceSummary(
            provider_name=provider_name,
            policy_id=policy.id if policy else None,
            policy_number=policy.policy_number if policy else None,
            policy_status=policy.status if policy else None,
            eligibility_status=policy.eligibility_status if policy else None,
            authorization_id=authorization.id if authorization else None,
            authorization_number=authorization.authorization_number if authorization else None,
            authorization_status=authorization.status if authorization else None,
            claim_id=claim.id if claim else row.claim_id,
            claim_number=claim.claim_number if claim else row.claim_number,
            claim_status=claim.status if claim else None,
        )


def _patient_name(patient: Optional[Patient]) -> str:
    if not patient:
        return "Unknown patient"
    return " ".join(part for part in (patient.first_name, patient.middle_name, patient.last_name) if part)


def _encounter_label(visit: Visit) -> str:
    base_date = (visit.admitted_at or visit.created_at).strftime("%Y%m%d")
    return f"ENC-{base_date}-{str(visit.id)[:8]}"
