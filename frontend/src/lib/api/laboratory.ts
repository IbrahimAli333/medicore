import { type ID, type ListParams, type Paginated } from "@/types/common";
import {
  type CriticalResultSummary,
  type LabAuditEvent,
  type LabCatalogPayload,
  type LabCriticalAcknowledgePayload,
  type LabDashboardSummary,
  type LabOrder,
  type LabOrderCreatePayload,
  type LabOrderStatus,
  type LabOrderUpdatePayload,
  type LabPriority,
  type LabResult,
  type LabResultEntryPayload,
  type LabSpecimenCollectPayload,
  type LabSpecimenReceivePayload,
  type LabTest,
  type LabTestCatalog,
  type ResultFlag,
} from "@/types/laboratory";

import { apiDelete, apiGet, apiPatch, apiPost } from "./client";
import { endpoints } from "./endpoints";
import { type components } from "./generated";

export const LAB_LIST_DEFAULT_LIMIT = 50;
export const LAB_WORKLIST_LIMIT = 100;
export const LAB_LIST_MAX_LIMIT = 200;

export interface LabOrderListParams extends ListParams {
  patientId?: ID;
  visitId?: ID;
  status?: LabOrderStatus;
  priority?: LabPriority;
  panelCode?: string;
  critical?: "yes" | "ack";
  requestedFrom?: string;
  requestedTo?: string;
}

export interface LabCatalogListParams extends ListParams {
  panelCode?: string;
  isActive?: boolean;
}

export interface LabAuditEventListParams extends ListParams {
  entityType?: string;
  entityId?: string;
  patientId?: ID;
  orderId?: ID;
  resultId?: ID;
}

type LabCatalogDto = components["schemas"]["LabTestCatalogRead"];
type PatientDto = components["schemas"]["LabPatientRead"];
type LabOrderTestDto = components["schemas"]["LabOrderTestRead"];
type ResultDto = components["schemas"]["LabResultRead"];
type LabOrderDto = components["schemas"]["LabOrderRead"];
type CriticalSummaryDto = components["schemas"]["CriticalResultSummary"];
type DashboardDto = components["schemas"]["LabDashboardRead"];
type AuditEventDto = components["schemas"]["LabAuditEventRead"];

function toNumber(value: number | string | null | undefined): number | undefined {
  if (value == null) return undefined;
  const parsed = Number(value);
  return Number.isFinite(parsed) ? parsed : undefined;
}

function toNullable(value: string | undefined): string | null | undefined {
  if (value === undefined) return undefined;
  const trimmed = value.trim();
  return trimmed.length > 0 ? trimmed : null;
}

function labPipelineItem(item: Record<string, unknown>): { status: LabOrderStatus; count: number } {
  return {
    status: item.status as LabOrderStatus,
    count: Number(item.count ?? 0),
  };
}

function criticalFlag(value: ResultFlag): Extract<ResultFlag, "critical_low" | "critical_high"> {
  return value === "critical_low" ? "critical_low" : "critical_high";
}

function fullName(patient?: PatientDto | null): string {
  if (!patient) return "Unknown patient";
  return [patient.first_name, patient.middle_name, patient.last_name].filter(Boolean).join(" ");
}

function normalizeSex(value?: string | null): LabOrder["patientSex"] {
  if (value === "male" || value === "female" || value === "other" || value === "unknown") return value;
  return "unknown";
}

function boundedPositiveInt(value: unknown, fallback: number, max?: number): number {
  const parsed = Number(value);
  if (!Number.isFinite(parsed)) return fallback;
  const integer = Math.floor(parsed);
  if (integer < 1) return fallback;
  return max ? Math.min(integer, max) : integer;
}

function normalizedListParams(params?: ListParams) {
  const pageSize = boundedPositiveInt(
    params?.pageSize ?? params?.limit,
    LAB_LIST_DEFAULT_LIMIT,
    LAB_LIST_MAX_LIMIT,
  );
  const pageFromSkip =
    typeof params?.skip === "number" && params.skip >= 0
      ? Math.floor(params.skip / pageSize) + 1
      : undefined;
  return {
    page: boundedPositiveInt(params?.page, pageFromSkip ?? 1),
    pageSize,
  };
}

function pageToBackendParams(params?: ListParams) {
  const { page, pageSize } = normalizedListParams(params);
  return {
    q: params?.search || params?.q || undefined,
    skip: (page - 1) * pageSize,
    limit: pageSize,
  };
}

function toPaginated<T>(data: T[], params?: ListParams): Paginated<T> {
  const { page, pageSize } = normalizedListParams(params);
  const exactTotal = (page - 1) * pageSize + data.length;
  return {
    data,
    page,
    pageSize,
    total: data.length === pageSize ? exactTotal + 1 : exactTotal,
  };
}

function toCatalog(dto: LabCatalogDto): LabTestCatalog {
  return {
    id: dto.id,
    code: dto.code,
    name: dto.name,
    loinc: dto.loinc ?? undefined,
    panelCode: dto.panel_code,
    panelName: dto.panel_name,
    specimenType: dto.specimen_type,
    defaultContainer: dto.default_container ?? undefined,
    unit: dto.unit ?? undefined,
    referenceLow: toNumber(dto.reference_low),
    referenceHigh: toNumber(dto.reference_high),
    criticalLow: toNumber(dto.critical_low),
    criticalHigh: toNumber(dto.critical_high),
    referenceText: dto.reference_text ?? undefined,
    turnaroundMinutes: dto.turnaround_minutes,
    isActive: dto.is_active,
    createdAt: dto.created_at,
    updatedAt: dto.updated_at,
  };
}

function toLabTest(dto: LabOrderTestDto): LabTest {
  return {
    id: dto.id,
    catalogTestId: dto.catalog_test_id ?? undefined,
    code: dto.test_code,
    name: dto.test_name,
    unit: dto.unit ?? undefined,
    referenceLow: toNumber(dto.reference_low),
    referenceHigh: toNumber(dto.reference_high),
    criticalLow: toNumber(dto.critical_low),
    criticalHigh: toNumber(dto.critical_high),
    referenceText: dto.reference_text ?? undefined,
  };
}

function toResult(dto: ResultDto): LabResult {
  const test = dto.order_test;
  const ack = dto.critical_acknowledgement;
  return {
    id: dto.id,
    orderId: dto.order_id,
    orderTestId: dto.order_test_id,
    testCode: test?.test_code ?? "",
    testName: test?.test_name ?? "Unknown test",
    value: dto.value,
    unit: test?.unit ?? undefined,
    flag: dto.flag,
    referenceLow: toNumber(test?.reference_low),
    referenceHigh: toNumber(test?.reference_high),
    referenceText: test?.reference_text ?? undefined,
    enteredAt: dto.entered_at,
    enteredById: dto.entered_by_id ?? undefined,
    enteredByName: dto.entered_by?.full_name,
    verifiedAt: dto.verified_at ?? undefined,
    verifiedById: dto.verified_by_id ?? undefined,
    verifiedByName: dto.verified_by?.full_name,
    criticalAck: ack
      ? {
          id: ack.id,
          acknowledgedAt: ack.acknowledged_at,
          acknowledgedById: ack.acknowledged_by_id,
          acknowledgedByName: ack.acknowledged_by?.full_name ?? "Laboratory user",
          notifiedTo: ack.notified_to,
          notes: ack.notes ?? undefined,
        }
      : undefined,
    methodology: dto.methodology ?? undefined,
  };
}

function toOrder(dto: LabOrderDto): LabOrder {
  return {
    id: dto.id,
    orderNumber: dto.order_number,
    patientId: dto.patient_id,
    patientName: fullName(dto.patient),
    patientMrn: dto.patient?.medical_record_number ?? "-",
    patientDob: dto.patient?.date_of_birth ?? undefined,
    patientSex: normalizeSex(dto.patient?.gender),
    visitId: dto.visit_id ?? undefined,
    encounterNumber: dto.visit?.id,
    orderedById: dto.ordering_provider_id,
    orderedByName: dto.ordering_provider?.full_name ?? "Unknown provider",
    departmentName: dto.department?.name,
    status: dto.status,
    priority: dto.priority,
    panelCode: dto.panel_code,
    panelName: dto.panel_name,
    tests: (dto.tests ?? []).map(toLabTest),
    clinicalNote: dto.clinical_note ?? undefined,
    hasCriticalResult: dto.has_critical_result,
    requestedAt: dto.requested_at,
    collectedAt: dto.collected_at ?? dto.specimen?.collected_at ?? undefined,
    reportedAt: dto.reported_at ?? undefined,
    specimen: dto.specimen
      ? {
          id: dto.specimen.id,
          accessionNumber: dto.specimen.accession_number,
          orderId: dto.specimen.order_id,
          type: dto.specimen.specimen_type,
          container: dto.specimen.container ?? undefined,
          source: dto.specimen.source ?? undefined,
          collectedAt: dto.specimen.collected_at ?? undefined,
          collectedById: dto.specimen.collected_by_id ?? undefined,
          receivedAt: dto.specimen.received_at ?? undefined,
          receivedById: dto.specimen.received_by_id ?? undefined,
          status: dto.specimen.status,
          conditions: dto.specimen.conditions ?? undefined,
        }
      : undefined,
    results: (dto.results ?? []).map(toResult),
  };
}

function toCatalogPayload(payload: LabCatalogPayload) {
  return {
    code: payload.code,
    name: payload.name,
    loinc: toNullable(payload.loinc),
    panel_code: payload.panelCode,
    panel_name: payload.panelName,
    specimen_type: payload.specimenType,
    default_container: toNullable(payload.defaultContainer),
    unit: toNullable(payload.unit),
    reference_low: payload.referenceLow ?? null,
    reference_high: payload.referenceHigh ?? null,
    critical_low: payload.criticalLow ?? null,
    critical_high: payload.criticalHigh ?? null,
    reference_text: toNullable(payload.referenceText),
    turnaround_minutes: payload.turnaroundMinutes ?? 60,
    is_active: payload.isActive ?? true,
  };
}

function toOrderPayload(payload: LabOrderCreatePayload) {
  return {
    patient_id: payload.patientId,
    visit_id: payload.visitId ?? null,
    ordering_provider_id: payload.orderingProviderId ?? null,
    department_id: payload.departmentId ?? null,
    priority: payload.priority,
    panel_code: payload.panelCode,
    panel_name: payload.panelName,
    clinical_note: toNullable(payload.clinicalNote),
    requested_at: payload.requestedAt ?? null,
    tests: payload.tests.map((test) => ({
      catalog_test_id: test.catalogTestId ?? null,
      test_code: test.testCode ?? null,
      test_name: test.testName ?? null,
      loinc: test.loinc ?? null,
      unit: test.unit ?? null,
      reference_low: test.referenceLow ?? null,
      reference_high: test.referenceHigh ?? null,
      critical_low: test.criticalLow ?? null,
      critical_high: test.criticalHigh ?? null,
      reference_text: test.referenceText ?? null,
    })),
  };
}

function toOrderUpdatePayload(payload: LabOrderUpdatePayload) {
  return {
    ordering_provider_id: payload.orderingProviderId,
    department_id: payload.departmentId,
    priority: payload.priority,
    clinical_note: payload.clinicalNote,
  };
}

function toCollectPayload(payload: LabSpecimenCollectPayload) {
  return {
    specimen_type: payload.specimenType,
    container: toNullable(payload.container),
    source: toNullable(payload.source),
    collected_at: payload.collectedAt ?? null,
    conditions: payload.conditions ?? [],
  };
}

function toReceivePayload(payload?: LabSpecimenReceivePayload) {
  return {
    received_at: payload?.receivedAt ?? null,
    conditions: payload?.conditions ?? [],
  };
}

function toResultsPayload(results: LabResultEntryPayload[]) {
  return {
    results: results.map((result) => ({
      order_test_id: result.orderTestId ?? null,
      test_code: result.testCode ?? null,
      value: result.value,
      methodology: toNullable(result.methodology),
      notes: toNullable(result.notes),
    })),
  };
}

function orderListParams(params?: LabOrderListParams) {
  return {
    ...pageToBackendParams(params),
    patient_id: params?.patientId,
    visit_id: params?.visitId,
    status: params?.status,
    priority: params?.priority,
    panel_code: params?.panelCode,
    critical: params?.critical,
    requested_from: params?.requestedFrom,
    requested_to: params?.requestedTo,
  };
}

function catalogListParams(params?: LabCatalogListParams) {
  return {
    ...pageToBackendParams(params),
    panel_code: params?.panelCode,
    is_active: params?.isActive,
  };
}

export const laboratoryApi = {
  dashboard: async (): Promise<LabDashboardSummary> => {
    const dto = await apiGet<DashboardDto>(endpoints.laboratory.dashboard);
    return {
      ordersOpen: dto.orders_open,
      ordersStat: dto.orders_stat,
      awaitingCollection: dto.awaiting_collection,
      awaitingResult: dto.awaiting_result,
      awaitingVerification: dto.awaiting_verification,
      criticalUnacknowledged: dto.critical_unacknowledged,
      avgTurnaroundMinutes: dto.avg_turnaround_minutes,
      pipeline: dto.pipeline.map(labPipelineItem),
    };
  },

  listCatalog: async (params?: LabCatalogListParams) => {
    const data = await apiGet<LabCatalogDto[]>(endpoints.laboratory.catalog, {
      params: catalogListParams(params),
    });
    return toPaginated(data.map(toCatalog), params);
  },

  createCatalogItem: (payload: LabCatalogPayload) =>
    apiPost<LabCatalogDto, ReturnType<typeof toCatalogPayload>>(
      endpoints.laboratory.catalog,
      toCatalogPayload(payload),
    ).then(toCatalog),

  updateCatalogItem: (id: ID, payload: Partial<LabCatalogPayload>) =>
    apiPatch<LabCatalogDto, Partial<ReturnType<typeof toCatalogPayload>>>(
      endpoints.laboratory.catalogItem(id),
      toCatalogPayload(payload as LabCatalogPayload),
    ).then(toCatalog),

  deactivateCatalogItem: (id: ID) => apiDelete<LabCatalogDto>(endpoints.laboratory.catalogItem(id)).then(toCatalog),

  listOrders: async (params?: LabOrderListParams) => {
    const data = await apiGet<LabOrderDto[]>(endpoints.laboratory.orders, {
      params: orderListParams(params),
    });
    return toPaginated(data.map(toOrder), params);
  },

  createOrder: (payload: LabOrderCreatePayload) =>
    apiPost<LabOrderDto, ReturnType<typeof toOrderPayload>>(
      endpoints.laboratory.orders,
      toOrderPayload(payload),
    ).then(toOrder),

  getOrder: (id: ID) => apiGet<LabOrderDto>(endpoints.laboratory.order(id)).then(toOrder),

  updateOrder: (id: ID, payload: LabOrderUpdatePayload) =>
    apiPatch<LabOrderDto, ReturnType<typeof toOrderUpdatePayload>>(
      endpoints.laboratory.order(id),
      toOrderUpdatePayload(payload),
    ).then(toOrder),

  collectSpecimen: (id: ID, payload: LabSpecimenCollectPayload) =>
    apiPost<LabOrderDto, ReturnType<typeof toCollectPayload>>(
      endpoints.laboratory.collect(id),
      toCollectPayload(payload),
    ).then(toOrder),

  receiveSpecimen: (id: ID, payload?: LabSpecimenReceivePayload) =>
    apiPost<LabOrderDto, ReturnType<typeof toReceivePayload>>(
      endpoints.laboratory.receive(id),
      toReceivePayload(payload),
    ).then(toOrder),

  startProcessing: (id: ID) => apiPost<LabOrderDto>(endpoints.laboratory.process(id)).then(toOrder),

  enterResults: (id: ID, results: LabResultEntryPayload[]) =>
    apiPost<LabOrderDto, ReturnType<typeof toResultsPayload>>(
      endpoints.laboratory.results(id),
      toResultsPayload(results),
    ).then(toOrder),

  acknowledgeCritical: (id: ID, payload: LabCriticalAcknowledgePayload) =>
    apiPost<ResultDto, { notified_to: string; notes?: string }>(
      endpoints.laboratory.acknowledgeCritical(id),
      { notified_to: payload.notifiedTo, notes: toNullable(payload.notes) ?? undefined },
    ).then(toResult),

  verifyOrder: (id: ID) => apiPost<LabOrderDto>(endpoints.laboratory.verify(id)).then(toOrder),

  cancelOrder: (id: ID, reason: string) =>
    apiPost<LabOrderDto, { reason: string }>(endpoints.laboratory.cancel(id), { reason }).then(toOrder),

  criticalResults: async (): Promise<CriticalResultSummary[]> => {
    const data = await apiGet<CriticalSummaryDto[]>(endpoints.laboratory.criticalResults);
    return data.map((item) => ({
      orderId: item.order_id,
      orderNumber: item.order_number,
      patientId: item.patient_id,
      patientName: item.patient_name,
      patientMrn: item.patient_mrn,
      resultId: item.result_id,
      testCode: item.test_code,
      testName: item.test_name,
      value: item.value,
      unit: item.unit ?? undefined,
      flag: criticalFlag(item.flag),
      resultedAt: item.resulted_at,
      acknowledged: item.acknowledged,
      acknowledgedAt: item.acknowledged_at ?? undefined,
      acknowledgedByName: item.acknowledged_by_name ?? undefined,
      orderingProviderName: item.ordering_provider_name,
    }));
  },

  patientHistory: async (patientId: ID) => {
    const data = await apiGet<LabOrderDto[]>(endpoints.laboratory.patientHistory(patientId));
    return data.map(toOrder);
  },

  auditEvents: async (params?: LabAuditEventListParams) => {
    const data = await apiGet<AuditEventDto[]>(endpoints.laboratory.auditEvents, {
      params: {
        ...pageToBackendParams(params),
        entity_type: params?.entityType,
        entity_id: params?.entityId,
        patient_id: params?.patientId,
        order_id: params?.orderId,
        result_id: params?.resultId,
      },
    });
    return toPaginated(
      data.map<LabAuditEvent>((event) => ({
        id: event.id,
        actorId: event.actor_id ?? undefined,
        entityType: event.entity_type,
        entityId: event.entity_id ?? undefined,
        action: event.action,
        patientId: event.patient_id ?? undefined,
        orderId: event.order_id ?? undefined,
        specimenId: event.specimen_id ?? undefined,
        resultId: event.result_id ?? undefined,
        details: event.details ?? undefined,
        createdAt: event.created_at,
      })),
      params,
    );
  },
};
