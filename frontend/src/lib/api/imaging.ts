import { type ID, type ListParams, type Paginated } from "@/types/common";
import {
  type CriticalFinding,
  type CriticalFindingAckPayload,
  type CriticalFindingFlagPayload,
  type CriticalFindingSummary,
  type ImagingAuditEvent,
  type ImagingDashboardSummary,
  type ImagingModality,
  type ImagingModalityCatalog,
  type ImagingOrder,
  type ImagingOrderCreatePayload,
  type ImagingOrderStatus,
  type ImagingOrderUpdatePayload,
  type ImagingPriority,
  type ImagingReportPayload,
  type ImagingSchedulePayload,
  type RadiologyReport,
} from "@/types/imaging";

import { apiDelete, apiGet, apiPatch, apiPost } from "./client";
import { endpoints } from "./endpoints";
import { type components } from "./generated";
import { clampBackendPageSize } from "./pagination";

export interface ImagingOrderListParams extends ListParams {
  patientId?: ID;
  visitId?: ID;
  status?: ImagingOrderStatus;
  priority?: ImagingPriority;
  modalityCode?: ImagingModality;
  critical?: "yes" | "open";
  scheduledFrom?: string;
  scheduledTo?: string;
}

export interface ImagingModalityListParams extends ListParams {
  isActive?: boolean;
}

export interface ImagingAuditEventListParams extends ListParams {
  entityType?: string;
  entityId?: string;
  patientId?: ID;
  orderId?: ID;
  reportId?: ID;
  criticalFindingId?: ID;
}

type PatientDto = components["schemas"]["ImagingPatientRead"];
type ModalityDto = components["schemas"]["ImagingModalityCatalogRead"];
type ReportDto = components["schemas"]["ImagingReportRead"];
type CriticalFindingDto = components["schemas"]["ImagingCriticalFindingRead"];
type OrderDto = components["schemas"]["ImagingOrderRead"];
type CriticalFindingSummaryDto = components["schemas"]["ImagingCriticalFindingSummary"];
type DashboardDto = components["schemas"]["ImagingDashboardRead"];
type AuditEventDto = components["schemas"]["ImagingAuditEventRead"];

function toNullable(value: string | undefined): string | null | undefined {
  if (value === undefined) return undefined;
  const trimmed = value.trim();
  return trimmed.length > 0 ? trimmed : null;
}

function pageToBackendParams(params?: ListParams) {
  const page = params?.page ?? 1;
  const pageSize = clampBackendPageSize(params?.pageSize ?? 25);
  return {
    q: params?.search || params?.q || undefined,
    skip: (page - 1) * pageSize,
    limit: pageSize,
  };
}

function toPaginated<T>(data: T[], params?: ListParams): Paginated<T> {
  const page = params?.page ?? 1;
  const pageSize = clampBackendPageSize(params?.pageSize ?? 25);
  const exactTotal = (page - 1) * pageSize + data.length;
  return {
    data,
    page,
    pageSize,
    total: data.length === pageSize ? exactTotal + 1 : exactTotal,
  };
}

function fullName(patient?: PatientDto | null): string {
  if (!patient) return "Unknown patient";
  return [patient.first_name, patient.middle_name, patient.last_name].filter(Boolean).join(" ");
}

function normalizeSex(value?: string | null): ImagingOrder["patientSex"] {
  if (value === "male" || value === "female" || value === "other" || value === "unknown") return value;
  return "unknown";
}

function normalizeOrderStatus(value: unknown): ImagingOrderStatus {
  if (
    value === "scheduled" ||
    value === "checked_in" ||
    value === "in_progress" ||
    value === "completed" ||
    value === "cancelled"
  ) {
    return value;
  }
  return "ordered";
}

function toPipelineRow(row: Record<string, unknown>): { status: ImagingOrderStatus; count: number } {
  const count = typeof row.count === "number" ? row.count : Number(row.count ?? 0);
  return {
    status: normalizeOrderStatus(row.status),
    count: Number.isFinite(count) ? count : 0,
  };
}

function toModality(dto: ModalityDto): ImagingModalityCatalog {
  return {
    id: dto.id,
    code: dto.code,
    name: dto.name,
    description: dto.description ?? undefined,
    isActive: dto.is_active,
    createdAt: dto.created_at,
    updatedAt: dto.updated_at,
  };
}

function toReport(dto: ReportDto): RadiologyReport {
  return {
    id: dto.id,
    orderId: dto.order_id,
    status: dto.status,
    radiologistId: dto.radiologist_id ?? undefined,
    radiologistName: dto.radiologist?.full_name,
    technique: dto.technique ?? undefined,
    findings: dto.findings ?? undefined,
    impression: dto.impression ?? undefined,
    recommendation: dto.recommendation ?? undefined,
    dictatedAt: dto.dictated_at ?? undefined,
    finalizedAt: dto.finalized_at ?? undefined,
  };
}

function toCriticalFinding(dto: CriticalFindingDto): CriticalFinding {
  return {
    id: dto.id,
    orderId: dto.order_id,
    reportId: dto.report_id ?? undefined,
    patientId: dto.patient_id,
    severity: dto.severity,
    finding: dto.finding,
    notifiedTo: dto.notified_to,
    notificationMethod: dto.notification_method,
    readBackConfirmed: dto.read_back_confirmed,
    communicatedAt: dto.communicated_at,
    communicatedById: dto.communicated_by_id,
    communicatedByName: dto.communicated_by?.full_name,
    acknowledgedAt: dto.acknowledged_at ?? undefined,
    acknowledgedById: dto.acknowledged_by_id ?? undefined,
    acknowledgedByName: dto.acknowledged_by?.full_name,
    notes: dto.notes ?? undefined,
  };
}

function toOrder(dto: OrderDto): ImagingOrder {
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
    orderingProviderId: dto.ordering_provider_id,
    orderingProviderName: dto.ordering_provider?.full_name ?? "Unknown provider",
    departmentName: dto.department?.name,
    modalityId: dto.modality_id ?? undefined,
    modalityCode: dto.modality_code,
    modalityName: dto.modality_name,
    assignedRadiologistId: dto.assigned_radiologist_id ?? undefined,
    assignedRadiologistName: dto.assigned_radiologist?.full_name,
    technologistId: dto.technologist_id ?? undefined,
    technologistName: dto.technologist?.full_name,
    status: dto.status,
    priority: dto.priority,
    bodyPart: dto.body_part,
    studyDescription: dto.study_description,
    clinicalIndication: dto.clinical_indication ?? undefined,
    hasCriticalFinding: dto.has_critical_finding,
    orderedAt: dto.ordered_at,
    scheduledStartAt: dto.scheduled_start_at ?? undefined,
    scheduledEndAt: dto.scheduled_end_at ?? undefined,
    checkedInAt: dto.checked_in_at ?? undefined,
    startedAt: dto.started_at ?? undefined,
    completedAt: dto.completed_at ?? undefined,
    cancelledAt: dto.cancelled_at ?? undefined,
    cancelReason: dto.cancel_reason ?? undefined,
    report: dto.report ? toReport(dto.report) : undefined,
    criticalFindings: (dto.critical_findings ?? []).map(toCriticalFinding),
  };
}

function toOrderPayload(payload: ImagingOrderCreatePayload) {
  return {
    patient_id: payload.patientId,
    visit_id: payload.visitId ?? null,
    ordering_provider_id: payload.orderingProviderId ?? null,
    department_id: payload.departmentId ?? null,
    modality_code: payload.modalityCode,
    priority: payload.priority,
    body_part: payload.bodyPart,
    study_description: payload.studyDescription,
    clinical_indication: toNullable(payload.clinicalIndication),
    ordered_at: payload.orderedAt ?? null,
  };
}

function toOrderUpdatePayload(payload: ImagingOrderUpdatePayload) {
  return {
    ordering_provider_id: payload.orderingProviderId,
    department_id: payload.departmentId,
    assigned_radiologist_id: payload.assignedRadiologistId,
    technologist_id: payload.technologistId,
    priority: payload.priority,
    body_part: payload.bodyPart,
    study_description: payload.studyDescription,
    clinical_indication: payload.clinicalIndication,
  };
}

function toSchedulePayload(payload: ImagingSchedulePayload) {
  return {
    scheduled_start_at: payload.scheduledStartAt,
    scheduled_end_at: payload.scheduledEndAt ?? null,
    assigned_radiologist_id: payload.assignedRadiologistId ?? null,
    technologist_id: payload.technologistId ?? null,
  };
}

function toReportPayload(payload: ImagingReportPayload) {
  return {
    radiologist_id: payload.radiologistId ?? null,
    technique: toNullable(payload.technique),
    findings: payload.findings,
    impression: payload.impression,
    recommendation: toNullable(payload.recommendation),
  };
}

function toCriticalPayload(payload: CriticalFindingFlagPayload) {
  return {
    severity: payload.severity,
    finding: payload.finding,
    notified_to: payload.notifiedTo,
    notification_method: payload.notificationMethod,
    read_back_confirmed: payload.readBackConfirmed,
    notes: toNullable(payload.notes),
  };
}

function orderListParams(params?: ImagingOrderListParams) {
  return {
    ...pageToBackendParams(params),
    patient_id: params?.patientId,
    visit_id: params?.visitId,
    status: params?.status,
    priority: params?.priority,
    modality_code: params?.modalityCode,
    critical: params?.critical,
    scheduled_from: params?.scheduledFrom,
    scheduled_to: params?.scheduledTo,
  };
}

export const imagingApi = {
  dashboard: async (): Promise<ImagingDashboardSummary> => {
    const dto = await apiGet<DashboardDto>(endpoints.imaging.dashboard);
    return {
      ordersOpen: dto.orders_open,
      scheduledToday: dto.scheduled_today,
      checkedIn: dto.checked_in,
      inProgress: dto.in_progress,
      awaitingReport: dto.awaiting_report,
      completedToday: dto.completed_today,
      criticalOpen: dto.critical_open,
      avgTurnaroundMinutes: dto.avg_turnaround_minutes,
      pipeline: dto.pipeline.map(toPipelineRow),
    };
  },

  listModalities: async (params?: ImagingModalityListParams) => {
    const data = await apiGet<ModalityDto[]>(endpoints.imaging.modalities, {
      params: { ...pageToBackendParams(params), is_active: params?.isActive },
    });
    return toPaginated(data.map(toModality), params);
  },

  createOrder: (payload: ImagingOrderCreatePayload) =>
    apiPost<OrderDto, ReturnType<typeof toOrderPayload>>(
      endpoints.imaging.orders,
      toOrderPayload(payload),
    ).then(toOrder),

  listOrders: async (params?: ImagingOrderListParams) => {
    const data = await apiGet<OrderDto[]>(endpoints.imaging.orders, {
      params: orderListParams(params),
    });
    return toPaginated(data.map(toOrder), params);
  },

  getOrder: (id: ID) => apiGet<OrderDto>(endpoints.imaging.order(id)).then(toOrder),

  updateOrder: (id: ID, payload: ImagingOrderUpdatePayload) =>
    apiPatch<OrderDto, ReturnType<typeof toOrderUpdatePayload>>(
      endpoints.imaging.order(id),
      toOrderUpdatePayload(payload),
    ).then(toOrder),

  scheduleOrder: (id: ID, payload: ImagingSchedulePayload) =>
    apiPost<OrderDto, ReturnType<typeof toSchedulePayload>>(
      endpoints.imaging.schedule(id),
      toSchedulePayload(payload),
    ).then(toOrder),

  checkIn: (id: ID) =>
    apiPost<OrderDto, { checked_in_at: string | null }>(endpoints.imaging.checkIn(id), {
      checked_in_at: null,
    }).then(toOrder),

  startStudy: (id: ID) =>
    apiPost<OrderDto, { started_at: string | null }>(endpoints.imaging.start(id), {
      started_at: null,
    }).then(toOrder),

  completeStudy: (id: ID) =>
    apiPost<OrderDto, { completed_at: string | null }>(endpoints.imaging.complete(id), {
      completed_at: null,
    }).then(toOrder),

  saveReport: (id: ID, payload: ImagingReportPayload) =>
    apiPost<OrderDto, ReturnType<typeof toReportPayload>>(
      endpoints.imaging.report(id),
      toReportPayload(payload),
    ).then(toOrder),

  finalizeReport: (id: ID, payload: ImagingReportPayload) =>
    apiPost<OrderDto, ReturnType<typeof toReportPayload>>(
      endpoints.imaging.finalizeReport(id),
      toReportPayload(payload),
    ).then(toOrder),

  recordCriticalFinding: (id: ID, payload: CriticalFindingFlagPayload) =>
    apiPost<OrderDto, ReturnType<typeof toCriticalPayload>>(
      endpoints.imaging.criticalFindingsForOrder(id),
      toCriticalPayload(payload),
    ).then(toOrder),

  acknowledgeCritical: (id: ID, payload?: CriticalFindingAckPayload) =>
    apiPost<CriticalFindingDto, { notes?: string | null }>(
      endpoints.imaging.acknowledgeCritical(id),
      { notes: toNullable(payload?.notes) ?? null },
    ).then(toCriticalFinding),

  cancelOrder: (id: ID, reason: string) =>
    apiPost<OrderDto, { reason: string }>(endpoints.imaging.cancel(id), { reason }).then(toOrder),

  criticalFindings: async (acknowledged?: boolean): Promise<CriticalFindingSummary[]> => {
    const data = await apiGet<CriticalFindingSummaryDto[]>(endpoints.imaging.criticalFindings, {
      params: { acknowledged },
    });
    return data.map((item) => ({
      findingId: item.finding_id,
      orderId: item.order_id,
      orderNumber: item.order_number,
      patientId: item.patient_id,
      patientName: item.patient_name,
      patientMrn: item.patient_mrn,
      modalityCode: item.modality_code,
      bodyPart: item.body_part,
      severity: item.severity,
      finding: item.finding,
      notifiedTo: item.notified_to,
      communicatedAt: item.communicated_at,
      acknowledged: item.acknowledged,
      acknowledgedAt: item.acknowledged_at ?? undefined,
      radiologistName: item.radiologist_name ?? undefined,
      orderingProviderName: item.ordering_provider_name,
    }));
  },

  patientHistory: async (patientId: ID) => {
    const data = await apiGet<OrderDto[]>(endpoints.imaging.patientHistory(patientId));
    return data.map(toOrder);
  },

  auditEvents: async (params?: ImagingAuditEventListParams) => {
    const data = await apiGet<AuditEventDto[]>(endpoints.imaging.auditEvents, {
      params: {
        ...pageToBackendParams(params),
        entity_type: params?.entityType,
        entity_id: params?.entityId,
        patient_id: params?.patientId,
        order_id: params?.orderId,
        report_id: params?.reportId,
        critical_finding_id: params?.criticalFindingId,
      },
    });
    return toPaginated(
      data.map<ImagingAuditEvent>((event) => ({
        id: event.id,
        actorId: event.actor_id ?? undefined,
        entityType: event.entity_type,
        entityId: event.entity_id ?? undefined,
        action: event.action,
        patientId: event.patient_id ?? undefined,
        orderId: event.order_id ?? undefined,
        reportId: event.report_id ?? undefined,
        criticalFindingId: event.critical_finding_id ?? undefined,
        details: event.details ?? undefined,
        createdAt: event.created_at,
      })),
      params,
    );
  },

  deactivateModality: (id: ID) => apiDelete<ModalityDto>(endpoints.imaging.modality(id)).then(toModality),
};
