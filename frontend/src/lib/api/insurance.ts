import { type ID, type ListParams, type Paginated } from "@/types/common";
import {
  type AuthorizationStatus,
  type Claim,
  type ClaimPayload,
  type ClaimStatus,
  type ClaimStatusPayload,
  type EligibilityStatus,
  type InsuranceAuditEvent,
  type InsuranceAuthorization,
  type InsuranceAuthorizationPayload,
  type InsuranceDashboard,
  type InsurancePolicy,
  type InsurancePolicyPayload,
  type InsuranceProvider,
  type InsuranceProviderPayload,
  type PolicyStatus,
} from "@/types/insurance";

import { translateStatic } from "@/i18n/static";

import { apiDelete, apiGet, apiPatch, apiPost } from "./client";
import { endpoints } from "./endpoints";
import { type components } from "./generated";

export interface ProviderListParams extends ListParams {
  isActive?: boolean;
}

export interface PolicyListParams extends ListParams {
  patientId?: ID;
  providerId?: ID;
  status?: PolicyStatus;
  eligibilityStatus?: EligibilityStatus;
}

export interface AuthorizationListParams extends ListParams {
  patientId?: ID;
  policyId?: ID;
  status?: AuthorizationStatus;
}

export interface ClaimListParams extends ListParams {
  patientId?: ID;
  providerId?: ID;
  status?: ClaimStatus;
  appointmentId?: ID;
  visitId?: ID;
}

export interface AuditEventListParams extends ListParams {
  entityType?: string;
  entityId?: string;
  patientId?: ID;
  claimId?: ID;
  policyId?: ID;
}

type PatientDto = components["schemas"]["InsurancePatientRead"];
type ProviderDto = components["schemas"]["InsuranceProviderRead"];
type PolicyDto = components["schemas"]["PatientInsurancePolicyRead"];
type PolicyUpdateDto = components["schemas"]["PatientInsurancePolicyUpdate"];
type AuthorizationDto = components["schemas"]["InsuranceAuthorizationRead"];
type AuthorizationUpdateDto = components["schemas"]["InsuranceAuthorizationUpdate"];
type ClaimDto = components["schemas"]["InsuranceClaimRead"];
type ClaimUpdateDto = components["schemas"]["InsuranceClaimUpdate"];
type AuditEventDto = components["schemas"]["InsuranceAuditEventRead"];
type DashboardDto = components["schemas"]["InsuranceDashboardRead"];

type NullableFields<T> = {
  [K in keyof T]?: T[K] | null;
};

export type InsurancePolicyUpdatePayload = Omit<NullableFields<InsurancePolicyPayload>, "patientId">;

export type InsuranceAuthorizationUpdatePayload = Omit<
  NullableFields<InsuranceAuthorizationPayload>,
  "policyId" | "patientId" | "appointmentId" | "visitId"
>;

export type ClaimUpdatePayload = Omit<NullableFields<ClaimPayload>, "patientId">;

function fullName(patient?: PatientDto | null): string {
  if (!patient) return "Unknown patient";
  return [patient.first_name, patient.middle_name, patient.last_name].filter(Boolean).join(" ");
}

function toNumber(value: number | string | null | undefined): number {
  if (value == null) return 0;
  const parsed = Number(value);
  return Number.isFinite(parsed) ? parsed : 0;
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

function toProvider(dto: ProviderDto): InsuranceProvider {
  return {
    id: dto.id,
    name: dto.name,
    payerId: dto.payer_id ?? undefined,
    contactEmail: dto.email ?? undefined,
    contactPhone: dto.phone ?? undefined,
    address: dto.address ?? undefined,
    ediEndpoint: dto.edi_endpoint ?? undefined,
    isActive: dto.is_active,
    createdAt: dto.created_at,
    updatedAt: dto.updated_at,
  };
}

function toProviderPayload(payload: Partial<InsuranceProviderPayload>) {
  return {
    name: payload.name,
    payer_id: emptyToNull(payload.payerId),
    phone: emptyToNull(payload.contactPhone),
    email: emptyToNull(payload.contactEmail),
    address: emptyToNull(payload.address),
    edi_endpoint: emptyToNull(payload.ediEndpoint),
    is_active: payload.isActive,
  };
}

function toPolicy(dto: PolicyDto): InsurancePolicy {
  return {
    id: dto.id,
    patientId: dto.patient_id,
    patientName: fullName(dto.patient),
    patientMrn: dto.patient?.medical_record_number ?? "—",
    providerId: dto.provider_id,
    providerName: dto.provider?.name ?? translateStatic("common.unknownPayer"),
    payerId: dto.provider?.payer_id ?? undefined,
    planName: dto.plan_name,
    policyNumber: dto.policy_number,
    groupNumber: dto.group_number ?? undefined,
    subscriberName: dto.subscriber_name ?? undefined,
    subscriberRelationship: dto.subscriber_relationship ?? undefined,
    coverageStart: dto.coverage_start,
    coverageEnd: dto.coverage_end ?? undefined,
    isPrimary: dto.is_primary,
    status: dto.status,
    eligibilityStatus: dto.eligibility_status,
    eligibilityCheckedAt: dto.eligibility_checked_at ?? undefined,
    eligibilityReference: dto.eligibility_reference ?? undefined,
    eligibilityNotes: dto.eligibility_notes ?? undefined,
    createdAt: dto.created_at,
    updatedAt: dto.updated_at,
  };
}

function toPolicyPayload(payload: Partial<InsurancePolicyPayload>) {
  return {
    patient_id: payload.patientId,
    provider_id: payload.providerId,
    plan_name: payload.planName,
    policy_number: payload.policyNumber,
    group_number: emptyToNull(payload.groupNumber),
    subscriber_name: emptyToNull(payload.subscriberName),
    subscriber_relationship: emptyToNull(payload.subscriberRelationship),
    coverage_start: payload.coverageStart,
    coverage_end: payload.coverageEnd || null,
    is_primary: payload.isPrimary,
    status: payload.status,
  };
}

function toPolicyUpdatePayload(payload: InsurancePolicyUpdatePayload): PolicyUpdateDto {
  const body: PolicyUpdateDto = {};
  setIfDefined(body, "provider_id", blankToNull(payload.providerId));
  setIfDefined(body, "plan_name", payload.planName);
  setIfDefined(body, "policy_number", payload.policyNumber);
  setIfDefined(body, "group_number", emptyToNull(payload.groupNumber));
  setIfDefined(body, "subscriber_name", emptyToNull(payload.subscriberName));
  setIfDefined(body, "subscriber_relationship", emptyToNull(payload.subscriberRelationship));
  setIfDefined(body, "coverage_start", blankToNull(payload.coverageStart));
  setIfDefined(body, "coverage_end", blankToNull(payload.coverageEnd));
  setIfDefined(body, "is_primary", payload.isPrimary);
  setIfDefined(body, "status", payload.status);
  return body;
}

function toAuthorization(dto: AuthorizationDto): InsuranceAuthorization {
  return {
    id: dto.id,
    policyId: dto.policy_id,
    patientId: dto.patient_id,
    patientName: fullName(dto.patient ?? dto.policy?.patient),
    patientMrn: dto.patient?.medical_record_number ?? dto.policy?.patient?.medical_record_number ?? "—",
    appointmentId: dto.appointment_id ?? undefined,
    visitId: dto.visit_id ?? undefined,
    visitReference: dto.visit_reference ?? undefined,
    authorizationNumber: dto.authorization_number ?? undefined,
    serviceType: dto.service_type,
    status: dto.status,
    requestedAt: dto.requested_at ?? undefined,
    approvedAt: dto.approved_at ?? undefined,
    expiresAt: dto.expires_at ?? undefined,
    notes: dto.notes ?? undefined,
    createdAt: dto.created_at,
    updatedAt: dto.updated_at,
  };
}

function toAuthorizationPayload(payload: Partial<InsuranceAuthorizationPayload>) {
  return {
    policy_id: payload.policyId,
    patient_id: payload.patientId,
    appointment_id: payload.appointmentId || null,
    visit_id: payload.visitId || null,
    authorization_number: emptyToNull(payload.authorizationNumber),
    service_type: payload.serviceType,
    status: payload.status,
    requested_at: payload.requestedAt || null,
    approved_at: payload.approvedAt || null,
    expires_at: payload.expiresAt || null,
    notes: emptyToNull(payload.notes),
  };
}

function toAuthorizationUpdatePayload(
  payload: InsuranceAuthorizationUpdatePayload,
): AuthorizationUpdateDto {
  const body: AuthorizationUpdateDto = {};
  setIfDefined(body, "authorization_number", emptyToNull(payload.authorizationNumber));
  setIfDefined(body, "service_type", payload.serviceType);
  setIfDefined(body, "status", payload.status);
  setIfDefined(body, "requested_at", blankToNull(payload.requestedAt));
  setIfDefined(body, "approved_at", blankToNull(payload.approvedAt));
  setIfDefined(body, "expires_at", blankToNull(payload.expiresAt));
  setIfDefined(body, "notes", emptyToNull(payload.notes));
  return body;
}

function toClaim(dto: ClaimDto): Claim {
  return {
    id: dto.id,
    claimNumber: dto.claim_number,
    patientId: dto.patient_id,
    patientName: fullName(dto.patient),
    patientMrn: dto.patient?.medical_record_number ?? "—",
    policyId: dto.policy_id,
    providerId: dto.provider_id,
    providerName: dto.provider?.name ?? dto.policy?.provider?.name ?? translateStatic("common.unknownPayer"),
    payerId: dto.provider?.payer_id ?? dto.policy?.provider?.payer_id ?? undefined,
    appointmentId: dto.appointment_id ?? undefined,
    appointmentReference: dto.appointment_reference ?? undefined,
    visitId: dto.visit_id ?? undefined,
    visitReference: dto.visit_reference ?? undefined,
    authorizationId: dto.authorization_id ?? undefined,
    authorizationNumber: dto.authorization?.authorization_number ?? undefined,
    status: dto.status,
    serviceDate: dto.service_date ?? undefined,
    diagnosisCode: dto.diagnosis_code ?? undefined,
    procedureCode: dto.procedure_code ?? undefined,
    billedAmount: toNumber(dto.billed_amount),
    allowedAmount: toNumber(dto.allowed_amount),
    payerPaidAmount: toNumber(dto.payer_paid_amount),
    patientResponsibilityAmount: toNumber(dto.patient_responsibility_amount),
    deductibleAmount: toNumber(dto.deductible_amount),
    copayAmount: toNumber(dto.copay_amount),
    coinsuranceAmount: toNumber(dto.coinsurance_amount),
    denialReason: dto.denial_reason ?? undefined,
    submittedAt: dto.submitted_at ?? undefined,
    adjudicatedAt: dto.adjudicated_at ?? undefined,
    notes: dto.notes ?? undefined,
    createdAt: dto.created_at,
    updatedAt: dto.updated_at,
  };
}

function toClaimPayload(payload: Partial<ClaimPayload>) {
  return {
    patient_id: payload.patientId,
    policy_id: payload.policyId,
    provider_id: payload.providerId || null,
    appointment_id: payload.appointmentId || null,
    visit_id: payload.visitId || null,
    authorization_id: payload.authorizationId || null,
    status: payload.status,
    service_date: payload.serviceDate || null,
    diagnosis_code: emptyToNull(payload.diagnosisCode),
    procedure_code: emptyToNull(payload.procedureCode),
    billed_amount: payload.billedAmount,
    allowed_amount: payload.allowedAmount,
    payer_paid_amount: payload.payerPaidAmount,
    patient_responsibility_amount: payload.patientResponsibilityAmount,
    deductible_amount: payload.deductibleAmount,
    copay_amount: payload.copayAmount,
    coinsurance_amount: payload.coinsuranceAmount,
    denial_reason: emptyToNull(payload.denialReason),
    submitted_at: payload.submittedAt || null,
    adjudicated_at: payload.adjudicatedAt || null,
    notes: emptyToNull(payload.notes),
  };
}

function toClaimUpdatePayload(payload: ClaimUpdatePayload): ClaimUpdateDto {
  const body: ClaimUpdateDto = {};
  setIfDefined(body, "policy_id", blankToNull(payload.policyId));
  setIfDefined(body, "provider_id", blankToNull(payload.providerId));
  setIfDefined(body, "appointment_id", blankToNull(payload.appointmentId));
  setIfDefined(body, "visit_id", blankToNull(payload.visitId));
  setIfDefined(body, "authorization_id", blankToNull(payload.authorizationId));
  setIfDefined(body, "status", payload.status);
  setIfDefined(body, "service_date", blankToNull(payload.serviceDate));
  setIfDefined(body, "diagnosis_code", emptyToNull(payload.diagnosisCode));
  setIfDefined(body, "procedure_code", emptyToNull(payload.procedureCode));
  setIfDefined(body, "billed_amount", payload.billedAmount);
  setIfDefined(body, "allowed_amount", payload.allowedAmount);
  setIfDefined(body, "payer_paid_amount", payload.payerPaidAmount);
  setIfDefined(body, "patient_responsibility_amount", payload.patientResponsibilityAmount);
  setIfDefined(body, "deductible_amount", payload.deductibleAmount);
  setIfDefined(body, "copay_amount", payload.copayAmount);
  setIfDefined(body, "coinsurance_amount", payload.coinsuranceAmount);
  setIfDefined(body, "denial_reason", emptyToNull(payload.denialReason));
  setIfDefined(body, "submitted_at", blankToNull(payload.submittedAt));
  setIfDefined(body, "adjudicated_at", blankToNull(payload.adjudicatedAt));
  setIfDefined(body, "notes", emptyToNull(payload.notes));
  return body;
}

function toClaimStatusPayload(payload: ClaimStatusPayload) {
  return {
    status: payload.status,
    denial_reason: emptyToNull(payload.denialReason),
    notes: emptyToNull(payload.notes),
    allowed_amount: payload.allowedAmount,
    payer_paid_amount: payload.payerPaidAmount,
    deductible_amount: payload.deductibleAmount,
    copay_amount: payload.copayAmount,
    coinsurance_amount: payload.coinsuranceAmount,
  };
}

function toAuditEvent(dto: AuditEventDto): InsuranceAuditEvent {
  return {
    id: dto.id,
    actorId: dto.actor_id ?? undefined,
    actorName: dto.actor?.full_name ?? undefined,
    entityType: dto.entity_type,
    entityId: dto.entity_id ?? undefined,
    action: dto.action,
    patientId: dto.patient_id ?? undefined,
    claimId: dto.claim_id ?? undefined,
    policyId: dto.policy_id ?? undefined,
    details: dto.details ?? undefined,
    createdAt: dto.created_at,
  };
}

function toDashboard(dto: DashboardDto): InsuranceDashboard {
  return {
    totalClaims: dto.total_claims,
    pendingClaims: dto.pending_claims,
    submittedClaims: dto.submitted_claims,
    approvedClaims: dto.approved_claims,
    deniedClaims: dto.denied_claims,
    partiallyApprovedClaims: dto.partially_approved_claims,
    totalBilledAmount: toNumber(dto.total_billed_amount),
    totalAllowedAmount: toNumber(dto.total_allowed_amount),
    totalPayerPaidAmount: toNumber(dto.total_payer_paid_amount),
    totalPatientResponsibilityAmount: toNumber(dto.total_patient_responsibility_amount),
    activePolicies: dto.active_policies,
    activeProviders: dto.active_providers,
    statusBreakdown: dto.status_breakdown,
    recentClaims: dto.recent_claims.map(toClaim),
  };
}

export const insuranceApi = {
  dashboard: () => apiGet<DashboardDto>(endpoints.insurance.dashboard).then(toDashboard),

  listProviders: async (params?: ProviderListParams) => {
    const data = await apiGet<ProviderDto[]>(endpoints.insurance.providers, {
      params: { ...pageToBackendParams(params), is_active: params?.isActive },
    });
    return toPaginated(data.map(toProvider), params);
  },

  getProvider: (id: string | number) =>
    apiGet<ProviderDto>(endpoints.insurance.provider(id)).then(toProvider),

  createProvider: (payload: InsuranceProviderPayload) =>
    apiPost<ProviderDto, ReturnType<typeof toProviderPayload>>(
      endpoints.insurance.providers,
      toProviderPayload(payload),
    ).then(toProvider),

  updateProvider: (id: string | number, payload: Partial<InsuranceProviderPayload>) =>
    apiPatch<ProviderDto, ReturnType<typeof toProviderPayload>>(
      endpoints.insurance.provider(id),
      toProviderPayload(payload),
    ).then(toProvider),

  deactivateProvider: (id: string | number) =>
    apiDelete<ProviderDto>(endpoints.insurance.provider(id)).then(toProvider),

  listPolicies: async (params?: PolicyListParams) => {
    const data = await apiGet<PolicyDto[]>(endpoints.insurance.policies, {
      params: {
        ...pageToBackendParams(params),
        patient_id: params?.patientId,
        provider_id: params?.providerId,
        status: params?.status,
        eligibility_status: params?.eligibilityStatus,
      },
    });
    return toPaginated(data.map(toPolicy), params);
  },

  getPolicy: (id: string | number) =>
    apiGet<PolicyDto>(endpoints.insurance.policy(id)).then(toPolicy),

  createPolicy: (payload: InsurancePolicyPayload) =>
    apiPost<PolicyDto, ReturnType<typeof toPolicyPayload>>(
      endpoints.insurance.policies,
      toPolicyPayload(payload),
    ).then(toPolicy),

  updatePolicy: (id: string | number, payload: InsurancePolicyUpdatePayload) =>
    apiPatch<PolicyDto, PolicyUpdateDto>(
      endpoints.insurance.policy(id),
      toPolicyUpdatePayload(payload),
    ).then(toPolicy),

  verifyEligibility: (id: string | number) =>
    apiPost<{ policy_id: ID; status: EligibilityStatus; checked_at: string; reference: string; notes?: string }>(
      endpoints.insurance.verifyEligibility(id),
    ),

  listAuthorizations: async (params?: AuthorizationListParams) => {
    const data = await apiGet<AuthorizationDto[]>(endpoints.insurance.authorizations, {
      params: {
        ...pageToBackendParams(params),
        patient_id: params?.patientId,
        policy_id: params?.policyId,
        status: params?.status,
      },
    });
    return toPaginated(data.map(toAuthorization), params);
  },

  createAuthorization: (payload: InsuranceAuthorizationPayload) =>
    apiPost<AuthorizationDto, ReturnType<typeof toAuthorizationPayload>>(
      endpoints.insurance.authorizations,
      toAuthorizationPayload(payload),
    ).then(toAuthorization),

  updateAuthorization: (id: string | number, payload: InsuranceAuthorizationUpdatePayload) =>
    apiPatch<AuthorizationDto, AuthorizationUpdateDto>(
      endpoints.insurance.authorization(id),
      toAuthorizationUpdatePayload(payload),
    ).then(toAuthorization),

  listClaims: async (params?: ClaimListParams) => {
    const data = await apiGet<ClaimDto[]>(endpoints.insurance.claims, {
      params: {
        ...pageToBackendParams(params),
        patient_id: params?.patientId,
        provider_id: params?.providerId,
        status: params?.status,
        appointment_id: params?.appointmentId,
        visit_id: params?.visitId,
      },
    });
    return toPaginated(data.map(toClaim), params);
  },

  getClaim: (id: string | number) =>
    apiGet<ClaimDto>(endpoints.insurance.claim(id)).then(toClaim),

  createClaim: (payload: ClaimPayload) =>
    apiPost<ClaimDto, ReturnType<typeof toClaimPayload>>(
      endpoints.insurance.claims,
      toClaimPayload(payload),
    ).then(toClaim),

  updateClaim: (id: string | number, payload: ClaimUpdatePayload) =>
    apiPatch<ClaimDto, ClaimUpdateDto>(
      endpoints.insurance.claim(id),
      toClaimUpdatePayload(payload),
    ).then(toClaim),

  submitClaim: (id: string | number) =>
    apiPost<ClaimDto>(endpoints.insurance.submitClaim(id)).then(toClaim),

  updateClaimStatus: (id: string | number, payload: ClaimStatusPayload) =>
    apiPost<ClaimDto, ReturnType<typeof toClaimStatusPayload>>(
      endpoints.insurance.claimStatus(id),
      toClaimStatusPayload(payload),
    ).then(toClaim),

  listAuditEvents: async (params?: AuditEventListParams) => {
    const data = await apiGet<AuditEventDto[]>(endpoints.insurance.auditEvents, {
      params: {
        ...pageToBackendParams(params),
        entity_type: params?.entityType,
        entity_id: params?.entityId,
        patient_id: params?.patientId,
        claim_id: params?.claimId,
        policy_id: params?.policyId,
      },
    });
    return toPaginated(data.map(toAuditEvent), params);
  },
};
