import { type CareSetting } from "@/types/inventory";

import { type ID, type ISODateString } from "./common";

export type AdmissionSource = "emergency" | "ambulator" | "transfer" | "surgery";
export type AdmissionStatus = "pending" | "admitted" | "transferred" | "discharged" | "deceased";
export type WardStatus = "active" | "maintenance" | "out_of_service";
export type RoomStatus = "active" | "maintenance" | "out_of_service";
export type RoomType = "standard" | "private" | "semi_private" | "icu" | "isolation";
export type BedStatus = "available" | "occupied" | "cleaning" | "maintenance" | "out_of_service" | "reserved";
export type BedType = "standard" | "icu" | "isolation" | "bariatric" | "pediatric";
export type GenderRestriction = "male" | "female" | "other";
export type MovementType =
  | "admission"
  | "bed_assignment"
  | "bed_transfer"
  | "room_transfer"
  | "ward_transfer"
  | "discharge"
  | "deceased"
  | "icu_escalation";
export type CareTeamRole = "attending" | "nurse" | "charge_nurse" | "care_team" | "consulting";
export type TransferRequestStatus = "pending" | "completed" | "cancelled";
export type OperationalPriority = "routine" | "urgent" | "stat";
export type InpatientTaskType =
  | "vitals"
  | "medication"
  | "assessment"
  | "procedure"
  | "discharge"
  | "transfer"
  | "rounding"
  | "task";
export type InpatientTaskStatus = "open" | "in_progress" | "done" | "cancelled";

export interface InpatientPatientSummary {
  id: ID;
  mrn: string;
  firstName: string;
  middleName?: string;
  lastName: string;
  dateOfBirth?: ISODateString;
  gender?: string;
  allergies?: string;
}

export interface InpatientUserSummary {
  id: ID;
  fullName: string;
  role: string;
}

export interface InpatientDepartmentSummary {
  id: ID;
  code: string;
  name: string;
  careSetting?: CareSetting;
}

export interface InpatientStockLocationSummary {
  id: ID;
  name: string;
  code: string;
  careSetting?: CareSetting;
  locationType: string;
}

export interface InpatientStaffSummary {
  id: ID;
  employeeId: string;
  title?: string;
  user?: InpatientUserSummary;
}

export interface InpatientItemSummary {
  id: ID;
  itemCode: string;
  name: string;
  itemType: string;
}

export interface InpatientWard {
  id: ID;
  name: string;
  code: string;
  departmentId?: ID;
  stockLocationId?: ID;
  careSetting: CareSetting;
  floor?: string;
  specialty?: string;
  genderRestriction?: GenderRestriction;
  isIcu: boolean;
  isolationCapable: boolean;
  status: WardStatus;
  isActive: boolean;
  notes?: string;
  createdAt: ISODateString;
  updatedAt: ISODateString;
  department?: InpatientDepartmentSummary;
  stockLocation?: InpatientStockLocationSummary;
  totalBeds: number;
  occupiedBeds: number;
  availableBeds: number;
  cleaningBeds: number;
  outOfServiceBeds: number;
  occupancyRate: number;
}

export interface InpatientRoom {
  id: ID;
  wardId: ID;
  roomNumber: string;
  name?: string;
  roomType: RoomType;
  genderRestriction?: GenderRestriction;
  isIcu: boolean;
  isolationCapable: boolean;
  status: RoomStatus;
  notes?: string;
  createdAt: ISODateString;
  updatedAt: ISODateString;
  ward?: InpatientWard;
}

export interface InpatientBed {
  id: ID;
  wardId: ID;
  roomId: ID;
  bedNumber: string;
  label?: string;
  bedType: BedType;
  status: BedStatus;
  genderRestriction?: GenderRestriction;
  isIcu: boolean;
  isolation: boolean;
  outOfServiceReason?: string;
  lastCleanedAt?: ISODateString;
  notes?: string;
  createdAt: ISODateString;
  updatedAt: ISODateString;
  ward?: InpatientWard;
  room?: InpatientRoom;
}

export interface InpatientAdmission {
  id: ID;
  admissionNumber: string;
  patientId: ID;
  visitId?: ID;
  appointmentId?: ID;
  departmentId?: ID;
  currentWardId?: ID;
  currentRoomId?: ID;
  currentBedId?: ID;
  attendingPhysicianId: ID;
  primaryNurseId?: ID;
  admissionReason: string;
  admissionSource: AdmissionSource;
  status: AdmissionStatus;
  isolationRequired: boolean;
  isIcu: boolean;
  dischargeReadyAt?: ISODateString;
  expectedDischargeAt?: ISODateString;
  admittedAt?: ISODateString;
  dischargedAt?: ISODateString;
  dischargeDisposition?: string;
  dischargeNotes?: string;
  notes?: string;
  metadata?: Record<string, unknown>;
  createdAt: ISODateString;
  updatedAt: ISODateString;
  patient?: InpatientPatientSummary;
  department?: InpatientDepartmentSummary;
  currentWard?: InpatientWard;
  currentRoom?: InpatientRoom;
  currentBed?: InpatientBed;
  attendingPhysician?: InpatientUserSummary;
  primaryNurse?: InpatientUserSummary;
  bedAssignments: InpatientBedAssignment[];
  careTeamAssignments: CareTeamAssignment[];
}

export interface InpatientBedAssignment {
  id: ID;
  admissionId: ID;
  patientId: ID;
  wardId: ID;
  roomId: ID;
  bedId: ID;
  assignmentReason?: string;
  startedAt: ISODateString;
  endedAt?: ISODateString;
  isActive: boolean;
  initiatedById?: ID;
  ward?: InpatientWard;
  room?: InpatientRoom;
  bed?: InpatientBed;
  initiatedBy?: InpatientUserSummary;
}

export interface InpatientMovement {
  id: ID;
  admissionId: ID;
  patientId: ID;
  movementType: MovementType;
  fromWardId?: ID;
  fromRoomId?: ID;
  fromBedId?: ID;
  toWardId?: ID;
  toRoomId?: ID;
  toBedId?: ID;
  reason?: string;
  initiatedById?: ID;
  occurredAt: ISODateString;
  metadata?: Record<string, unknown>;
  createdAt: ISODateString;
  initiatedBy?: InpatientUserSummary;
}

export interface CareTeamAssignment {
  id: ID;
  admissionId: ID;
  staffProfileId?: ID;
  userId?: ID;
  role: CareTeamRole;
  shiftStartAt?: ISODateString;
  shiftEndAt?: ISODateString;
  isActive: boolean;
  assignedById?: ID;
  createdAt: ISODateString;
  updatedAt: ISODateString;
  staffProfile?: InpatientStaffSummary;
  user?: InpatientUserSummary;
  assignedBy?: InpatientUserSummary;
}

export interface InpatientTransferRequest {
  id: ID;
  admissionId: ID;
  patientId: ID;
  fromWardId?: ID;
  fromRoomId?: ID;
  fromBedId?: ID;
  requestedWardId?: ID;
  requestedRoomId?: ID;
  requestedBedId?: ID;
  priority: OperationalPriority;
  reason: string;
  status: TransferRequestStatus;
  requestedById?: ID;
  requestedAt: ISODateString;
  completedById?: ID;
  completedAt?: ISODateString;
  cancelledById?: ID;
  cancelledAt?: ISODateString;
  notes?: string;
  createdAt: ISODateString;
  updatedAt: ISODateString;
  admission?: InpatientAdmission;
  patient?: InpatientPatientSummary;
  requestedWard?: InpatientWard;
  requestedRoom?: InpatientRoom;
  requestedBed?: InpatientBed;
}

export interface InpatientTask {
  id: ID;
  admissionId: ID;
  patientId: ID;
  assignedToId?: ID;
  assignedStaffProfileId?: ID;
  taskType: InpatientTaskType;
  priority: OperationalPriority;
  status: InpatientTaskStatus;
  title: string;
  description?: string;
  dueAt?: ISODateString;
  completedAt?: ISODateString;
  completedById?: ID;
  createdById?: ID;
  updatedById?: ID;
  createdAt: ISODateString;
  updatedAt: ISODateString;
  patient?: InpatientPatientSummary;
  assignedTo?: InpatientUserSummary;
}

export interface InpatientVitalSign {
  id: ID;
  admissionId: ID;
  patientId: ID;
  recordedById?: ID;
  recordedAt: ISODateString;
  temperatureC?: string;
  heartRate?: number;
  systolicBp?: number;
  diastolicBp?: number;
  respiratoryRate?: number;
  oxygenSaturation?: string;
  painScore?: number;
  isCritical: boolean;
  notes?: string;
  createdAt: ISODateString;
  patient?: InpatientPatientSummary;
  recordedBy?: InpatientUserSummary;
}

export interface InpatientSupplyUsage {
  id: ID;
  admissionId: ID;
  patientId: ID;
  wardId?: ID;
  stockLocationId?: ID;
  itemId: ID;
  stockLotId?: ID;
  movementId?: ID;
  quantity: string;
  reason?: string;
  notes?: string;
  usedById?: ID;
  usedAt: ISODateString;
  createdAt: ISODateString;
  item?: InpatientItemSummary;
  usedBy?: InpatientUserSummary;
}

export interface InpatientMedicationQueueItem {
  id: ID;
  orderNumber: string;
  admissionId?: ID;
  patientId: ID;
  patientName: string;
  patientMrn: string;
  medicationName: string;
  dose: string;
  doseUnit?: string;
  route: string;
  frequency: string;
  status: string;
  priority: string;
  nextDueAt?: ISODateString;
  highAlert: boolean;
  hasWarnings: boolean;
}

export interface BedBoardBed {
  id: ID;
  bedNumber: string;
  label?: string;
  bedType: BedType;
  status: BedStatus;
  isIcu: boolean;
  isolation: boolean;
  genderRestriction?: GenderRestriction;
  admission?: InpatientAdmission;
}

export interface BedBoardRoom {
  id: ID;
  roomNumber: string;
  name?: string;
  roomType: RoomType;
  status: RoomStatus;
  isIcu: boolean;
  isolationCapable: boolean;
  beds: BedBoardBed[];
}

export interface BedBoardWard {
  id: ID;
  name: string;
  code: string;
  departmentId?: ID;
  isIcu: boolean;
  isolationCapable: boolean;
  status: WardStatus;
  totalBeds: number;
  occupiedBeds: number;
  availableBeds: number;
  cleaningBeds: number;
  outOfServiceBeds: number;
  occupancyRate: number;
  rooms: BedBoardRoom[];
}

export interface OccupancySummary {
  totalBeds: number;
  occupiedBeds: number;
  availableBeds: number;
  cleaningBeds: number;
  outOfServiceBeds: number;
  reservedBeds: number;
  occupancyRate: number;
}

export interface InpatientDashboardSummary {
  activeAdmissions: number;
  pendingAdmissions: number;
  transferQueue: number;
  dischargeQueue: number;
  icuPatients: number;
  medicationDue: number;
  openTasks: number;
  overdueTasks: number;
  criticalVitals: number;
  occupancy: OccupancySummary;
  wardOccupancy: BedBoardWard[];
}

export interface InpatientAuditEvent {
  id: ID;
  actorId?: ID;
  entityType: string;
  entityId?: string;
  action: string;
  admissionId?: ID;
  patientId?: ID;
  wardId?: ID;
  bedId?: ID;
  details?: Record<string, unknown>;
  createdAt: ISODateString;
}

export interface InpatientAdmissionPayload {
  patientId: ID;
  visitId?: ID;
  appointmentId?: ID;
  departmentId?: ID;
  currentWardId?: ID;
  currentRoomId?: ID;
  currentBedId?: ID;
  attendingPhysicianId: ID;
  primaryNurseId?: ID;
  admissionReason: string;
  admissionSource: AdmissionSource;
  status?: AdmissionStatus;
  isolationRequired?: boolean;
  isIcu?: boolean;
  dischargeReadyAt?: ISODateString;
  expectedDischargeAt?: ISODateString;
  admittedAt?: ISODateString;
  notes?: string;
}

export interface AdmitPatientPayload {
  wardId?: ID;
  roomId?: ID;
  bedId?: ID;
  admittedAt?: ISODateString;
  assignmentReason?: string;
  notes?: string;
}

export interface TransferPatientPayload {
  wardId?: ID;
  roomId?: ID;
  bedId: ID;
  reason: string;
  occurredAt?: ISODateString;
  transferRequestId?: ID;
}

export interface DischargePatientPayload {
  disposition?: string;
  notes?: string;
  dischargedAt?: ISODateString;
  bedStatus?: BedStatus;
}

export interface IcuEscalationPayload {
  bedId: ID;
  reason: string;
  occurredAt?: ISODateString;
}

export interface CareTeamAssignmentPayload {
  staffProfileId?: ID;
  userId?: ID;
  role: CareTeamRole;
  shiftStartAt?: ISODateString;
  shiftEndAt?: ISODateString;
  isActive?: boolean;
}

export interface TransferRequestPayload {
  requestedWardId?: ID;
  requestedRoomId?: ID;
  requestedBedId?: ID;
  priority?: OperationalPriority;
  reason: string;
  notes?: string;
}

export interface TransferRequestDecisionPayload {
  bedId?: ID;
  notes?: string;
  reason?: string;
}

export interface InpatientTaskPayload {
  admissionId: ID;
  assignedToId?: ID;
  assignedStaffProfileId?: ID;
  taskType?: InpatientTaskType;
  priority?: OperationalPriority;
  status?: InpatientTaskStatus;
  title: string;
  description?: string;
  dueAt?: ISODateString;
}

export interface InpatientVitalSignPayload {
  admissionId: ID;
  recordedAt?: ISODateString;
  temperatureC?: string;
  heartRate?: number;
  systolicBp?: number;
  diastolicBp?: number;
  respiratoryRate?: number;
  oxygenSaturation?: string;
  painScore?: number;
  isCritical?: boolean;
  notes?: string;
}

export interface InpatientSupplyUsagePayload {
  itemId: ID;
  quantity: string;
  locationId?: ID;
  stockLotId?: ID;
  reason?: string;
  notes?: string;
}

export interface InpatientBedUpdatePayload {
  wardId?: ID;
  roomId?: ID;
  bedNumber?: string;
  label?: string;
  bedType?: BedType;
  status?: BedStatus;
  genderRestriction?: GenderRestriction;
  isIcu?: boolean;
  isolation?: boolean;
  outOfServiceReason?: string;
  lastCleanedAt?: ISODateString;
  notes?: string;
}
