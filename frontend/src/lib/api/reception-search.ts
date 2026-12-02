import { type ID, type ListParams, type Paginated } from "@/types/common";
import {
  type ReceptionBillingSummary,
  type ReceptionInsuranceSummary,
  type ReceptionRecordKind,
  type ReceptionSearchRow,
} from "@/types/reception-search";

import { apiGet } from "./client";
import { endpoints } from "./endpoints";

export interface ReceptionSearchParams extends ListParams {
  dateFrom?: string;
  dateTo?: string;
  patientId?: ID;
  departmentId?: ID;
  doctorId?: ID;
  careSetting?: string;
  visitType?: string;
  visitStatus?: string;
  admissionStatus?: string;
  invoiceStatus?: string;
  hasBalance?: boolean;
  insured?: boolean;
}

interface PageDto<T> {
  items: T[];
  total: number;
  page: number;
  page_size: number;
  has_next: boolean;
}

interface ReceptionBillingSummaryDto {
  invoice_id?: string | null;
  invoice_number?: string | null;
  invoice_status?: string | null;
  subtotal_amount?: number | string | null;
  paid_amount?: number | string | null;
  refunded_amount?: number | string | null;
  balance_amount?: number | string | null;
  has_balance?: boolean | null;
}

interface ReceptionInsuranceSummaryDto {
  provider_name?: string | null;
  policy_id?: string | null;
  policy_number?: string | null;
  policy_status?: string | null;
  eligibility_status?: string | null;
  authorization_id?: string | null;
  authorization_number?: string | null;
  authorization_status?: string | null;
  claim_id?: string | null;
  claim_number?: string | null;
  claim_status?: string | null;
}

interface ReceptionSearchRowDto {
  patient_id: string;
  patient_mrn: string;
  patient_display_name: string;
  patient_gender?: string | null;
  patient_dob?: string | null;
  record_kind: ReceptionRecordKind;
  record_id: string;
  record_number?: string | null;
  entry_date: string;
  department_id?: string | null;
  department_name?: string | null;
  doctor_id?: string | null;
  doctor_name?: string | null;
  care_setting?: string | null;
  visit_type?: string | null;
  status?: string | null;
  visit_id?: string | null;
  admission_id?: string | null;
  invoice_id?: string | null;
  claim_id?: string | null;
  claim_number?: string | null;
  billing_summary?: ReceptionBillingSummaryDto | null;
  insurance_summary?: ReceptionInsuranceSummaryDto | null;
}

function toNumber(value: number | string | null | undefined): number | undefined {
  if (value == null) return undefined;
  const parsed = Number(value);
  return Number.isFinite(parsed) ? parsed : undefined;
}

function emptyToUndefined<T>(value: T | null | undefined): T | undefined {
  return value == null || value === "" ? undefined : value;
}

function toBillingSummary(dto?: ReceptionBillingSummaryDto | null): ReceptionBillingSummary | undefined {
  if (!dto) return undefined;
  return {
    invoiceId: emptyToUndefined(dto.invoice_id),
    invoiceNumber: emptyToUndefined(dto.invoice_number),
    invoiceStatus: emptyToUndefined(dto.invoice_status),
    subtotalAmount: toNumber(dto.subtotal_amount),
    paidAmount: toNumber(dto.paid_amount),
    refundedAmount: toNumber(dto.refunded_amount),
    balanceAmount: toNumber(dto.balance_amount),
    hasBalance: dto.has_balance ?? undefined,
  };
}

function toInsuranceSummary(dto?: ReceptionInsuranceSummaryDto | null): ReceptionInsuranceSummary | undefined {
  if (!dto) return undefined;
  return {
    providerName: emptyToUndefined(dto.provider_name),
    policyId: emptyToUndefined(dto.policy_id),
    policyNumber: emptyToUndefined(dto.policy_number),
    policyStatus: emptyToUndefined(dto.policy_status),
    eligibilityStatus: emptyToUndefined(dto.eligibility_status),
    authorizationId: emptyToUndefined(dto.authorization_id),
    authorizationNumber: emptyToUndefined(dto.authorization_number),
    authorizationStatus: emptyToUndefined(dto.authorization_status),
    claimId: emptyToUndefined(dto.claim_id),
    claimNumber: emptyToUndefined(dto.claim_number),
    claimStatus: emptyToUndefined(dto.claim_status),
  };
}

function toReceptionSearchRow(dto: ReceptionSearchRowDto): ReceptionSearchRow {
  return {
    patientId: dto.patient_id,
    patientMrn: dto.patient_mrn,
    patientDisplayName: dto.patient_display_name,
    patientGender: emptyToUndefined(dto.patient_gender),
    patientDob: emptyToUndefined(dto.patient_dob),
    recordKind: dto.record_kind,
    recordId: dto.record_id,
    recordNumber: emptyToUndefined(dto.record_number),
    entryDate: dto.entry_date,
    departmentId: emptyToUndefined(dto.department_id),
    departmentName: emptyToUndefined(dto.department_name),
    doctorId: emptyToUndefined(dto.doctor_id),
    doctorName: emptyToUndefined(dto.doctor_name),
    careSetting: emptyToUndefined(dto.care_setting),
    visitType: emptyToUndefined(dto.visit_type),
    status: emptyToUndefined(dto.status),
    visitId: emptyToUndefined(dto.visit_id),
    admissionId: emptyToUndefined(dto.admission_id),
    invoiceId: emptyToUndefined(dto.invoice_id),
    claimId: emptyToUndefined(dto.claim_id),
    claimNumber: emptyToUndefined(dto.claim_number),
    billingSummary: toBillingSummary(dto.billing_summary),
    insuranceSummary: toInsuranceSummary(dto.insurance_summary),
  };
}

function toPaginated(dto: PageDto<ReceptionSearchRowDto>): Paginated<ReceptionSearchRow> {
  return {
    data: dto.items.map(toReceptionSearchRow),
    page: dto.page,
    pageSize: dto.page_size,
    total: dto.total,
    hasNext: dto.has_next,
  };
}

function backendParams(params?: ReceptionSearchParams) {
  return {
    page: params?.page ?? 1,
    page_size: params?.pageSize ?? 25,
    q: params?.search || params?.q || undefined,
    date_from: params?.dateFrom || undefined,
    date_to: params?.dateTo || undefined,
    patient_id: params?.patientId,
    department_id: params?.departmentId,
    doctor_id: params?.doctorId,
    care_setting: params?.careSetting,
    visit_type: params?.visitType,
    visit_status: params?.visitStatus,
    admission_status: params?.admissionStatus,
    invoice_status: params?.invoiceStatus,
    has_balance: params?.hasBalance,
    insured: params?.insured,
  };
}

export const receptionSearchApi = {
  search: async (params?: ReceptionSearchParams) => {
    const data = await apiGet<PageDto<ReceptionSearchRowDto>>(endpoints.reception.search, {
      params: backendParams(params),
    });
    return toPaginated(data);
  },
};
