import { type ID, type ListParams, type Paginated } from "@/types/common";
import {
  type EDAcuityLevel,
  type EDArrivalMode,
  type EDDashboard,
  type EDDepartmentSummary,
  type EDDispositionPayload,
  type EDEncounter,
  type EDEncounterPayload,
  type EDEncounterStatus,
  type EDEscalationEvent,
  type EDPatientSummary,
  type EDProviderPayload,
  type EDQueueBundle,
  type EDQueueName,
  type EDRoom,
  type EDRoomAssignmentPayload,
  type EDRoomStatus,
  type EDRoomType,
  type EDStockLocationSummary,
  type EDTimerSummary,
  type EDTriagePayload,
  type EDUserSummary,
} from "@/types/emergency";

import { apiGet, apiPost } from "./client";
import { endpoints } from "./endpoints";
import { type components } from "./generated";

export interface EDEncounterListParams extends ListParams {
  departmentId?: ID;
  status?: EDEncounterStatus;
  arrivalMode?: EDArrivalMode;
  acuityScore?: number;
  queue?: EDQueueName;
  criticalOnly?: boolean;
}

export interface EDRoomListParams extends ListParams {
  departmentId?: ID;
  status?: EDRoomStatus;
  roomType?: EDRoomType;
  availableOnly?: boolean;
}

type UserDto = components["schemas"]["EDSummaryUser"];
type StaffOptionDto = components["schemas"]["EDStaffOptionRead"];
type PatientDto = components["schemas"]["EDSummaryPatient"];
type DepartmentDto = components["schemas"]["EDSummaryDepartment"];
type StockLocationDto = components["schemas"]["EDSummaryStockLocation"];
type AcuityDto = components["schemas"]["EDAcuityLevelRead"];
type RoomDto = components["schemas"]["EDRoomRead"];
type TimerDto = components["schemas"]["EDTimerSummary"];
type EncounterDto = components["schemas"]["EDEncounterRead"];
type QueueDto = components["schemas"]["EDQueueBundle"];
type EscalationDto = components["schemas"]["EDEscalationEventRead"];
type DashboardDto = components["schemas"]["EDDashboardRead"];

function pageToBackendParams(params?: ListParams) {
  const page = params?.page ?? 1;
  const pageSize = Math.min(params?.pageSize ?? 25, 200);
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
  return { data, page, pageSize, total: data.length === pageSize ? exactTotal + 1 : exactTotal };
}

function nullable(value?: string | null) {
  const trimmed = value?.trim();
  return trimmed ? trimmed : undefined;
}

function toUser(dto?: UserDto | null): EDUserSummary | undefined {
  return dto ? { id: dto.id, fullName: dto.full_name, role: dto.role } : undefined;
}

function toPatient(dto?: PatientDto | null): EDPatientSummary | undefined {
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

function toDepartment(dto?: DepartmentDto | null): EDDepartmentSummary | undefined {
  return dto ? { id: dto.id, code: dto.code, name: dto.name, careSetting: dto.care_setting ?? undefined } : undefined;
}

function toStockLocation(dto?: StockLocationDto | null): EDStockLocationSummary | undefined {
  return dto ? { id: dto.id, name: dto.name, code: dto.code, careSetting: dto.care_setting ?? undefined, locationType: dto.location_type } : undefined;
}

function toAcuity(dto?: AcuityDto | null): EDAcuityLevel | undefined {
  return dto
    ? {
        id: dto.id,
        system: dto.system,
        level: dto.level,
        code: dto.code,
        name: dto.name,
        description: dto.description ?? undefined,
        colorToken: dto.color_token,
        targetTriageMinutes: dto.target_triage_minutes,
        targetProviderMinutes: dto.target_provider_minutes,
        escalationMinutes: dto.escalation_minutes,
        isCritical: dto.is_critical,
        isActive: dto.is_active,
        createdAt: dto.created_at,
        updatedAt: dto.updated_at,
      }
    : undefined;
}

function toRoom(dto?: RoomDto | null): EDRoom | undefined {
  return dto
    ? {
        id: dto.id,
        departmentId: dto.department_id ?? undefined,
        stockLocationId: dto.stock_location_id ?? undefined,
        roomNumber: dto.room_number,
        name: dto.name ?? undefined,
        roomType: dto.room_type,
        status: dto.status,
        traumaCapable: dto.trauma_capable,
        isolationCapable: dto.isolation_capable,
        telemetryCapable: dto.telemetry_capable,
        hallway: dto.hallway,
        outOfServiceReason: dto.out_of_service_reason ?? undefined,
        notes: dto.notes ?? undefined,
        createdAt: dto.created_at,
        updatedAt: dto.updated_at,
        department: toDepartment(dto.department),
        stockLocation: toStockLocation(dto.stock_location),
        activeEncounterId: dto.active_encounter_id ?? undefined,
        activePatientName: dto.active_patient_name ?? undefined,
      }
    : undefined;
}

function toTimer(dto?: TimerDto | null): EDTimerSummary | undefined {
  return dto
    ? {
        waitMinutes: dto.wait_minutes,
        doorToProviderMinutes: dto.door_to_provider_minutes ?? undefined,
        doorToLabMinutes: dto.door_to_lab_minutes ?? undefined,
        doorToImagingMinutes: dto.door_to_imaging_minutes ?? undefined,
        unattendedMinutes: dto.unattended_minutes ?? undefined,
        breachedThresholds: dto.breached_thresholds ?? [],
      }
    : undefined;
}

function toEncounter(dto: EncounterDto): EDEncounter {
  return {
    id: dto.id,
    encounterNumber: dto.encounter_number,
    patientId: dto.patient_id,
    visitId: dto.visit_id ?? undefined,
    departmentId: dto.department_id ?? undefined,
    arrivalMode: dto.arrival_mode,
    ambulanceUnit: dto.ambulance_unit ?? undefined,
    status: dto.status,
    acuityLevelId: dto.acuity_level_id ?? undefined,
    acuityScore: dto.acuity_score ?? undefined,
    chiefComplaint: dto.chief_complaint,
    triageNotes: dto.triage_notes ?? undefined,
    traumaFlag: dto.trauma_flag,
    infectiousIsolation: dto.infectious_isolation,
    sepsisFlag: dto.sepsis_flag,
    strokeFlag: dto.stroke_flag,
    roomId: dto.room_id ?? undefined,
    assignedProviderId: dto.assigned_provider_id ?? undefined,
    triageNurseId: dto.triage_nurse_id ?? undefined,
    primaryNurseId: dto.primary_nurse_id ?? undefined,
    disposition: dto.disposition ?? undefined,
    dispositionNotes: dto.disposition_notes ?? undefined,
    inpatientAdmissionId: dto.inpatient_admission_id ?? undefined,
    destinationDepartmentId: dto.destination_department_id ?? undefined,
    destination: dto.destination ?? undefined,
    arrivedAt: dto.arrived_at,
    triageStartedAt: dto.triage_started_at ?? undefined,
    triagedAt: dto.triaged_at ?? undefined,
    providerAssignedAt: dto.provider_assigned_at ?? undefined,
    providerSeenAt: dto.provider_seen_at ?? undefined,
    firstLabOrderedAt: dto.first_lab_ordered_at ?? undefined,
    firstImagingOrderedAt: dto.first_imaging_ordered_at ?? undefined,
    dispositionDecidedAt: dto.disposition_decided_at ?? undefined,
    dischargedAt: dto.discharged_at ?? undefined,
    admittedAt: dto.admitted_at ?? undefined,
    transferredAt: dto.transferred_at ?? undefined,
    lastStaffContactAt: dto.last_staff_contact_at ?? undefined,
    metadata: dto.metadata_json ?? undefined,
    createdAt: dto.created_at,
    updatedAt: dto.updated_at,
    patient: toPatient(dto.patient),
    department: toDepartment(dto.department),
    destinationDepartment: toDepartment(dto.destination_department),
    acuityLevel: toAcuity(dto.acuity_level),
    room: toRoom(dto.room),
    assignedProvider: toUser(dto.assigned_provider),
    triageNurse: toUser(dto.triage_nurse),
    primaryNurse: toUser(dto.primary_nurse),
    timerSummary: toTimer(dto.timer_summary),
  };
}

function toQueues(dto: QueueDto): EDQueueBundle {
  return {
    waitingRoom: dto.waiting_room.map(toEncounter),
    triageQueue: dto.triage_queue.map(toEncounter),
    providerQueue: dto.provider_queue.map(toEncounter),
    labImagingPendingQueue: dto.lab_imaging_pending_queue.map(toEncounter),
    admissionQueue: dto.admission_queue.map(toEncounter),
    dischargeQueue: dto.discharge_queue.map(toEncounter),
    criticalPatientQueue: dto.critical_patient_queue.map(toEncounter),
  };
}

function toEscalation(dto: EscalationDto): EDEscalationEvent {
  return {
    id: dto.id,
    encounterId: dto.encounter_id ?? undefined,
    patientId: dto.patient_id ?? undefined,
    departmentId: dto.department_id ?? undefined,
    alertType: dto.alert_type,
    priority: dto.priority,
    thresholdMinutes: dto.threshold_minutes ?? undefined,
    observedMinutes: dto.observed_minutes ?? undefined,
    message: dto.message,
    status: dto.status,
    dedupeKey: dto.dedupe_key,
    resolvedAt: dto.resolved_at ?? undefined,
    metadata: dto.metadata_json ?? undefined,
    createdAt: dto.created_at,
    updatedAt: dto.updated_at,
    encounter: dto.encounter ? toEncounter(dto.encounter) : undefined,
  };
}

function encounterPayload(payload: EDEncounterPayload) {
  return {
    patient_id: payload.patientId,
    visit_id: payload.visitId,
    department_id: payload.departmentId,
    arrival_mode: payload.arrivalMode,
    ambulance_unit: payload.ambulanceUnit || undefined,
    chief_complaint: payload.chiefComplaint,
    trauma_flag: payload.traumaFlag ?? false,
    infectious_isolation: payload.infectiousIsolation ?? false,
    sepsis_flag: payload.sepsisFlag ?? false,
    stroke_flag: payload.strokeFlag ?? false,
    assigned_provider_id: payload.assignedProviderId,
    primary_nurse_id: payload.primaryNurseId,
    arrived_at: payload.arrivedAt,
    metadata_json: payload.metadata,
  };
}

function triagePayload(payload: EDTriagePayload) {
  return {
    acuity_level_id: payload.acuityLevelId,
    acuity_score: payload.acuityScore,
    chief_complaint: payload.chiefComplaint,
    triage_notes: payload.triageNotes,
    trauma_flag: payload.traumaFlag,
    infectious_isolation: payload.infectiousIsolation,
    sepsis_flag: payload.sepsisFlag,
    stroke_flag: payload.strokeFlag,
  };
}

function dispositionPayload(payload: EDDispositionPayload) {
  return {
    disposition: payload.disposition,
    destination_department_id: payload.destinationDepartmentId,
    destination: payload.destination,
    notes: payload.notes,
    attending_physician_id: payload.attendingPhysicianId,
    primary_nurse_id: payload.primaryNurseId,
    inpatient_bed_id: payload.inpatientBedId,
    finalize: payload.finalize ?? false,
  };
}

export const emergencyApi = {
  dashboard: (params?: { departmentId?: ID }) =>
    apiGet<DashboardDto>(endpoints.ed.dashboard, { params: { department_id: params?.departmentId } }).then((dto): EDDashboard => ({
      generatedAt: dto.generated_at,
      roleBoard: dto.role_board,
      metrics: {
        active: dto.metrics.active,
        waiting: dto.metrics.waiting,
        triage: dto.metrics.triage,
        provider: dto.metrics.provider,
        labImagingPending: dto.metrics.lab_imaging_pending,
        admission: dto.metrics.admission,
        discharge: dto.metrics.discharge,
        critical: dto.metrics.critical,
        ambulanceEnRouteOrArrived: dto.metrics.ambulance_en_route_or_arrived,
        occupiedRooms: dto.metrics.occupied_rooms,
        totalRooms: dto.metrics.total_rooms,
        roomOccupancyRate: dto.metrics.room_occupancy_rate,
        averageWaitMinutes: dto.metrics.average_wait_minutes,
      },
      queues: toQueues(dto.queues),
      rooms: dto.rooms.map((row) => toRoom(row)!),
      acuityLevels: dto.acuity_levels.map((row) => toAcuity(row)!),
      escalations: dto.escalations.map(toEscalation),
    })),
  listEncounters: async (params?: EDEncounterListParams) => {
    const data = await apiGet<EncounterDto[]>(endpoints.ed.encounters, {
      params: {
        ...pageToBackendParams(params),
        department_id: params?.departmentId,
        status: params?.status,
        arrival_mode: params?.arrivalMode,
        acuity_score: params?.acuityScore,
        queue: params?.queue,
        critical_only: params?.criticalOnly,
      },
    });
    return toPaginated(data.map(toEncounter), params);
  },
  createEncounter: (payload: EDEncounterPayload) =>
    apiPost<EncounterDto, ReturnType<typeof encounterPayload>>(endpoints.ed.encounters, encounterPayload(payload)).then(toEncounter),
  triage: (id: ID, payload: EDTriagePayload) =>
    apiPost<EncounterDto, ReturnType<typeof triagePayload>>(endpoints.ed.triage(id), triagePayload(payload)).then(toEncounter),
  assignProvider: (id: ID, payload: EDProviderPayload) =>
    apiPost<EncounterDto, { provider_id: ID; primary_nurse_id?: ID }>(endpoints.ed.provider(id), {
      provider_id: payload.providerId,
      primary_nurse_id: payload.primaryNurseId,
    }).then(toEncounter),
  assignRoom: (id: ID, payload: EDRoomAssignmentPayload) =>
    apiPost<EncounterDto, { room_id: ID; reason?: string }>(endpoints.ed.roomAssignment(id), {
      room_id: payload.roomId,
      reason: payload.reason,
    }).then(toEncounter),
  disposition: (id: ID, payload: EDDispositionPayload) =>
    apiPost<EncounterDto, ReturnType<typeof dispositionPayload>>(endpoints.ed.disposition(id), dispositionPayload(payload)).then(toEncounter),
  listRooms: async (params?: EDRoomListParams) => {
    const data = await apiGet<RoomDto[]>(endpoints.ed.rooms, {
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
  roomBoard: (params?: { departmentId?: ID }) =>
    apiGet<RoomDto[]>(endpoints.ed.roomBoard, { params: { department_id: params?.departmentId } }).then((rows) =>
      rows.map((row) => toRoom(row)!),
    ),
  acuityLevels: () => apiGet<AcuityDto[]>(endpoints.ed.acuityLevels, { params: { active_only: true } }).then((rows) => rows.map((row) => toAcuity(row)!)),
  staffOptions: (params?: { departmentId?: ID }) =>
    apiGet<StaffOptionDto[]>(endpoints.ed.staffOptions, {
      params: { department_id: params?.departmentId },
    }).then((rows) => rows.map((row) => toUser(row)!)),
  escalations: () => apiGet<EscalationDto[]>(endpoints.ed.escalations, { params: { status: "open" } }).then((rows) => rows.map(toEscalation)),
  runEscalations: () => apiPost<EscalationDto[]>(endpoints.ed.runEscalations).then((rows) => rows.map(toEscalation)),
};
