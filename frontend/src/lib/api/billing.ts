import { type ID, type ListParams, type Paginated } from "@/types/common";
import {
  type BillingAuditEvent,
  type BillingDashboard,
  type BillingInvoice,
  type BillingInvoiceFromVisitPayload,
  type BillingInvoicePayload,
  type BillingLineItem,
  type BillingLineItemPayload,
  type BillingPayment,
  type BillingPaymentPayload,
  type BillingPriceOption,
  type InvoiceStatus,
  type PaymentStatus,
} from "@/types/billing";

import { apiGet, apiPatch, apiPost } from "./client";
import { endpoints } from "./endpoints";
import { type components } from "./generated";

export interface BillingInvoiceListParams extends ListParams {
  patientId?: ID;
  visitId?: ID;
  insuranceClaimId?: ID;
  status?: InvoiceStatus;
  hasBalance?: boolean;
}

export interface BillingPaymentListParams extends ListParams {
  invoiceId?: ID;
  patientId?: ID;
  status?: PaymentStatus;
}

export interface BillingAuditEventListParams extends ListParams {
  entityType?: string;
  entityId?: string;
  patientId?: ID;
  invoiceId?: ID;
  paymentId?: ID;
}

type PatientDto = components["schemas"]["BillingPatientRead"];
type LineItemDto = components["schemas"]["BillingLineItemRead"];
type PaymentDto = components["schemas"]["BillingPaymentRead"];
type InvoiceDto = components["schemas"]["BillingInvoiceRead"];
type InvoiceUpdateDto = components["schemas"]["BillingInvoiceUpdate"];
type DashboardDto = components["schemas"]["BillingDashboardRead"];
type AuditEventDto = components["schemas"]["BillingAuditEventRead"];
type PriceOptionDto = components["schemas"]["PriceResolutionRead"];

export type BillingInvoiceUpdatePayload = Omit<
  Partial<BillingInvoicePayload>,
  | "patientId"
  | "visitId"
  | "appointmentId"
  | "insuranceClaimId"
  | "issueDate"
  | "dueDate"
  | "notes"
  | "lineItems"
> & {
  insuranceClaimId?: ID | null;
  issueDate?: BillingInvoicePayload["issueDate"] | null;
  dueDate?: BillingInvoicePayload["dueDate"] | null;
  notes?: string | null;
};

function toNumber(value: number | string | null | undefined): number {
  if (value == null) return 0;
  const parsed = Number(value);
  return Number.isFinite(parsed) ? parsed : 0;
}

function fullName(patient?: PatientDto | null): string {
  if (!patient) return "Unknown patient";
  return [patient.first_name, patient.middle_name, patient.last_name].filter(Boolean).join(" ");
}

function emptyToNull(value: string | null | undefined): string | null | undefined {
  if (value === undefined) return undefined;
  if (value === null) return null;
  const trimmed = value.trim();
  return trimmed.length > 0 ? trimmed : null;
}

function blankToNull(value: string | null | undefined): string | null | undefined {
  if (value === undefined) return undefined;
  if (value === null) return null;
  return value.length > 0 ? value : null;
}

function setIfDefined<T extends object, K extends keyof T>(
  target: T,
  key: K,
  value: T[K] | undefined,
) {
  if (value !== undefined) {
    target[key] = value;
  }
}

function pageToBackendParams(params?: ListParams) {
  const page = params?.page ?? 1;
  const pageSize = params?.pageSize ?? 25;
  return {
    q: params?.search || params?.q || undefined,
    skip: (page - 1) * pageSize,
    limit: pageSize,
  };
}

function toPaginated<T>(data: T[], params?: ListParams): Paginated<T> {
  const page = params?.page ?? 1;
  const pageSize = params?.pageSize ?? 25;
  const exactTotal = (page - 1) * pageSize + data.length;
  return {
    data,
    page,
    pageSize,
    total: data.length === pageSize ? exactTotal + 1 : exactTotal,
  };
}

function toLineItem(dto: LineItemDto): BillingLineItem {
  return {
    id: dto.id,
    invoiceId: dto.invoice_id,
    visitId: dto.visit_id,
    serviceDate: dto.service_date,
    serviceCode: dto.service_code,
    cptCode: dto.cpt_code ?? undefined,
    description: dto.description,
    revenueCategory: dto.revenue_category ?? undefined,
    serviceCatalogItemId: dto.service_catalog_item_id ?? undefined,
    tariffPlanId: dto.tariff_plan_id ?? undefined,
    tariffRateId: dto.tariff_rate_id ?? undefined,
    catalogCodeSnapshot: dto.catalog_code_snapshot ?? undefined,
    catalogNameSnapshot: dto.catalog_name_snapshot ?? undefined,
    tariffCodeSnapshot: dto.tariff_code_snapshot ?? undefined,
    tariffVersionSnapshot: dto.tariff_version_snapshot ?? undefined,
    tariffEffectiveFromSnapshot: dto.tariff_effective_from_snapshot ?? undefined,
    quantity: toNumber(dto.quantity),
    unitPrice: toNumber(dto.unit_price),
    totalAmount: toNumber(dto.total_amount),
    insuranceResponsibilityAmount: toNumber(dto.insurance_responsibility_amount),
    patientResponsibilityAmount: toNumber(dto.patient_responsibility_amount),
    status: dto.status,
    isVoid: dto.is_void,
    createdAt: dto.created_at,
    updatedAt: dto.updated_at,
  };
}

function toPayment(dto: PaymentDto): BillingPayment {
  return {
    id: dto.id,
    invoiceId: dto.invoice_id,
    patientId: dto.patient_id,
    amount: toNumber(dto.amount),
    refundedAmount: toNumber(dto.refunded_amount),
    paymentMethod: dto.payment_method,
    paymentReference: dto.payment_reference ?? undefined,
    status: dto.status,
    paidAt: dto.paid_at,
    voidedAt: dto.voided_at ?? undefined,
    notes: dto.notes ?? undefined,
    createdAt: dto.created_at,
    updatedAt: dto.updated_at,
  };
}

function toInvoice(dto: InvoiceDto): BillingInvoice {
  return {
    id: dto.id,
    invoiceNumber: dto.invoice_number,
    patientId: dto.patient_id,
    patientName: fullName(dto.patient),
    patientMrn: dto.patient?.medical_record_number ?? "—",
    visitId: dto.visit_id,
    visitReference: dto.visit_reference ?? undefined,
    visitType: dto.visit?.visit_type,
    appointmentId: dto.appointment_id ?? undefined,
    insuranceClaimId: dto.insurance_claim_id ?? undefined,
    claimNumber: dto.insurance_claim?.claim_number,
    claimStatus: dto.insurance_claim?.status,
    status: dto.status,
    issueDate: dto.issue_date,
    dueDate: dto.due_date ?? undefined,
    subtotalAmount: toNumber(dto.subtotal_amount),
    insuranceResponsibilityAmount: toNumber(dto.insurance_responsibility_amount),
    patientResponsibilityAmount: toNumber(dto.patient_responsibility_amount),
    paidAmount: toNumber(dto.paid_amount),
    refundedAmount: toNumber(dto.refunded_amount),
    balanceAmount: toNumber(dto.balance_amount),
    notes: dto.notes ?? undefined,
    createdAt: dto.created_at,
    updatedAt: dto.updated_at,
    lineItems: (dto.line_items ?? []).map(toLineItem),
    payments: (dto.payments ?? []).map(toPayment),
  };
}

function toLineItemPayload(item: BillingLineItemPayload) {
  return {
    visit_id: item.visitId,
    service_date: item.serviceDate,
    service_catalog_item_id: item.serviceCatalogItemId,
    tariff_plan_id: item.tariffPlanId,
    quantity: item.quantity,
    insurance_responsibility_amount: item.insuranceResponsibilityAmount ?? 0,
    patient_responsibility_amount: item.patientResponsibilityAmount ?? 0,
  };
}

function toInvoicePayload(payload: BillingInvoicePayload) {
  return {
    patient_id: payload.patientId,
    visit_id: payload.visitId,
    appointment_id: payload.appointmentId || null,
    insurance_claim_id: payload.insuranceClaimId || null,
    status: payload.status,
    issue_date: payload.issueDate,
    due_date: payload.dueDate || null,
    notes: emptyToNull(payload.notes),
    line_items: payload.lineItems.map(toLineItemPayload),
  };
}

function toInvoiceUpdatePayload(payload: BillingInvoiceUpdatePayload): InvoiceUpdateDto {
  const body: InvoiceUpdateDto = {};
  setIfDefined(body, "insurance_claim_id", blankToNull(payload.insuranceClaimId));
  setIfDefined(body, "status", payload.status);
  setIfDefined(body, "issue_date", blankToNull(payload.issueDate));
  setIfDefined(body, "due_date", blankToNull(payload.dueDate));
  setIfDefined(body, "notes", emptyToNull(payload.notes));
  return body;
}

function toInvoiceFromVisitPayload(payload: BillingInvoiceFromVisitPayload) {
  return {
    insurance_claim_id: payload.insuranceClaimId || null,
    due_date: payload.dueDate || null,
    notes: emptyToNull(payload.notes),
    line_items: payload.lineItems.map(toLineItemPayload),
  };
}

function toPaymentPayload(payload: BillingPaymentPayload) {
  return {
    amount: payload.amount,
    payment_method: payload.paymentMethod,
    payment_reference: emptyToNull(payload.paymentReference),
    paid_at: payload.paidAt || null,
    notes: emptyToNull(payload.notes),
  };
}

function toDashboard(dto: DashboardDto): BillingDashboard {
  return {
    invoiceCount: dto.invoice_count,
    outstandingBalance: toNumber(dto.outstanding_balance),
    patientBalance: toNumber(dto.patient_balance),
    insuranceResponsibility: toNumber(dto.insurance_responsibility),
    paymentsCollected: toNumber(dto.payments_collected),
    refundsIssued: toNumber(dto.refunds_issued),
    draftInvoices: dto.draft_invoices,
    issuedInvoices: dto.issued_invoices,
    partiallyPaidInvoices: dto.partially_paid_invoices,
    paidInvoices: dto.paid_invoices,
    voidedInvoices: dto.voided_invoices,
    refundedInvoices: dto.refunded_invoices,
    recentInvoices: dto.recent_invoices.map(toInvoice),
  };
}

function toAuditEvent(dto: AuditEventDto): BillingAuditEvent {
  return {
    id: dto.id,
    actorId: dto.actor_id ?? undefined,
    actorName: dto.actor?.full_name ?? undefined,
    entityType: dto.entity_type,
    entityId: dto.entity_id ?? undefined,
    action: dto.action,
    patientId: dto.patient_id ?? undefined,
    invoiceId: dto.invoice_id ?? undefined,
    paymentId: dto.payment_id ?? undefined,
    details: dto.details ?? undefined,
    createdAt: dto.created_at,
  };
}

function toPriceOption(dto: PriceOptionDto): BillingPriceOption {
  return {
    catalogItemId: dto.catalog_item_id,
    tariffPlanId: dto.tariff_plan_id,
    tariffRateId: dto.tariff_rate_id,
    catalogCode: dto.catalog_code,
    catalogName: dto.catalog_name,
    revenueCategory: dto.revenue_category,
    tariffCode: dto.tariff_code,
    tariffName: dto.tariff_name,
    tariffVersion: dto.tariff_version,
    tariffEffectiveFrom: dto.tariff_effective_from,
    tariffEffectiveTo: dto.tariff_effective_to ?? undefined,
    currency: dto.currency,
    unitPrice: toNumber(dto.unit_price),
  };
}

export const billingApi = {
  dashboard: () => apiGet<DashboardDto>(endpoints.billing.dashboard).then(toDashboard),

  listPriceOptions: (serviceDate: string) =>
    apiGet<PriceOptionDto[]>(endpoints.billing.priceOptions, {
      params: { service_date: serviceDate },
    }).then((items) => items.map(toPriceOption)),

  listInvoices: async (params?: BillingInvoiceListParams) => {
    const data = await apiGet<InvoiceDto[]>(endpoints.billing.invoices, {
      params: {
        ...pageToBackendParams(params),
        patient_id: params?.patientId,
        visit_id: params?.visitId,
        insurance_claim_id: params?.insuranceClaimId,
        status: params?.status,
        has_balance: params?.hasBalance,
      },
    });
    return toPaginated(data.map(toInvoice), params);
  },

  getInvoice: (id: string | number) =>
    apiGet<InvoiceDto>(endpoints.billing.invoice(id)).then(toInvoice),

  createInvoice: (payload: BillingInvoicePayload) =>
    apiPost<InvoiceDto, ReturnType<typeof toInvoicePayload>>(
      endpoints.billing.invoices,
      toInvoicePayload(payload),
    ).then(toInvoice),

  createInvoiceFromVisit: (visitId: string | number, payload: BillingInvoiceFromVisitPayload) =>
    apiPost<InvoiceDto, ReturnType<typeof toInvoiceFromVisitPayload>>(
      endpoints.billing.invoiceFromVisit(visitId),
      toInvoiceFromVisitPayload(payload),
    ).then(toInvoice),

  updateInvoice: (id: string | number, payload: BillingInvoiceUpdatePayload) =>
    apiPatch<InvoiceDto, InvoiceUpdateDto>(
      endpoints.billing.invoice(id),
      toInvoiceUpdatePayload(payload),
    ).then(toInvoice),

  issueInvoice: (id: string | number) =>
    apiPost<InvoiceDto>(endpoints.billing.issueInvoice(id)).then(toInvoice),

  voidInvoice: (id: string | number, reason?: string) =>
    apiPost<InvoiceDto, { reason?: string }>(endpoints.billing.voidInvoice(id), { reason }).then(toInvoice),

  createLineItem: (invoiceId: string | number, payload: BillingLineItemPayload) =>
    apiPost<InvoiceDto, ReturnType<typeof toLineItemPayload>>(
      endpoints.billing.lineItems(invoiceId),
      toLineItemPayload(payload),
    ).then(toInvoice),

  updateLineItem: (id: string | number, payload: Partial<BillingLineItemPayload> & { status?: BillingLineItem["status"] }) =>
    apiPatch<InvoiceDto>(endpoints.billing.lineItem(id), {
      service_date: payload.serviceDate,
      service_catalog_item_id: payload.serviceCatalogItemId,
      tariff_plan_id: payload.tariffPlanId,
      quantity: payload.quantity,
      insurance_responsibility_amount: payload.insuranceResponsibilityAmount,
      patient_responsibility_amount: payload.patientResponsibilityAmount,
      status: payload.status,
    }).then(toInvoice),

  listPayments: async (params?: BillingPaymentListParams) => {
    const data = await apiGet<PaymentDto[]>(endpoints.billing.payments, {
      params: {
        ...pageToBackendParams(params),
        invoice_id: params?.invoiceId,
        patient_id: params?.patientId,
        status: params?.status,
      },
    });
    return toPaginated(data.map(toPayment), params);
  },

  recordPayment: (invoiceId: string | number, payload: BillingPaymentPayload) =>
    apiPost<InvoiceDto, ReturnType<typeof toPaymentPayload>>(
      endpoints.billing.invoicePayments(invoiceId),
      toPaymentPayload(payload),
    ).then(toInvoice),

  voidPayment: (id: string | number, reason?: string) =>
    apiPost<InvoiceDto, { reason?: string }>(endpoints.billing.voidPayment(id), { reason }).then(toInvoice),

  refundPayment: (id: string | number, amount: number, notes?: string) =>
    apiPost<InvoiceDto, { amount: number; notes?: string }>(
      endpoints.billing.refundPayment(id),
      { amount, notes },
    ).then(toInvoice),

  listAuditEvents: async (params?: BillingAuditEventListParams) => {
    const data = await apiGet<AuditEventDto[]>(endpoints.billing.auditEvents, {
      params: {
        ...pageToBackendParams(params),
        entity_type: params?.entityType,
        entity_id: params?.entityId,
        patient_id: params?.patientId,
        invoice_id: params?.invoiceId,
        payment_id: params?.paymentId,
      },
    });
    return toPaginated(data.map(toAuditEvent), params);
  },
};
