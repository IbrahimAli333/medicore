import { type ID, type ListParams, type Paginated } from "@/types/common";
import {
  type AnesthesiaEvent,
  type AnesthesiaEventPayload,
  type ORRoom,
  type ORRoomStatus,
  type ORRoomType,
  type PACUDischargePayload,
  type PACUStatusPayload,
  type PACUTransferPayload,
  type SurgeryDashboard,
  type SurgeryDepartmentSummary,
  type SurgeryInventoryItemSummary,
  type SurgeryMetricSummary,
  type SurgeryOptions,
  type SurgeryPatientSummary,
  type SurgerySchedulePayload,
  type SurgeryStockLocationSummary,
  type SurgeryUserSummary,
  type SurgicalCase,
  type SurgicalCaseEndPayload,
  type SurgicalCasePayload,
  type SurgicalCaseStatus,
  type SurgicalCaseType,
  type SurgicalChecklist,
  type SurgicalChecklistPayload,
  type SurgicalComplication,
  type SurgicalComplicationPayload,
  type SurgicalPriority,
  type SurgicalSupplyUsage,
  type SurgicalSupplyUsagePayload,
  type SurgicalTimerSummary,
} from "@/types/surgery";

import { apiGet, apiPost } from "./client";
import { endpoints } from "./endpoints";
import { type components } from "./generated";
import { clampBackendPageSize } from "./pagination";

type DecimalDto = number | string;

export interface SurgicalCaseListParams extends ListParams {
  departmentId?: ID;
  roomId?: ID;
  status?: SurgicalCaseStatus;
  caseType?: SurgicalCaseType;
  priority?: SurgicalPriority;
  surgeonId?: ID;
  patientId?: ID;
  dateFrom?: string;
  dateTo?: string;
  pacuOnly?: boolean;
}

export interface ORRoomListParams extends ListParams {
  departmentId?: ID;
  status?: ORRoomStatus;
  roomType?: ORRoomType;
  availableOnly?: boolean;
}

type UserDto = components["schemas"]["ORSummaryUser"];
type PatientDto = components["schemas"]["ORSummaryPatient"];
type DepartmentDto = components["schemas"]["ORSummaryDepartment"];
type StockLocationDto = components["schemas"]["ORSummaryStockLocation"];
type InventoryItemDto = components["schemas"]["ORSummaryInventoryItem"];
type RoomDto = components["schemas"]["ORRoomRead"];
type ChecklistDto = components["schemas"]["SurgicalChecklistRead"];
type SupplyUsageDto = components["schemas"]["SurgicalSupplyUsageRead"];
type AnesthesiaEventDto = components["schemas"]["AnesthesiaEventRead"];
type ComplicationDto = components["schemas"]["SurgicalComplicationRead"];
type TimerDto = components["schemas"]["SurgicalTimerSummary"];
type CaseDto = components["schemas"]["SurgicalCaseRead"];
type MetricDto = components["schemas"]["SurgeryMetricRead"];
type DashboardDto = components["schemas"]["SurgeryDashboardRead"];
type OptionsDto = components["schemas"]["SurgeryOptionsRead"];

function n(value: DecimalDto | null | undefined): number {
  if (value == null) return 0;
  return typeof value === "number" ? value : Number(value);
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
  return { data, page, pageSize, total: data.length === pageSize ? exactTotal + 1 : exactTotal };
}

function nullable(value?: string | null) {
  const trimmed = value?.trim();
  return trimmed ? trimmed : undefined;
}

function toUser(dto?: UserDto | null): SurgeryUserSummary | undefined {
  return dto ? { id: dto.id, fullName: dto.full_name, role: dto.role } : undefined;
}

function toPatient(dto?: PatientDto | null): SurgeryPatientSummary | undefined {
  return dto
    ? {
        id: dto.id,
        mrn: dto.medical_record_number,
        firstName: dto.first_name,
        middleName: nullable(dto.middle_name),
        lastName: dto.last_name,
        dateOfBirth: dto.date_of_birth ?? undefined,
        gender: dto.gender ?? undefined,
        allergies: dto.allergies ?? undefined,
      }
    : undefined;
}

function toDepartment(dto?: DepartmentDto | null): SurgeryDepartmentSummary | undefined {
  return dto ? { id: dto.id, code: dto.code, name: dto.name, careSetting: dto.care_setting ?? undefined } : undefined;
}

function toStockLocation(dto?: StockLocationDto | null): SurgeryStockLocationSummary | undefined {
  return dto ? { id: dto.id, name: dto.name, code: dto.code, careSetting: dto.care_setting ?? undefined, locationType: dto.location_type } : undefined;
}

function toInventoryItem(dto?: InventoryItemDto | null): SurgeryInventoryItemSummary | undefined {
  return dto
    ? {
        id: dto.id,
        itemCode: dto.item_code,
        name: dto.name,
        itemType: dto.item_type,
        manufacturer: dto.manufacturer ?? undefined,
        modelNumber: dto.model_number ?? undefined,
      }
    : undefined;
}

function toRoom(dto?: RoomDto | null): ORRoom | undefined {
  return dto
    ? {
        id: dto.id,
        departmentId: dto.department_id ?? undefined,
        stockLocationId: dto.stock_location_id ?? undefined,
        roomNumber: dto.room_number,
        name: dto.name ?? undefined,
        roomType: dto.room_type,
        status: dto.status,
        turnoverMinutes: dto.turnover_minutes,
        outOfServiceReason: dto.out_of_service_reason ?? undefined,
        notes: dto.notes ?? undefined,
        createdAt: dto.created_at,
        updatedAt: dto.updated_at,
        department: toDepartment(dto.department),
        stockLocation: toStockLocation(dto.stock_location),
        activeCaseId: dto.active_case_id ?? undefined,
        activeCaseNumber: dto.active_case_number ?? undefined,
        activePatientName: dto.active_patient_name ?? undefined,
      }
    : undefined;
}

function toChecklist(dto?: ChecklistDto | null): SurgicalChecklist | undefined {
  return dto
    ? {
        id: dto.id,
        caseId: dto.case_id,
        consentSigned: dto.consent_signed,
        labsComplete: dto.labs_complete,
        imagingComplete: dto.imaging_complete,
        anesthesiaClearance: dto.anesthesia_clearance,
        bloodAvailability: dto.blood_availability,
        allergiesReviewed: dto.allergies_reviewed,
        medicationHolds: dto.medication_holds,
        npoConfirmed: dto.npo_confirmed,
        notes: dto.notes ?? undefined,
        completedAt: dto.completed_at ?? undefined,
        completedById: dto.completed_by_id ?? undefined,
        updatedById: dto.updated_by_id ?? undefined,
        createdAt: dto.created_at,
        updatedAt: dto.updated_at,
      }
    : undefined;
}

function toSupplyUsage(dto: SupplyUsageDto): SurgicalSupplyUsage {
  return {
    id: dto.id,
    caseId: dto.case_id,
    patientId: dto.patient_id,
    itemId: dto.item_id,
    quantity: n(dto.quantity),
    locationId: dto.location_id ?? undefined,
    stockLotId: dto.stock_lot_id ?? undefined,
    movementIds: dto.movement_ids ?? undefined,
    surgicalKitCode: dto.surgical_kit_code ?? undefined,
    isImplant: dto.is_implant,
    implantName: dto.implant_name ?? undefined,
    implantSerialNumber: dto.implant_serial_number ?? undefined,
    implantLotNumber: dto.implant_lot_number ?? undefined,
    implantManufacturer: dto.implant_manufacturer ?? undefined,
    deviceIssue: dto.device_issue ?? undefined,
    reason: dto.reason ?? undefined,
    notes: dto.notes ?? undefined,
    usedById: dto.used_by_id ?? undefined,
    usedAt: dto.used_at,
    createdAt: dto.created_at,
    item: toInventoryItem(dto.item),
    location: toStockLocation(dto.location),
  };
}

function toAnesthesiaEvent(dto: AnesthesiaEventDto): AnesthesiaEvent {
  return {
    id: dto.id,
    caseId: dto.case_id,
    eventType: dto.event_type,
    eventTime: dto.event_time,
    medication: dto.medication ?? undefined,
    notes: dto.notes ?? undefined,
    vitals: dto.vitals_json ?? undefined,
    recordedById: dto.recorded_by_id ?? undefined,
    createdAt: dto.created_at,
  };
}

function toComplication(dto: ComplicationDto): SurgicalComplication {
  return {
    id: dto.id,
    caseId: dto.case_id,
    complicationType: dto.complication_type,
    severity: dto.severity,
    description: dto.description,
    occurredAt: dto.occurred_at,
    resolved: dto.resolved,
    resolutionNotes: dto.resolution_notes ?? undefined,
    recordedById: dto.recorded_by_id ?? undefined,
    createdAt: dto.created_at,
  };
}

function toTimer(dto?: TimerDto | null): SurgicalTimerSummary | undefined {
  return dto
    ? {
        minutesUntilScheduled: dto.minutes_until_scheduled ?? undefined,
        delayMinutes: dto.delay_minutes,
        procedureMinutes: dto.procedure_minutes ?? undefined,
        pacuMinutes: dto.pacu_minutes ?? undefined,
        breachedThresholds: dto.breached_thresholds ?? [],
      }
    : undefined;
}

function toCase(dto: CaseDto): SurgicalCase {
  return {
    id: dto.id,
    caseNumber: dto.case_number,
    patientId: dto.patient_id,
    visitId: dto.visit_id ?? undefined,
    admissionId: dto.admission_id ?? undefined,
    edEncounterId: dto.ed_encounter_id ?? undefined,
    departmentId: dto.department_id ?? undefined,
    roomId: dto.room_id ?? undefined,
    caseType: dto.case_type,
    procedureType: dto.procedure_type,
    surgicalSpecialty: dto.surgical_specialty,
    priority: dto.priority,
    diagnosis: dto.diagnosis,
    status: dto.status,
    preOpStatus: dto.pre_op_status,
    postOpStatus: dto.post_op_status,
    cancellationReason: dto.cancellation_reason ?? undefined,
    scheduledStartAt: dto.scheduled_start_at ?? undefined,
    scheduledEndAt: dto.scheduled_end_at ?? undefined,
    estimatedDurationMinutes: dto.estimated_duration_minutes,
    turnoverMinutes: dto.turnover_minutes,
    patientArrivalAt: dto.patient_arrival_at ?? undefined,
    procedureStartAt: dto.procedure_start_at ?? undefined,
    procedureEndAt: dto.procedure_end_at ?? undefined,
    closedAt: dto.closed_at ?? undefined,
    cancelledAt: dto.cancelled_at ?? undefined,
    surgeonId: dto.surgeon_id ?? undefined,
    assistantSurgeonId: dto.assistant_surgeon_id ?? undefined,
    anesthesiologistId: dto.anesthesiologist_id ?? undefined,
    scrubNurseId: dto.scrub_nurse_id ?? undefined,
    circulatingNurseId: dto.circulating_nurse_id ?? undefined,
    orTechnicianId: dto.or_technician_id ?? undefined,
    intraOpNotes: dto.intra_op_notes ?? undefined,
    procedureSummary: dto.procedure_summary ?? undefined,
    anesthesiaNotes: dto.anesthesia_notes ?? undefined,
    postOpInstructions: dto.post_op_instructions ?? undefined,
    pacuBay: dto.pacu_bay ?? undefined,
    pacuStatus: dto.pacu_status ?? undefined,
    pacuAssignedAt: dto.pacu_assigned_at ?? undefined,
    pacuDischargedAt: dto.pacu_discharged_at ?? undefined,
    destinationDepartmentId: dto.destination_department_id ?? undefined,
    destination: dto.destination ?? undefined,
    transferredToInpatientAt: dto.transferred_to_inpatient_at ?? undefined,
    inpatientAdmissionId: dto.inpatient_admission_id ?? undefined,
    metadata: dto.metadata_json ?? undefined,
    createdAt: dto.created_at,
    updatedAt: dto.updated_at,
    patient: toPatient(dto.patient),
    department: toDepartment(dto.department),
    destinationDepartment: toDepartment(dto.destination_department),
    room: toRoom(dto.room),
    surgeon: toUser(dto.surgeon),
    assistantSurgeon: toUser(dto.assistant_surgeon),
    anesthesiologist: toUser(dto.anesthesiologist),
    scrubNurse: toUser(dto.scrub_nurse),
    circulatingNurse: toUser(dto.circulating_nurse),
    orTechnician: toUser(dto.or_technician),
    checklist: toChecklist(dto.checklist),
    supplyUsages: (dto.supply_usages ?? []).map(toSupplyUsage),
    anesthesiaEvents: (dto.anesthesia_events ?? []).map(toAnesthesiaEvent),
    complications: (dto.complications ?? []).map(toComplication),
    timerSummary: toTimer(dto.timer_summary),
  };
}

function toMetrics(dto: MetricDto): SurgeryMetricSummary {
  return {
    scheduledToday: dto.scheduled_today,
    activeCases: dto.active_cases,
    inOperation: dto.in_operation,
    preOpIncomplete: dto.pre_op_incomplete,
    pacu: dto.pacu,
    delayed: dto.delayed,
    cancelledToday: dto.cancelled_today,
    totalRooms: dto.total_rooms,
    availableRooms: dto.available_rooms,
    roomOccupancyRate: dto.room_occupancy_rate,
  };
}

function casePayload(payload: SurgicalCasePayload) {
  return {
    patient_id: payload.patientId,
    visit_id: payload.visitId,
    admission_id: payload.admissionId,
    ed_encounter_id: payload.edEncounterId,
    department_id: payload.departmentId,
    room_id: payload.roomId,
    case_type: payload.caseType,
    procedure_type: payload.procedureType,
    surgical_specialty: payload.surgicalSpecialty,
    priority: payload.priority,
    diagnosis: payload.diagnosis,
    scheduled_start_at: payload.scheduledStartAt,
    estimated_duration_minutes: payload.estimatedDurationMinutes ?? 60,
    turnover_minutes: payload.turnoverMinutes ?? 30,
    surgeon_id: payload.surgeonId,
    assistant_surgeon_id: payload.assistantSurgeonId,
    anesthesiologist_id: payload.anesthesiologistId,
    scrub_nurse_id: payload.scrubNurseId,
    circulating_nurse_id: payload.circulatingNurseId,
    or_technician_id: payload.orTechnicianId,
    metadata_json: payload.metadata,
  };
}

function schedulePayload(payload: SurgerySchedulePayload) {
  return {
    room_id: payload.roomId,
    scheduled_start_at: payload.scheduledStartAt,
    estimated_duration_minutes: payload.estimatedDurationMinutes,
    turnover_minutes: payload.turnoverMinutes,
    surgeon_id: payload.surgeonId,
    assistant_surgeon_id: payload.assistantSurgeonId,
    anesthesiologist_id: payload.anesthesiologistId,
    scrub_nurse_id: payload.scrubNurseId,
    circulating_nurse_id: payload.circulatingNurseId,
    or_technician_id: payload.orTechnicianId,
  };
}

function checklistPayload(payload: SurgicalChecklistPayload) {
  return {
    consent_signed: payload.consentSigned,
    labs_complete: payload.labsComplete,
    imaging_complete: payload.imagingComplete,
    anesthesia_clearance: payload.anesthesiaClearance,
    blood_availability: payload.bloodAvailability,
    allergies_reviewed: payload.allergiesReviewed,
    medication_holds: payload.medicationHolds,
    npo_confirmed: payload.npoConfirmed,
    notes: payload.notes,
  };
}

function supplyPayload(payload: SurgicalSupplyUsagePayload) {
  return {
    item_id: payload.itemId,
    quantity: payload.quantity,
    location_id: payload.locationId,
    stock_lot_id: payload.stockLotId,
    surgical_kit_code: nullable(payload.surgicalKitCode),
    is_implant: payload.isImplant ?? false,
    implant_name: nullable(payload.implantName),
    implant_serial_number: nullable(payload.implantSerialNumber),
    implant_lot_number: nullable(payload.implantLotNumber),
    implant_manufacturer: nullable(payload.implantManufacturer),
    device_issue: nullable(payload.deviceIssue),
    reason: nullable(payload.reason),
    notes: nullable(payload.notes),
  };
}

function anesthesiaEventPayload(payload: AnesthesiaEventPayload) {
  return {
    event_type: payload.eventType,
    event_time: payload.eventTime,
    medication: nullable(payload.medication),
    notes: nullable(payload.notes),
    vitals_json: payload.vitals,
  };
}

function complicationPayload(payload: SurgicalComplicationPayload) {
  return {
    complication_type: payload.complicationType,
    severity: payload.severity,
    description: payload.description,
    occurred_at: payload.occurredAt,
    resolved: payload.resolved ?? false,
    resolution_notes: nullable(payload.resolutionNotes),
  };
}

export const surgeryApi = {
  options: () =>
    apiGet<OptionsDto>(endpoints.surgery.options).then(
      (dto): SurgeryOptions => ({
        staff: (dto.staff ?? []).map((row) => ({ id: row.id, fullName: row.full_name, role: row.role })),
        inventoryItems: (dto.inventory_items ?? []).map((row) => ({ id: row.id, itemCode: row.item_code, name: row.name })),
        stockLocations: (dto.stock_locations ?? []).map((row) => ({ id: row.id, name: row.name, code: row.code })),
      }),
    ),
  dashboard: (params?: { departmentId?: ID }) =>
    apiGet<DashboardDto>(endpoints.surgery.dashboard, { params: { department_id: params?.departmentId } }).then(
      (dto): SurgeryDashboard => ({
        generatedAt: dto.generated_at,
        roleBoard: dto.role_board,
        metrics: toMetrics(dto.metrics),
        rooms: dto.rooms.map((row) => toRoom(row)!),
        scheduledCases: dto.scheduled_cases.map(toCase),
        activeCases: dto.active_cases.map(toCase),
        pacuQueue: dto.pacu_queue.map(toCase),
        delayedCases: dto.delayed_cases.map(toCase),
      }),
    ),
  calendar: (params?: { startAt?: string; endAt?: string; departmentId?: ID; roomId?: ID }) =>
    apiGet<CaseDto[]>(endpoints.surgery.calendar, {
      params: {
        start_at: params?.startAt,
        end_at: params?.endAt,
        department_id: params?.departmentId,
        room_id: params?.roomId,
      },
    }).then((rows) => rows.map(toCase)),
  listCases: async (params?: SurgicalCaseListParams) => {
    const data = await apiGet<CaseDto[]>(endpoints.surgery.cases, {
      params: {
        ...pageToBackendParams(params),
        department_id: params?.departmentId,
        room_id: params?.roomId,
        status: params?.status,
        case_type: params?.caseType,
        priority: params?.priority,
        surgeon_id: params?.surgeonId,
        patient_id: params?.patientId,
        date_from: params?.dateFrom,
        date_to: params?.dateTo,
        pacu_only: params?.pacuOnly,
      },
    });
    return toPaginated(data.map(toCase), params);
  },
  createCase: (payload: SurgicalCasePayload) =>
    apiPost<CaseDto, ReturnType<typeof casePayload>>(endpoints.surgery.cases, casePayload(payload)).then(toCase),
  scheduleCase: (id: ID, payload: SurgerySchedulePayload) =>
    apiPost<CaseDto, ReturnType<typeof schedulePayload>>(endpoints.surgery.schedule(id), schedulePayload(payload)).then(toCase),
  updateChecklist: (id: ID, payload: SurgicalChecklistPayload) =>
    apiPost<CaseDto, ReturnType<typeof checklistPayload>>(endpoints.surgery.checklist(id), checklistPayload(payload)).then(toCase),
  startCase: (id: ID) => apiPost<CaseDto, { notes?: string }>(endpoints.surgery.start(id), {}).then(toCase),
  endCase: (id: ID, payload: SurgicalCaseEndPayload) =>
    apiPost<CaseDto, Record<string, unknown>>(endpoints.surgery.end(id), {
      intra_op_notes: payload.intraOpNotes,
      procedure_summary: payload.procedureSummary,
      anesthesia_notes: payload.anesthesiaNotes,
      post_op_instructions: payload.postOpInstructions,
      send_to_pacu: payload.sendToPacu ?? true,
      pacu_bay: payload.pacuBay,
    }).then(toCase),
  cancelCase: (id: ID, cancellationReason: string) =>
    apiPost<CaseDto, { cancellation_reason: string }>(endpoints.surgery.cancel(id), { cancellation_reason: cancellationReason }).then(toCase),
  transferToPacu: (id: ID, payload: PACUTransferPayload) =>
    apiPost<CaseDto, { pacu_bay: string; recovery_status?: string; notes?: string }>(endpoints.surgery.pacuTransfer(id), {
      pacu_bay: payload.pacuBay,
      recovery_status: payload.recoveryStatus,
      notes: payload.notes,
    }).then(toCase),
  updatePacuStatus: (id: ID, payload: PACUStatusPayload) =>
    apiPost<CaseDto, { pacu_status: string; notes?: string }>(endpoints.surgery.pacuStatus(id), {
      pacu_status: payload.pacuStatus,
      notes: payload.notes,
    }).then(toCase),
  dischargeFromPacu: (id: ID, payload: PACUDischargePayload) =>
    apiPost<CaseDto, Record<string, unknown>>(endpoints.surgery.pacuDischarge(id), {
      destination: payload.destination,
      destination_department_id: payload.destinationDepartmentId,
      attending_physician_id: payload.attendingPhysicianId,
      primary_nurse_id: payload.primaryNurseId,
      inpatient_bed_id: payload.inpatientBedId,
      post_op_instructions: payload.postOpInstructions,
      create_inpatient_admission: payload.createInpatientAdmission ?? false,
    }).then(toCase),
  consumeSupply: (id: ID, payload: SurgicalSupplyUsagePayload) =>
    apiPost<SupplyUsageDto, ReturnType<typeof supplyPayload>>(endpoints.surgery.consumeSupply(id), supplyPayload(payload)).then(toSupplyUsage),
  recordAnesthesiaEvent: (id: ID, payload: AnesthesiaEventPayload) =>
    apiPost<AnesthesiaEventDto, ReturnType<typeof anesthesiaEventPayload>>(
      endpoints.surgery.anesthesiaEvents(id),
      anesthesiaEventPayload(payload),
    ).then(toAnesthesiaEvent),
  recordComplication: (id: ID, payload: SurgicalComplicationPayload) =>
    apiPost<ComplicationDto, ReturnType<typeof complicationPayload>>(
      endpoints.surgery.complications(id),
      complicationPayload(payload),
    ).then(toComplication),
  listRooms: async (params?: ORRoomListParams) => {
    const data = await apiGet<RoomDto[]>(endpoints.surgery.rooms, {
      params: {
        ...pageToBackendParams(params),
        department_id: params?.departmentId,
        status: params?.status,
        room_type: params?.roomType,
        available_only: params?.availableOnly,
      },
    });
    return toPaginated(data.map((row) => toRoom(row)!), params);
  },
  updateRoomStatus: (id: ID, status: ORRoomStatus) =>
    apiPost<RoomDto, { status: ORRoomStatus }>(endpoints.surgery.roomStatus(id), { status }).then((dto) => toRoom(dto)!),
};
