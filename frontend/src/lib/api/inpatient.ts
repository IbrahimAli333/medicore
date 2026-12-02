import { type ID, type ListParams, type Paginated } from "@/types/common";
import {
  type AdmissionSource,
  type AdmissionStatus,
  type AdmitPatientPayload,
  type BedBoardBed,
  type BedBoardRoom,
  type BedBoardWard,
  type BedStatus,
  type BedType,
  type CareTeamAssignment,
  type CareTeamAssignmentPayload,
  type DischargePatientPayload,
  type IcuEscalationPayload,
  type InpatientAdmission,
  type InpatientAdmissionPayload,
  type InpatientAuditEvent,
  type InpatientBed,
  type InpatientBedAssignment,
  type InpatientBedUpdatePayload,
  type InpatientDashboardSummary,
  type InpatientDepartmentSummary,
  type InpatientItemSummary,
  type InpatientMedicationQueueItem,
  type InpatientMovement,
  type InpatientPatientSummary,
  type InpatientRoom,
  type InpatientStaffSummary,
  type InpatientStockLocationSummary,
  type InpatientSupplyUsage,
  type InpatientSupplyUsagePayload,
  type InpatientTask,
  type InpatientTaskPayload,
  type InpatientTaskStatus,
  type InpatientTaskType,
  type InpatientTransferRequest,
  type InpatientUserSummary,
  type InpatientVitalSign,
  type InpatientVitalSignPayload,
  type RoomStatus,
  type RoomType,
  type TransferPatientPayload,
  type TransferRequestDecisionPayload,
  type TransferRequestPayload,
  type TransferRequestStatus,
  type WardStatus,
  type InpatientWard,
} from "@/types/inpatient";

import { apiGet, apiPatch, apiPost } from "./client";
import { endpoints } from "./endpoints";
import { type components } from "./generated";
import { clampBackendPageSize } from "./pagination";

export interface InpatientWardListParams extends ListParams {
  departmentId?: ID;
  careSetting?: string;
  isIcu?: boolean;
  status?: WardStatus;
  isActive?: boolean;
}

export interface InpatientRoomListParams extends ListParams {
  wardId?: ID;
  status?: RoomStatus;
  roomType?: RoomType;
}

export interface InpatientBedListParams extends ListParams {
  wardId?: ID;
  roomId?: ID;
  status?: BedStatus;
  bedType?: BedType;
  isIcu?: boolean;
  isolation?: boolean;
  availableOnly?: boolean;
}

export interface InpatientAdmissionListParams extends ListParams {
  patientId?: ID;
  wardId?: ID;
  departmentId?: ID;
  attendingPhysicianId?: ID;
  primaryNurseId?: ID;
  status?: AdmissionStatus;
  source?: AdmissionSource;
  isIcu?: boolean;
  dischargeQueue?: boolean;
}

export interface InpatientTransferQueueParams extends ListParams {
  status?: TransferRequestStatus;
  wardId?: ID;
}

export interface InpatientTaskListParams extends ListParams {
  admissionId?: ID;
  assignedToId?: ID;
  status?: InpatientTaskStatus;
  taskType?: InpatientTaskType;
  dueBefore?: string;
}

export interface InpatientVitalListParams extends ListParams {
  admissionId?: ID;
  patientId?: ID;
  criticalOnly?: boolean;
}

export interface InpatientAuditListParams extends ListParams {
  admissionId?: ID;
  patientId?: ID;
  entityType?: string;
  entityId?: string;
}

type UserDto = components["schemas"]["InpatientUserRead"];
type PatientDto = components["schemas"]["InpatientPatientRead"];
type DepartmentDto = components["schemas"]["InpatientDepartmentRead"];
type StockLocationDto = components["schemas"]["InpatientStockLocationRead"];
type StaffDto = components["schemas"]["InpatientStaffRead"];
type ItemDto = components["schemas"]["InpatientItemRead"];
type WardDto = components["schemas"]["WardRead"];
type RoomDto = components["schemas"]["RoomRead"];
type BedDto = components["schemas"]["BedRead"];
type BedAssignmentDto = components["schemas"]["BedAssignmentRead"];
type CareTeamDto = components["schemas"]["CareTeamAssignmentRead"];
type AdmissionDto = components["schemas"]["AdmissionRead"];
type MovementDto = components["schemas"]["MovementRead"];
type TransferRequestDto = components["schemas"]["TransferRequestRead"];
type TaskDto = components["schemas"]["InpatientTaskRead"];
type VitalDto = components["schemas"]["VitalSignRead"];
type SupplyUsageDto = components["schemas"]["SupplyUsageRead"];
type BedBoardBedDto = components["schemas"]["BedBoardBed"];
type BedBoardRoomDto = components["schemas"]["BedBoardRoom"];
type BedBoardWardDto = components["schemas"]["BedBoardWard"];
type DashboardDto = components["schemas"]["InpatientDashboardRead"];
type MedicationQueueDto = components["schemas"]["MedicationOrderRead"];
type AuditDto = components["schemas"]["InpatientAuditEventRead"];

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

function nullable(value?: string | null) {
  const trimmed = value?.trim();
  return trimmed ? trimmed : null;
}

function patientName(patient?: InpatientPatientSummary | null) {
  if (!patient) return "Unknown patient";
  return [patient.firstName, patient.middleName, patient.lastName].filter(Boolean).join(" ");
}

function bedType(value: string): BedType {
  if (value === "icu" || value === "isolation" || value === "bariatric" || value === "pediatric") return value;
  return "standard";
}

function bedStatus(value: string): BedStatus {
  if (
    value === "occupied" ||
    value === "cleaning" ||
    value === "maintenance" ||
    value === "out_of_service" ||
    value === "reserved"
  ) {
    return value;
  }
  return "available";
}

function roomType(value: string): RoomType {
  if (value === "private" || value === "semi_private" || value === "icu" || value === "isolation") return value;
  return "standard";
}

function roomStatus(value: string): RoomStatus {
  if (value === "maintenance" || value === "out_of_service") return value;
  return "active";
}

function wardStatus(value: string): WardStatus {
  if (value === "maintenance" || value === "out_of_service") return value;
  return "active";
}

function toUser(dto?: UserDto | null): InpatientUserSummary | undefined {
  return dto ? { id: dto.id, fullName: dto.full_name, role: dto.role } : undefined;
}

function toPatient(dto?: PatientDto | null): InpatientPatientSummary | undefined {
  return dto
    ? {
        id: dto.id,
        mrn: dto.medical_record_number,
        firstName: dto.first_name,
        middleName: dto.middle_name ?? undefined,
        lastName: dto.last_name,
        dateOfBirth: dto.date_of_birth ?? undefined,
        gender: dto.gender ?? undefined,
        allergies: dto.allergies ?? undefined,
      }
    : undefined;
}

function toDepartment(dto?: DepartmentDto | null): InpatientDepartmentSummary | undefined {
  return dto
    ? {
        id: dto.id,
        code: dto.code,
        name: dto.name,
        careSetting: dto.care_setting as InpatientDepartmentSummary["careSetting"],
      }
    : undefined;
}

function toStockLocation(dto?: StockLocationDto | null): InpatientStockLocationSummary | undefined {
  return dto
    ? {
        id: dto.id,
        name: dto.name,
        code: dto.code,
        careSetting: dto.care_setting as InpatientStockLocationSummary["careSetting"],
        locationType: dto.location_type,
      }
    : undefined;
}

function toStaff(dto?: StaffDto | null): InpatientStaffSummary | undefined {
  return dto
    ? {
        id: dto.id,
        employeeId: dto.employee_id,
        title: dto.title ?? undefined,
        user: toUser(dto.user),
      }
    : undefined;
}

function toItem(dto?: ItemDto | null): InpatientItemSummary | undefined {
  return dto
    ? {
        id: dto.id,
        itemCode: dto.item_code,
        name: dto.name,
        itemType: dto.item_type,
      }
    : undefined;
}

function toWard(dto?: WardDto | null): InpatientWard | undefined {
  return dto
    ? {
        id: dto.id,
        name: dto.name,
        code: dto.code,
        departmentId: dto.department_id ?? undefined,
        stockLocationId: dto.stock_location_id ?? undefined,
        careSetting: dto.care_setting as InpatientWard["careSetting"],
        floor: dto.floor ?? undefined,
        specialty: dto.specialty ?? undefined,
        genderRestriction: dto.gender_restriction as InpatientWard["genderRestriction"],
        isIcu: dto.is_icu,
        isolationCapable: dto.isolation_capable,
        status: dto.status,
        isActive: dto.is_active,
        notes: dto.notes ?? undefined,
        createdAt: dto.created_at,
        updatedAt: dto.updated_at,
        department: toDepartment(dto.department),
        stockLocation: toStockLocation(dto.stock_location),
        totalBeds: dto.total_beds ?? 0,
        occupiedBeds: dto.occupied_beds ?? 0,
        availableBeds: dto.available_beds ?? 0,
        cleaningBeds: dto.cleaning_beds ?? 0,
        outOfServiceBeds: dto.out_of_service_beds ?? 0,
        occupancyRate: dto.occupancy_rate ?? 0,
      }
    : undefined;
}

function toRoom(dto?: RoomDto | null): InpatientRoom | undefined {
  return dto
    ? {
        id: dto.id,
        wardId: dto.ward_id,
        roomNumber: dto.room_number,
        name: dto.name ?? undefined,
        roomType: dto.room_type,
        genderRestriction: dto.gender_restriction as InpatientRoom["genderRestriction"],
        isIcu: dto.is_icu,
        isolationCapable: dto.isolation_capable,
        status: dto.status,
        notes: dto.notes ?? undefined,
        createdAt: dto.created_at,
        updatedAt: dto.updated_at,
        ward: toWard(dto.ward),
      }
    : undefined;
}

function toBed(dto?: BedDto | null): InpatientBed | undefined {
  return dto
    ? {
        id: dto.id,
        wardId: dto.ward_id,
        roomId: dto.room_id,
        bedNumber: dto.bed_number,
        label: dto.label ?? undefined,
        bedType: dto.bed_type,
        status: dto.status,
        genderRestriction: dto.gender_restriction as InpatientBed["genderRestriction"],
        isIcu: dto.is_icu,
        isolation: dto.isolation,
        outOfServiceReason: dto.out_of_service_reason ?? undefined,
        lastCleanedAt: dto.last_cleaned_at ?? undefined,
        notes: dto.notes ?? undefined,
        createdAt: dto.created_at,
        updatedAt: dto.updated_at,
        ward: toWard(dto.ward),
        room: toRoom(dto.room),
      }
    : undefined;
}

function toBedAssignment(dto: BedAssignmentDto): InpatientBedAssignment {
  return {
    id: dto.id,
    admissionId: dto.admission_id,
    patientId: dto.patient_id,
    wardId: dto.ward_id,
    roomId: dto.room_id,
    bedId: dto.bed_id,
    assignmentReason: dto.assignment_reason ?? undefined,
    startedAt: dto.started_at,
    endedAt: dto.ended_at ?? undefined,
    isActive: dto.is_active,
    initiatedById: dto.initiated_by_id ?? undefined,
    ward: toWard(dto.ward),
    room: toRoom(dto.room),
    bed: toBed(dto.bed),
    initiatedBy: toUser(dto.initiated_by),
  };
}

function toCareTeam(dto: CareTeamDto): CareTeamAssignment {
  return {
    id: dto.id,
    admissionId: dto.admission_id,
    staffProfileId: dto.staff_profile_id ?? undefined,
    userId: dto.user_id ?? undefined,
    role: dto.role,
    shiftStartAt: dto.shift_start_at ?? undefined,
    shiftEndAt: dto.shift_end_at ?? undefined,
    isActive: dto.is_active,
    assignedById: dto.assigned_by_id ?? undefined,
    createdAt: dto.created_at,
    updatedAt: dto.updated_at,
    staffProfile: toStaff(dto.staff_profile),
    user: toUser(dto.user),
    assignedBy: toUser(dto.assigned_by),
  };
}

function toAdmission(dto: AdmissionDto): InpatientAdmission {
  return {
    id: dto.id,
    admissionNumber: dto.admission_number,
    patientId: dto.patient_id,
    visitId: dto.visit_id ?? undefined,
    appointmentId: dto.appointment_id ?? undefined,
    departmentId: dto.department_id ?? undefined,
    currentWardId: dto.current_ward_id ?? undefined,
    currentRoomId: dto.current_room_id ?? undefined,
    currentBedId: dto.current_bed_id ?? undefined,
    attendingPhysicianId: dto.attending_physician_id,
    primaryNurseId: dto.primary_nurse_id ?? undefined,
    admissionReason: dto.admission_reason,
    admissionSource: dto.admission_source,
    status: dto.status,
    isolationRequired: dto.isolation_required,
    isIcu: dto.is_icu,
    dischargeReadyAt: dto.discharge_ready_at ?? undefined,
    expectedDischargeAt: dto.expected_discharge_at ?? undefined,
    admittedAt: dto.admitted_at ?? undefined,
    dischargedAt: dto.discharged_at ?? undefined,
    dischargeDisposition: dto.discharge_disposition ?? undefined,
    dischargeNotes: dto.discharge_notes ?? undefined,
    notes: dto.notes ?? undefined,
    metadata: dto.metadata_json ?? undefined,
    createdAt: dto.created_at,
    updatedAt: dto.updated_at,
    patient: toPatient(dto.patient),
    department: toDepartment(dto.department),
    currentWard: toWard(dto.current_ward),
    currentRoom: toRoom(dto.current_room),
    currentBed: toBed(dto.current_bed),
    attendingPhysician: toUser(dto.attending_physician),
    primaryNurse: toUser(dto.primary_nurse),
    bedAssignments: (dto.bed_assignments ?? []).map(toBedAssignment),
    careTeamAssignments: (dto.care_team_assignments ?? []).map(toCareTeam),
  };
}

function toMovement(dto: MovementDto): InpatientMovement {
  return {
    id: dto.id,
    admissionId: dto.admission_id,
    patientId: dto.patient_id,
    movementType: dto.movement_type,
    fromWardId: dto.from_ward_id ?? undefined,
    fromRoomId: dto.from_room_id ?? undefined,
    fromBedId: dto.from_bed_id ?? undefined,
    toWardId: dto.to_ward_id ?? undefined,
    toRoomId: dto.to_room_id ?? undefined,
    toBedId: dto.to_bed_id ?? undefined,
    reason: dto.reason ?? undefined,
    initiatedById: dto.initiated_by_id ?? undefined,
    occurredAt: dto.occurred_at,
    metadata: dto.metadata_json ?? undefined,
    createdAt: dto.created_at,
    initiatedBy: toUser(dto.initiated_by),
  };
}

function toTransferRequest(dto: TransferRequestDto): InpatientTransferRequest {
  return {
    id: dto.id,
    admissionId: dto.admission_id,
    patientId: dto.patient_id,
    fromWardId: dto.from_ward_id ?? undefined,
    fromRoomId: dto.from_room_id ?? undefined,
    fromBedId: dto.from_bed_id ?? undefined,
    requestedWardId: dto.requested_ward_id ?? undefined,
    requestedRoomId: dto.requested_room_id ?? undefined,
    requestedBedId: dto.requested_bed_id ?? undefined,
    priority: dto.priority,
    reason: dto.reason,
    status: dto.status,
    requestedById: dto.requested_by_id ?? undefined,
    requestedAt: dto.requested_at,
    completedById: dto.completed_by_id ?? undefined,
    completedAt: dto.completed_at ?? undefined,
    cancelledById: dto.cancelled_by_id ?? undefined,
    cancelledAt: dto.cancelled_at ?? undefined,
    notes: dto.notes ?? undefined,
    createdAt: dto.created_at,
    updatedAt: dto.updated_at,
    admission: dto.admission ? toAdmission(dto.admission) : undefined,
    patient: toPatient(dto.patient),
    requestedWard: toWard(dto.requested_ward),
    requestedRoom: toRoom(dto.requested_room),
    requestedBed: toBed(dto.requested_bed),
  };
}

function toTask(dto: TaskDto): InpatientTask {
  return {
    id: dto.id,
    admissionId: dto.admission_id,
    patientId: dto.patient_id,
    assignedToId: dto.assigned_to_id ?? undefined,
    assignedStaffProfileId: dto.assigned_staff_profile_id ?? undefined,
    taskType: dto.task_type,
    priority: dto.priority,
    status: dto.status,
    title: dto.title,
    description: dto.description ?? undefined,
    dueAt: dto.due_at ?? undefined,
    completedAt: dto.completed_at ?? undefined,
    completedById: dto.completed_by_id ?? undefined,
    createdById: dto.created_by_id ?? undefined,
    updatedById: dto.updated_by_id ?? undefined,
    createdAt: dto.created_at,
    updatedAt: dto.updated_at,
    patient: toPatient(dto.patient),
    assignedTo: toUser(dto.assigned_to),
  };
}

function toVital(dto: VitalDto): InpatientVitalSign {
  return {
    id: dto.id,
    admissionId: dto.admission_id,
    patientId: dto.patient_id,
    recordedById: dto.recorded_by_id ?? undefined,
    recordedAt: dto.recorded_at,
    temperatureC: dto.temperature_c ?? undefined,
    heartRate: dto.heart_rate ?? undefined,
    systolicBp: dto.systolic_bp ?? undefined,
    diastolicBp: dto.diastolic_bp ?? undefined,
    respiratoryRate: dto.respiratory_rate ?? undefined,
    oxygenSaturation: dto.oxygen_saturation ?? undefined,
    painScore: dto.pain_score ?? undefined,
    isCritical: dto.is_critical,
    notes: dto.notes ?? undefined,
    createdAt: dto.created_at,
    patient: toPatient(dto.patient),
    recordedBy: toUser(dto.recorded_by),
  };
}

function toSupplyUsage(dto: SupplyUsageDto): InpatientSupplyUsage {
  return {
    id: dto.id,
    admissionId: dto.admission_id,
    patientId: dto.patient_id,
    wardId: dto.ward_id ?? undefined,
    stockLocationId: dto.stock_location_id ?? undefined,
    itemId: dto.item_id,
    stockLotId: dto.stock_lot_id ?? undefined,
    movementId: dto.movement_id ?? undefined,
    quantity: dto.quantity,
    reason: dto.reason ?? undefined,
    notes: dto.notes ?? undefined,
    usedById: dto.used_by_id ?? undefined,
    usedAt: dto.used_at,
    createdAt: dto.created_at,
    item: toItem(dto.item),
    usedBy: toUser(dto.used_by),
  };
}

function toBoardBed(dto: BedBoardBedDto): BedBoardBed {
  return {
    id: dto.id,
    bedNumber: dto.bed_number,
    label: dto.label ?? undefined,
    bedType: bedType(dto.bed_type),
    status: bedStatus(dto.status),
    isIcu: dto.is_icu,
    isolation: dto.isolation,
    genderRestriction: dto.gender_restriction as BedBoardBed["genderRestriction"],
    admission: dto.admission ? toAdmission(dto.admission) : undefined,
  };
}

function toBoardRoom(dto: BedBoardRoomDto): BedBoardRoom {
  return {
    id: dto.id,
    roomNumber: dto.room_number,
    name: dto.name ?? undefined,
    roomType: roomType(dto.room_type),
    status: roomStatus(dto.status),
    isIcu: dto.is_icu,
    isolationCapable: dto.isolation_capable,
    beds: dto.beds.map(toBoardBed),
  };
}

function toBoardWard(dto: BedBoardWardDto): BedBoardWard {
  return {
    id: dto.id,
    name: dto.name,
    code: dto.code,
    departmentId: dto.department_id ?? undefined,
    isIcu: dto.is_icu,
    isolationCapable: dto.isolation_capable,
    status: wardStatus(dto.status),
    totalBeds: dto.total_beds,
    occupiedBeds: dto.occupied_beds,
    availableBeds: dto.available_beds,
    cleaningBeds: dto.cleaning_beds,
    outOfServiceBeds: dto.out_of_service_beds,
    occupancyRate: dto.occupancy_rate,
    rooms: dto.rooms.map(toBoardRoom),
  };
}

function toDashboard(dto: DashboardDto): InpatientDashboardSummary {
  return {
    activeAdmissions: dto.active_admissions,
    pendingAdmissions: dto.pending_admissions,
    transferQueue: dto.transfer_queue,
    dischargeQueue: dto.discharge_queue,
    icuPatients: dto.icu_patients,
    medicationDue: dto.medication_due,
    openTasks: dto.open_tasks,
    overdueTasks: dto.overdue_tasks,
    criticalVitals: dto.critical_vitals,
    occupancy: {
      totalBeds: dto.occupancy.total_beds,
      occupiedBeds: dto.occupancy.occupied_beds,
      availableBeds: dto.occupancy.available_beds,
      cleaningBeds: dto.occupancy.cleaning_beds,
      outOfServiceBeds: dto.occupancy.out_of_service_beds,
      reservedBeds: dto.occupancy.reserved_beds,
      occupancyRate: dto.occupancy.occupancy_rate,
    },
    wardOccupancy: dto.ward_occupancy.map(toBoardWard),
  };
}

function toMedicationQueueItem(dto: MedicationQueueDto): InpatientMedicationQueueItem {
  const patient = toPatient(dto.patient);
  return {
    id: dto.id,
    orderNumber: dto.order_number,
    admissionId: dto.admission_id ?? undefined,
    patientId: dto.patient_id,
    patientName: patientName(patient),
    patientMrn: patient?.mrn ?? "-",
    medicationName: dto.medication_name,
    dose: dto.dose,
    doseUnit: dto.dose_unit ?? undefined,
    route: dto.route,
    frequency: dto.frequency,
    status: dto.status,
    priority: dto.priority,
    nextDueAt: dto.next_due_at ?? undefined,
    highAlert: dto.high_alert,
    hasWarnings: dto.has_warnings,
  };
}

function toAudit(dto: AuditDto): InpatientAuditEvent {
  return {
    id: dto.id,
    actorId: dto.actor_id ?? undefined,
    entityType: dto.entity_type,
    entityId: dto.entity_id ?? undefined,
    action: dto.action,
    admissionId: dto.admission_id ?? undefined,
    patientId: dto.patient_id ?? undefined,
    wardId: dto.ward_id ?? undefined,
    bedId: dto.bed_id ?? undefined,
    details: dto.details ?? undefined,
    createdAt: dto.created_at,
  };
}

function admissionPayload(payload: InpatientAdmissionPayload) {
  return {
    patient_id: payload.patientId,
    visit_id: payload.visitId ?? null,
    appointment_id: payload.appointmentId ?? null,
    department_id: payload.departmentId ?? null,
    current_ward_id: payload.currentWardId ?? null,
    current_room_id: payload.currentRoomId ?? null,
    current_bed_id: payload.currentBedId ?? null,
    attending_physician_id: payload.attendingPhysicianId,
    primary_nurse_id: payload.primaryNurseId ?? null,
    admission_reason: payload.admissionReason,
    admission_source: payload.admissionSource,
    status: payload.status ?? "pending",
    isolation_required: payload.isolationRequired ?? false,
    is_icu: payload.isIcu ?? false,
    discharge_ready_at: payload.dischargeReadyAt ?? null,
    expected_discharge_at: payload.expectedDischargeAt ?? null,
    admitted_at: payload.admittedAt ?? null,
    notes: nullable(payload.notes),
  };
}

function admitPayload(payload: AdmitPatientPayload) {
  return {
    ward_id: payload.wardId ?? null,
    room_id: payload.roomId ?? null,
    bed_id: payload.bedId ?? null,
    admitted_at: payload.admittedAt ?? null,
    assignment_reason: nullable(payload.assignmentReason),
    notes: nullable(payload.notes),
  };
}

function transferPayload(payload: TransferPatientPayload) {
  return {
    ward_id: payload.wardId ?? null,
    room_id: payload.roomId ?? null,
    bed_id: payload.bedId,
    reason: payload.reason,
    occurred_at: payload.occurredAt ?? null,
    transfer_request_id: payload.transferRequestId ?? null,
  };
}

function dischargePayload(payload: DischargePatientPayload) {
  return {
    disposition: nullable(payload.disposition),
    notes: nullable(payload.notes),
    discharged_at: payload.dischargedAt ?? null,
    bed_status: payload.bedStatus ?? "cleaning",
  };
}

function icuPayload(payload: IcuEscalationPayload) {
  return {
    bed_id: payload.bedId,
    reason: payload.reason,
    occurred_at: payload.occurredAt ?? null,
  };
}

function careTeamPayload(payload: CareTeamAssignmentPayload) {
  return {
    staff_profile_id: payload.staffProfileId ?? null,
    user_id: payload.userId ?? null,
    role: payload.role,
    shift_start_at: payload.shiftStartAt ?? null,
    shift_end_at: payload.shiftEndAt ?? null,
    is_active: payload.isActive ?? true,
  };
}

function transferRequestPayload(payload: TransferRequestPayload) {
  return {
    requested_ward_id: payload.requestedWardId ?? null,
    requested_room_id: payload.requestedRoomId ?? null,
    requested_bed_id: payload.requestedBedId ?? null,
    priority: payload.priority ?? "routine",
    reason: payload.reason,
    notes: nullable(payload.notes),
  };
}

function transferDecisionPayload(payload: TransferRequestDecisionPayload) {
  return {
    bed_id: payload.bedId ?? null,
    notes: nullable(payload.notes),
    reason: nullable(payload.reason),
  };
}

function taskPayload(payload: InpatientTaskPayload) {
  return {
    admission_id: payload.admissionId,
    assigned_to_id: payload.assignedToId ?? null,
    assigned_staff_profile_id: payload.assignedStaffProfileId ?? null,
    task_type: payload.taskType ?? "task",
    priority: payload.priority ?? "routine",
    status: payload.status ?? "open",
    title: payload.title,
    description: nullable(payload.description),
    due_at: payload.dueAt ?? null,
  };
}

function vitalPayload(payload: InpatientVitalSignPayload) {
  return {
    admission_id: payload.admissionId,
    recorded_at: payload.recordedAt ?? null,
    temperature_c: payload.temperatureC ?? null,
    heart_rate: payload.heartRate ?? null,
    systolic_bp: payload.systolicBp ?? null,
    diastolic_bp: payload.diastolicBp ?? null,
    respiratory_rate: payload.respiratoryRate ?? null,
    oxygen_saturation: payload.oxygenSaturation ?? null,
    pain_score: payload.painScore ?? null,
    is_critical: payload.isCritical ?? false,
    notes: nullable(payload.notes),
  };
}

function supplyPayload(payload: InpatientSupplyUsagePayload) {
  return {
    item_id: payload.itemId,
    quantity: payload.quantity,
    location_id: payload.locationId ?? null,
    stock_lot_id: payload.stockLotId ?? null,
    reason: nullable(payload.reason),
    notes: nullable(payload.notes),
  };
}

function bedUpdatePayload(payload: InpatientBedUpdatePayload) {
  return {
    ward_id: payload.wardId,
    room_id: payload.roomId,
    bed_number: payload.bedNumber,
    label: nullable(payload.label),
    bed_type: payload.bedType,
    status: payload.status,
    gender_restriction: payload.genderRestriction,
    is_icu: payload.isIcu,
    isolation: payload.isolation,
    out_of_service_reason: nullable(payload.outOfServiceReason),
    last_cleaned_at: payload.lastCleanedAt,
    notes: nullable(payload.notes),
  };
}

export const inpatientApi = {
  dashboard: (params?: { wardId?: ID; departmentId?: ID }) =>
    apiGet<DashboardDto>(endpoints.inpatient.dashboard, {
      params: { ward_id: params?.wardId, department_id: params?.departmentId },
    }).then(toDashboard),

  bedBoard: (params?: { wardId?: ID; departmentId?: ID }) =>
    apiGet<BedBoardWardDto[]>(endpoints.inpatient.bedBoard, {
      params: { ward_id: params?.wardId, department_id: params?.departmentId },
    }).then((rows) => rows.map(toBoardWard)),

  listWards: async (params?: InpatientWardListParams) => {
    const data = await apiGet<WardDto[]>(endpoints.inpatient.wards, {
      params: {
        ...pageToBackendParams(params),
        department_id: params?.departmentId,
        care_setting: params?.careSetting,
        is_icu: params?.isIcu,
        status: params?.status,
        is_active: params?.isActive,
      },
    });
    return toPaginated(data.map((row) => toWard(row)!), params);
  },

  listRooms: async (params?: InpatientRoomListParams) => {
    const data = await apiGet<RoomDto[]>(endpoints.inpatient.rooms, {
      params: {
        ...pageToBackendParams(params),
        ward_id: params?.wardId,
        status: params?.status,
        room_type: params?.roomType,
      },
    });
    return toPaginated(data.map((row) => toRoom(row)!), params);
  },

  listBeds: async (params?: InpatientBedListParams) => {
    const data = await apiGet<BedDto[]>(endpoints.inpatient.beds, {
      params: {
        ...pageToBackendParams(params),
        ward_id: params?.wardId,
        room_id: params?.roomId,
        status: params?.status,
        bed_type: params?.bedType,
        is_icu: params?.isIcu,
        isolation: params?.isolation,
        available_only: params?.availableOnly,
      },
    });
    return toPaginated(data.map((row) => toBed(row)!), params);
  },

  updateBed: (id: ID, payload: InpatientBedUpdatePayload) =>
    apiPatch<BedDto, ReturnType<typeof bedUpdatePayload>>(endpoints.inpatient.bed(id), bedUpdatePayload(payload)).then(
      (row) => toBed(row)!,
    ),

  listAdmissions: async (params?: InpatientAdmissionListParams) => {
    const data = await apiGet<AdmissionDto[]>(endpoints.inpatient.admissions, {
      params: {
        ...pageToBackendParams(params),
        patient_id: params?.patientId,
        ward_id: params?.wardId,
        department_id: params?.departmentId,
        attending_physician_id: params?.attendingPhysicianId,
        primary_nurse_id: params?.primaryNurseId,
        status: params?.status,
        source: params?.source,
        is_icu: params?.isIcu,
        discharge_queue: params?.dischargeQueue,
      },
    });
    return toPaginated(data.map(toAdmission), params);
  },

  createAdmission: (payload: InpatientAdmissionPayload) =>
    apiPost<AdmissionDto, ReturnType<typeof admissionPayload>>(
      endpoints.inpatient.admissions,
      admissionPayload(payload),
    ).then(toAdmission),

  getAdmission: (id: ID) => apiGet<AdmissionDto>(endpoints.inpatient.admission(id)).then(toAdmission),

  updateAdmission: (id: ID, payload: Partial<InpatientAdmissionPayload>) =>
    apiPatch<AdmissionDto, Partial<ReturnType<typeof admissionPayload>>>(
      endpoints.inpatient.admission(id),
      admissionPayload(payload as InpatientAdmissionPayload),
    ).then(toAdmission),

  admit: (id: ID, payload: AdmitPatientPayload) =>
    apiPost<AdmissionDto, ReturnType<typeof admitPayload>>(
      endpoints.inpatient.admit(id),
      admitPayload(payload),
    ).then(toAdmission),

  transfer: (id: ID, payload: TransferPatientPayload) =>
    apiPost<AdmissionDto, ReturnType<typeof transferPayload>>(
      endpoints.inpatient.transfer(id),
      transferPayload(payload),
    ).then(toAdmission),

  discharge: (id: ID, payload: DischargePatientPayload) =>
    apiPost<AdmissionDto, ReturnType<typeof dischargePayload>>(
      endpoints.inpatient.discharge(id),
      dischargePayload(payload),
    ).then(toAdmission),

  markDeceased: (id: ID, payload: DischargePatientPayload) =>
    apiPost<AdmissionDto, ReturnType<typeof dischargePayload>>(
      endpoints.inpatient.deceased(id),
      dischargePayload(payload),
    ).then(toAdmission),

  icuEscalate: (id: ID, payload: IcuEscalationPayload) =>
    apiPost<AdmissionDto, ReturnType<typeof icuPayload>>(
      endpoints.inpatient.icuEscalate(id),
      icuPayload(payload),
    ).then(toAdmission),

  listMovements: (admissionId: ID) =>
    apiGet<MovementDto[]>(endpoints.inpatient.movements(admissionId)).then((rows) => rows.map(toMovement)),

  listCareTeam: (admissionId: ID, activeOnly?: boolean) =>
    apiGet<CareTeamDto[]>(endpoints.inpatient.careTeam(admissionId), {
      params: { active_only: activeOnly },
    }).then((rows) => rows.map(toCareTeam)),

  addCareTeam: (admissionId: ID, payload: CareTeamAssignmentPayload) =>
    apiPost<CareTeamDto, ReturnType<typeof careTeamPayload>>(
      endpoints.inpatient.careTeam(admissionId),
      careTeamPayload(payload),
    ).then(toCareTeam),

  updateCareTeam: (assignmentId: ID, payload: Partial<CareTeamAssignmentPayload>) =>
    apiPatch<CareTeamDto, Partial<ReturnType<typeof careTeamPayload>>>(
      endpoints.inpatient.careTeamAssignment(assignmentId),
      careTeamPayload(payload as CareTeamAssignmentPayload),
    ).then(toCareTeam),

  createTransferRequest: (admissionId: ID, payload: TransferRequestPayload) =>
    apiPost<TransferRequestDto, ReturnType<typeof transferRequestPayload>>(
      endpoints.inpatient.transferRequests(admissionId),
      transferRequestPayload(payload),
    ).then(toTransferRequest),

  listTransferQueue: async (params?: InpatientTransferQueueParams) => {
    const data = await apiGet<TransferRequestDto[]>(endpoints.inpatient.transferQueue, {
      params: {
        ...pageToBackendParams(params),
        status: params?.status,
        ward_id: params?.wardId,
      },
    });
    return toPaginated(data.map(toTransferRequest), params);
  },

  dischargeQueue: async (params?: ListParams) => {
    const data = await apiGet<AdmissionDto[]>(endpoints.inpatient.dischargeQueue, {
      params: pageToBackendParams(params),
    });
    return toPaginated(data.map(toAdmission), params);
  },

  completeTransferRequest: (id: ID, payload: TransferRequestDecisionPayload) =>
    apiPost<AdmissionDto, ReturnType<typeof transferDecisionPayload>>(
      endpoints.inpatient.completeTransferRequest(id),
      transferDecisionPayload(payload),
    ).then(toAdmission),

  cancelTransferRequest: (id: ID, payload: TransferRequestDecisionPayload) =>
    apiPost<TransferRequestDto, ReturnType<typeof transferDecisionPayload>>(
      endpoints.inpatient.cancelTransferRequest(id),
      transferDecisionPayload(payload),
    ).then(toTransferRequest),

  medicationQueue: async (params?: ListParams & { admissionId?: ID; dueBefore?: string }) => {
    const data = await apiGet<MedicationQueueDto[]>(endpoints.inpatient.medicationQueue, {
      params: {
        ...pageToBackendParams(params),
        admission_id: params?.admissionId,
        due_before: params?.dueBefore,
      },
    });
    return toPaginated(data.map(toMedicationQueueItem), params);
  },

  taskQueue: async (params?: InpatientTaskListParams) => {
    const data = await apiGet<TaskDto[]>(endpoints.inpatient.taskQueue, {
      params: {
        ...pageToBackendParams(params),
        admission_id: params?.admissionId,
        assigned_to_id: params?.assignedToId,
        status: params?.status,
        task_type: params?.taskType,
        due_before: params?.dueBefore,
      },
    });
    return toPaginated(data.map(toTask), params);
  },

  icuOverview: async (params?: ListParams) => {
    const data = await apiGet<AdmissionDto[]>(endpoints.inpatient.icu, {
      params: pageToBackendParams(params),
    });
    return toPaginated(data.map(toAdmission), params);
  },

  createTask: (payload: InpatientTaskPayload) =>
    apiPost<TaskDto, ReturnType<typeof taskPayload>>(endpoints.inpatient.tasks, taskPayload(payload)).then(toTask),

  updateTask: (id: ID, payload: Partial<InpatientTaskPayload>) =>
    apiPatch<TaskDto, Partial<ReturnType<typeof taskPayload>>>(
      endpoints.inpatient.task(id),
      taskPayload(payload as InpatientTaskPayload),
    ).then(toTask),

  completeTask: (id: ID) => apiPost<TaskDto, Record<string, never>>(endpoints.inpatient.completeTask(id), {}).then(toTask),

  listVitals: async (params?: InpatientVitalListParams) => {
    const data = await apiGet<VitalDto[]>(endpoints.inpatient.vitals, {
      params: {
        ...pageToBackendParams(params),
        admission_id: params?.admissionId,
        patient_id: params?.patientId,
        critical_only: params?.criticalOnly,
      },
    });
    return toPaginated(data.map(toVital), params);
  },

  createVital: (payload: InpatientVitalSignPayload) =>
    apiPost<VitalDto, ReturnType<typeof vitalPayload>>(endpoints.inpatient.vitals, vitalPayload(payload)).then(toVital),

  consumeSupply: (admissionId: ID, payload: InpatientSupplyUsagePayload) =>
    apiPost<SupplyUsageDto[], ReturnType<typeof supplyPayload>>(
      endpoints.inpatient.consumeSupply(admissionId),
      supplyPayload(payload),
    ).then((rows) => rows.map(toSupplyUsage)),

  listAuditEvents: async (params?: InpatientAuditListParams) => {
    const data = await apiGet<AuditDto[]>(endpoints.inpatient.auditEvents, {
      params: {
        ...pageToBackendParams(params),
        admission_id: params?.admissionId,
        patient_id: params?.patientId,
        entity_type: params?.entityType,
        entity_id: params?.entityId,
      },
    });
    return toPaginated(data.map(toAudit), params);
  },
};
