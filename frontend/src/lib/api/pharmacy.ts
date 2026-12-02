import { type ID, type ListParams, type Paginated } from "@/types/common";
import {
  type MedicationAdministration,
  type MedicationCatalogItem,
  type MedicationCatalogPayload,
  type MedicationDispense,
  type MedicationOrder,
  type MedicationOrderCreatePayload,
  type MedicationOrderStatus,
  type MedicationOrderUpdatePayload,
  type MedicationPriority,
  type MedicationWarning,
  type MedicationWarningType,
  type PharmacyAdministrationPayload,
  type PharmacyAuditEvent,
  type PharmacyDashboardSummary,
  type PharmacyDispensePayload,
  type PharmacyWarningAckPayload,
  type PharmacyWarningSummary,
} from "@/types/pharmacy";

import { apiDelete, apiGet, apiPatch, apiPost } from "./client";
import { endpoints } from "./endpoints";
import { type components } from "./generated";
import { clampBackendPageSize } from "./pagination";

export interface PharmacyOrderListParams extends ListParams {
  patientId?: ID;
  visitId?: ID;
  admissionId?: ID;
  status?: MedicationOrderStatus;
  priority?: MedicationPriority;
  controlledSubstance?: boolean;
  warning?: "yes" | "open";
  dueBefore?: string;
}

export interface PharmacyCatalogListParams extends ListParams {
  isActive?: boolean;
  controlledSubstance?: boolean;
}

export interface PharmacyWarningListParams {
  acknowledged?: boolean;
  warningType?: MedicationWarningType;
  patientId?: ID;
}

export interface PharmacyAuditEventListParams extends ListParams {
  entityType?: string;
  entityId?: string;
  patientId?: ID;
  orderId?: ID;
  medicationId?: ID;
  warningId?: ID;
  dispenseId?: ID;
  administrationId?: ID;
}

type MedicationDto = components["schemas"]["MedicationCatalogRead"];
type PatientDto = components["schemas"]["PharmacyPatientRead"];
type WarningDto = components["schemas"]["MedicationWarningRead"];
type DispenseDto = components["schemas"]["MedicationDispenseRead"];
type AdministrationDto = components["schemas"]["MedicationAdministrationRead"];
type OrderDto = components["schemas"]["MedicationOrderRead"];
type DashboardDto = components["schemas"]["PharmacyDashboardRead"];
type WarningSummaryDto = components["schemas"]["PharmacyWarningSummary"];
type AuditEventDto = components["schemas"]["PharmacyAuditEventRead"];

function toNullable(value: string | undefined): string | null | undefined {
  if (value === undefined) return undefined;
  const trimmed = value.trim();
  return trimmed.length > 0 ? trimmed : null;
}

function pharmacyPipelineItem(item: Record<string, unknown>): { status: MedicationOrderStatus; count: number } {
  return {
    status: item.status as MedicationOrderStatus,
    count: Number(item.count ?? 0),
  };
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

function normalizeSex(value?: string | null): MedicationOrder["patientSex"] {
  if (value === "male" || value === "female" || value === "other" || value === "unknown") return value;
  return "unknown";
}

function toCatalogItem(dto: MedicationDto): MedicationCatalogItem {
  return {
    id: dto.id,
    code: dto.code,
    name: dto.name,
    genericName: dto.generic_name ?? undefined,
    brandName: dto.brand_name ?? undefined,
    rxnormCode: dto.rxnorm_code ?? undefined,
    form: dto.form,
    strength: dto.strength,
    route: dto.route,
    therapeuticClass: dto.therapeutic_class ?? undefined,
    interactionGroup: dto.interaction_group ?? undefined,
    allergyTerms: dto.allergy_terms ?? [],
    controlledSubstance: dto.controlled_substance,
    controlledSchedule: dto.controlled_schedule ?? undefined,
    highAlert: dto.high_alert,
    isActive: dto.is_active,
    createdAt: dto.created_at,
    updatedAt: dto.updated_at,
  };
}

function toWarning(dto: WarningDto): MedicationWarning {
  return {
    id: dto.id,
    orderId: dto.order_id,
    patientId: dto.patient_id,
    warningType: dto.warning_type,
    severity: dto.severity,
    message: dto.message,
    relatedMedicationOrderId: dto.related_medication_order_id ?? undefined,
    acknowledgedAt: dto.acknowledged_at ?? undefined,
    acknowledgedById: dto.acknowledged_by_id ?? undefined,
    acknowledgedByName: dto.acknowledged_by?.full_name,
    notes: dto.notes ?? undefined,
    createdAt: dto.created_at,
  };
}

function toDispense(dto: DispenseDto): MedicationDispense {
  return {
    id: dto.id,
    orderId: dto.order_id,
    fillNumber: dto.fill_number,
    status: dto.status,
    quantityDispensed: dto.quantity_dispensed,
    daysSupply: dto.days_supply ?? undefined,
    lotNumber: dto.lot_number ?? undefined,
    expirationDate: dto.expiration_date ?? undefined,
    dispensedAt: dto.dispensed_at,
    dispensedById: dto.dispensed_by_id,
    dispensedByName: dto.dispensed_by?.full_name,
    notes: dto.notes ?? undefined,
  };
}

function toAdministration(dto: AdministrationDto): MedicationAdministration {
  return {
    id: dto.id,
    orderId: dto.order_id,
    patientId: dto.patient_id,
    status: dto.status,
    scheduledAt: dto.scheduled_at ?? undefined,
    administeredAt: dto.administered_at,
    administeredById: dto.administered_by_id,
    administeredByName: dto.administered_by?.full_name,
    doseGiven: dto.dose_given,
    route: dto.route,
    site: dto.site ?? undefined,
    patientResponse: dto.patient_response ?? undefined,
    notes: dto.notes ?? undefined,
  };
}

function toOrder(dto: OrderDto): MedicationOrder {
  return {
    id: dto.id,
    orderNumber: dto.order_number,
    patientId: dto.patient_id,
    patientName: fullName(dto.patient),
    patientMrn: dto.patient?.medical_record_number ?? "-",
    patientDob: dto.patient?.date_of_birth ?? undefined,
    patientSex: normalizeSex(dto.patient?.gender),
    patientAllergies: dto.patient?.allergies ?? undefined,
    visitId: dto.visit_id ?? undefined,
    admissionId: dto.admission_id ?? undefined,
    encounterNumber: dto.visit?.id,
    prescribingProviderId: dto.prescribing_provider_id,
    prescribingProviderName: dto.prescribing_provider?.full_name ?? "Unknown provider",
    departmentName: dto.department?.name,
    medicationId: dto.medication_id ?? undefined,
    medicationCode: dto.medication_code,
    medicationName: dto.medication_name,
    genericName: dto.generic_name ?? undefined,
    status: dto.status,
    priority: dto.priority,
    dose: dto.dose,
    doseUnit: dto.dose_unit ?? undefined,
    route: dto.route,
    frequency: dto.frequency,
    quantity: dto.quantity ?? undefined,
    daysSupply: dto.days_supply ?? undefined,
    refillsAllowed: dto.refills_allowed,
    refillsRemaining: dto.refills_remaining,
    instructions: dto.instructions ?? undefined,
    diagnosis: dto.diagnosis ?? undefined,
    controlledSubstance: dto.controlled_substance,
    controlledSchedule: dto.controlled_schedule ?? undefined,
    highAlert: dto.high_alert,
    hasWarnings: dto.has_warnings,
    orderedAt: dto.ordered_at,
    startAt: dto.start_at ?? undefined,
    expiresAt: dto.expires_at ?? undefined,
    nextDueAt: dto.next_due_at ?? undefined,
    verifiedAt: dto.verified_at ?? undefined,
    verifiedByName: dto.verified_by?.full_name,
    dispensingStartedAt: dto.dispensing_started_at ?? undefined,
    dispensingStartedByName: dto.dispensing_started_by?.full_name,
    dispensedAt: dto.dispensed_at ?? undefined,
    dispensedByName: dto.dispensed_by?.full_name,
    administeredAt: dto.administered_at ?? undefined,
    administeredByName: dto.administered_by?.full_name,
    cancelledAt: dto.cancelled_at ?? undefined,
    cancelReason: dto.cancel_reason ?? undefined,
    medication: dto.medication ? toCatalogItem(dto.medication) : undefined,
    warnings: (dto.warnings ?? []).map(toWarning),
    dispenses: (dto.dispenses ?? []).map(toDispense),
    administrations: (dto.administrations ?? []).map(toAdministration),
  };
}

function toCatalogPayload(payload: MedicationCatalogPayload) {
  return {
    code: payload.code,
    name: payload.name,
    generic_name: toNullable(payload.genericName),
    brand_name: toNullable(payload.brandName),
    rxnorm_code: toNullable(payload.rxnormCode),
    form: payload.form,
    strength: payload.strength,
    route: payload.route,
    therapeutic_class: toNullable(payload.therapeuticClass),
    interaction_group: toNullable(payload.interactionGroup),
    allergy_terms: payload.allergyTerms ?? [],
    controlled_substance: payload.controlledSubstance ?? false,
    controlled_schedule: toNullable(payload.controlledSchedule),
    high_alert: payload.highAlert ?? false,
    is_active: payload.isActive ?? true,
  };
}

function toOrderPayload(payload: MedicationOrderCreatePayload) {
  return {
    patient_id: payload.patientId,
    visit_id: payload.visitId ?? null,
    admission_id: payload.admissionId ?? null,
    prescribing_provider_id: payload.prescribingProviderId ?? null,
    department_id: payload.departmentId ?? null,
    medication_id: payload.medicationId,
    priority: payload.priority,
    dose: payload.dose,
    dose_unit: toNullable(payload.doseUnit),
    route: toNullable(payload.route),
    frequency: payload.frequency,
    quantity: toNullable(payload.quantity),
    days_supply: payload.daysSupply ?? null,
    refills_allowed: payload.refillsAllowed ?? 0,
    instructions: toNullable(payload.instructions),
    diagnosis: toNullable(payload.diagnosis),
    ordered_at: payload.orderedAt ?? null,
    start_at: payload.startAt ?? null,
    expires_at: payload.expiresAt ?? null,
    next_due_at: payload.nextDueAt ?? null,
  };
}

function toOrderUpdatePayload(payload: MedicationOrderUpdatePayload) {
  return {
    prescribing_provider_id: payload.prescribingProviderId,
    department_id: payload.departmentId,
    admission_id: payload.admissionId,
    priority: payload.priority,
    dose: payload.dose,
    dose_unit: payload.doseUnit,
    route: payload.route,
    frequency: payload.frequency,
    quantity: payload.quantity,
    days_supply: payload.daysSupply,
    refills_allowed: payload.refillsAllowed,
    refills_remaining: payload.refillsRemaining,
    instructions: payload.instructions,
    diagnosis: payload.diagnosis,
    start_at: payload.startAt,
    expires_at: payload.expiresAt,
    next_due_at: payload.nextDueAt,
  };
}

function toDispensePayload(payload: PharmacyDispensePayload) {
  return {
    quantity_dispensed: payload.quantityDispensed,
    days_supply: payload.daysSupply ?? null,
    lot_number: toNullable(payload.lotNumber),
    expiration_date: payload.expirationDate ?? null,
    dispensed_at: payload.dispensedAt ?? null,
    notes: toNullable(payload.notes),
  };
}

function toAdministrationPayload(payload: PharmacyAdministrationPayload) {
  return {
    status: payload.status,
    scheduled_at: payload.scheduledAt ?? null,
    administered_at: payload.administeredAt ?? null,
    dose_given: toNullable(payload.doseGiven),
    route: toNullable(payload.route),
    site: toNullable(payload.site),
    patient_response: toNullable(payload.patientResponse),
    notes: toNullable(payload.notes),
  };
}

function orderListParams(params?: PharmacyOrderListParams) {
  return {
    ...pageToBackendParams(params),
    patient_id: params?.patientId,
    visit_id: params?.visitId,
    admission_id: params?.admissionId,
    status: params?.status,
    priority: params?.priority,
    controlled_substance: params?.controlledSubstance,
    warning: params?.warning,
    due_before: params?.dueBefore,
  };
}

export const pharmacyApi = {
  dashboard: async (): Promise<PharmacyDashboardSummary> => {
    const dto = await apiGet<DashboardDto>(endpoints.pharmacy.dashboard);
    return {
      ordersOpen: dto.orders_open,
      ordered: dto.ordered,
      verified: dto.verified,
      dispensing: dto.dispensing,
      dispensed: dto.dispensed,
      administeredToday: dto.administered_today,
      cancelled: dto.cancelled,
      expired: dto.expired,
      warningsOpen: dto.warnings_open,
      controlledOpen: dto.controlled_open,
      refillsAvailable: dto.refills_available,
      pipeline: dto.pipeline.map(pharmacyPipelineItem),
    };
  },

  listCatalog: async (params?: PharmacyCatalogListParams) => {
    const data = await apiGet<MedicationDto[]>(endpoints.pharmacy.catalog, {
      params: {
        ...pageToBackendParams(params),
        is_active: params?.isActive,
        controlled_substance: params?.controlledSubstance,
      },
    });
    return toPaginated(data.map(toCatalogItem), params);
  },

  createCatalogItem: (payload: MedicationCatalogPayload) =>
    apiPost<MedicationDto, ReturnType<typeof toCatalogPayload>>(
      endpoints.pharmacy.catalog,
      toCatalogPayload(payload),
    ).then(toCatalogItem),

  getCatalogItem: (id: ID) => apiGet<MedicationDto>(endpoints.pharmacy.catalogItem(id)).then(toCatalogItem),

  updateCatalogItem: (id: ID, payload: MedicationCatalogPayload) =>
    apiPatch<MedicationDto, Partial<ReturnType<typeof toCatalogPayload>>>(
      endpoints.pharmacy.catalogItem(id),
      toCatalogPayload(payload),
    ).then(toCatalogItem),

  deactivateCatalogItem: (id: ID) => apiDelete<MedicationDto>(endpoints.pharmacy.catalogItem(id)).then(toCatalogItem),

  listOrders: async (params?: PharmacyOrderListParams) => {
    const data = await apiGet<OrderDto[]>(endpoints.pharmacy.orders, { params: orderListParams(params) });
    return toPaginated(data.map(toOrder), params);
  },

  createOrder: (payload: MedicationOrderCreatePayload) =>
    apiPost<OrderDto, ReturnType<typeof toOrderPayload>>(
      endpoints.pharmacy.orders,
      toOrderPayload(payload),
    ).then(toOrder),

  getOrder: (id: ID) => apiGet<OrderDto>(endpoints.pharmacy.order(id)).then(toOrder),

  updateOrder: (id: ID, payload: MedicationOrderUpdatePayload) =>
    apiPatch<OrderDto, ReturnType<typeof toOrderUpdatePayload>>(
      endpoints.pharmacy.order(id),
      toOrderUpdatePayload(payload),
    ).then(toOrder),

  verifyOrder: (id: ID, notes?: string) =>
    apiPost<OrderDto, { notes?: string | null }>(endpoints.pharmacy.verify(id), {
      notes: toNullable(notes) ?? null,
    }).then(toOrder),

  startDispense: (id: ID, notes?: string) =>
    apiPost<OrderDto, { notes?: string | null }>(endpoints.pharmacy.startDispense(id), {
      notes: toNullable(notes) ?? null,
    }).then(toOrder),

  dispenseOrder: (id: ID, payload: PharmacyDispensePayload) =>
    apiPost<OrderDto, ReturnType<typeof toDispensePayload>>(
      endpoints.pharmacy.dispense(id),
      toDispensePayload(payload),
    ).then(toOrder),

  refillOrder: (id: ID, payload: PharmacyDispensePayload) =>
    apiPost<OrderDto, ReturnType<typeof toDispensePayload>>(
      endpoints.pharmacy.refill(id),
      toDispensePayload(payload),
    ).then(toOrder),

  administerOrder: (id: ID, payload: PharmacyAdministrationPayload) =>
    apiPost<OrderDto, ReturnType<typeof toAdministrationPayload>>(
      endpoints.pharmacy.administer(id),
      toAdministrationPayload(payload),
    ).then(toOrder),

  cancelOrder: (id: ID, reason: string) =>
    apiPost<OrderDto, { reason: string }>(endpoints.pharmacy.cancel(id), { reason }).then(toOrder),

  expireOrder: (id: ID) => apiPost<OrderDto, Record<string, never>>(endpoints.pharmacy.expire(id), {}).then(toOrder),

  acknowledgeWarning: (id: ID, payload?: PharmacyWarningAckPayload) =>
    apiPost<WarningDto, { notes?: string | null }>(
      endpoints.pharmacy.acknowledgeWarning(id),
      { notes: toNullable(payload?.notes) ?? null },
    ).then(toWarning),

  warnings: async (params?: PharmacyWarningListParams): Promise<PharmacyWarningSummary[]> => {
    const data = await apiGet<WarningSummaryDto[]>(endpoints.pharmacy.warnings, {
      params: {
        acknowledged: params?.acknowledged,
        warning_type: params?.warningType,
        patient_id: params?.patientId,
      },
    });
    return data.map((item) => ({
      warningId: item.warning_id,
      orderId: item.order_id,
      orderNumber: item.order_number,
      patientId: item.patient_id,
      patientName: item.patient_name,
      patientMrn: item.patient_mrn,
      medicationName: item.medication_name,
      warningType: item.warning_type,
      severity: item.severity,
      message: item.message,
      acknowledged: item.acknowledged,
      acknowledgedAt: item.acknowledged_at ?? undefined,
      createdAt: item.created_at,
    }));
  },

  patientHistory: async (patientId: ID) => {
    const data = await apiGet<OrderDto[]>(endpoints.pharmacy.patientHistory(patientId));
    return data.map(toOrder);
  },

  auditEvents: async (params?: PharmacyAuditEventListParams) => {
    const data = await apiGet<AuditEventDto[]>(endpoints.pharmacy.auditEvents, {
      params: {
        ...pageToBackendParams(params),
        entity_type: params?.entityType,
        entity_id: params?.entityId,
        patient_id: params?.patientId,
        order_id: params?.orderId,
        medication_id: params?.medicationId,
        warning_id: params?.warningId,
        dispense_id: params?.dispenseId,
        administration_id: params?.administrationId,
      },
    });
    return toPaginated(
      data.map<PharmacyAuditEvent>((event) => ({
        id: event.id,
        actorId: event.actor_id ?? undefined,
        entityType: event.entity_type,
        entityId: event.entity_id ?? undefined,
        action: event.action,
        patientId: event.patient_id ?? undefined,
        orderId: event.order_id ?? undefined,
        medicationId: event.medication_id ?? undefined,
        warningId: event.warning_id ?? undefined,
        dispenseId: event.dispense_id ?? undefined,
        administrationId: event.administration_id ?? undefined,
        details: event.details ?? undefined,
        createdAt: event.created_at,
      })),
      params,
    );
  },
};
