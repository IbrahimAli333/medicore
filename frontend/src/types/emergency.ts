import { type ID, type ISODateString } from "./common";

export type AcuitySystem = "ESI";
export type EDArrivalMode = "walk_in" | "ambulance";
export type EDEncounterStatus =
  | "arrived"
  | "waiting_triage"
  | "in_triage"
  | "triaged"
  | "waiting_provider"
  | "with_provider"
  | "lab_imaging_pending"
  | "admission_pending"
  | "discharge_pending"
  | "discharged"
  | "admitted"
  | "transferred"
  | "left_without_being_seen"
  | "cancelled";
export type EDRoomType = "exam_room" | "trauma_bay" | "resuscitation" | "observation_bed" | "hallway_bed" | "fast_track";
export type EDRoomStatus = "available" | "occupied" | "cleaning" | "maintenance" | "out_of_service" | "reserved";
export type EDDisposition = "discharge" | "admit_inpatient" | "transfer_icu" | "transfer_or" | "transfer_external" | "left_without_being_seen";
export type EDQueueName = "waiting_room" | "triage" | "provider" | "lab_imaging_pending" | "admission" | "discharge" | "critical";
export type EDEscalationType =
  | "critical_wait_time"
  | "door_to_provider_delay"
  | "door_to_lab_delay"
  | "door_to_imaging_delay"
  | "unattended_critical"
  | "trauma_arrival"
  | "sepsis_flag"
  | "stroke_flag"
  | "icu_escalation"
  | "overcrowding";
export type EDEscalationStatus = "open" | "resolved";

export interface EDPatientSummary {
  id: ID;
  mrn: string;
  firstName: string;
  middleName?: string;
  lastName: string;
  dateOfBirth?: ISODateString;
  gender?: string;
  allergies?: string;
}

export interface EDUserSummary {
  id: ID;
  fullName: string;
  role: string;
}

export interface EDDepartmentSummary {
  id: ID;
  code: string;
  name: string;
  careSetting?: string;
}

export interface EDStockLocationSummary {
  id: ID;
  name: string;
  code: string;
  careSetting?: string;
  locationType: string;
}

export interface EDAcuityLevel {
  id: ID;
  system: AcuitySystem;
  level: number;
  code: string;
  name: string;
  description?: string;
  colorToken: string;
  targetTriageMinutes: number;
  targetProviderMinutes: number;
  escalationMinutes: number;
  isCritical: boolean;
  isActive: boolean;
  createdAt: ISODateString;
  updatedAt: ISODateString;
}

export interface EDRoom {
  id: ID;
  departmentId?: ID;
  stockLocationId?: ID;
  roomNumber: string;
  name?: string;
  roomType: EDRoomType;
  status: EDRoomStatus;
  traumaCapable: boolean;
  isolationCapable: boolean;
  telemetryCapable: boolean;
  hallway: boolean;
  outOfServiceReason?: string;
  notes?: string;
  createdAt: ISODateString;
  updatedAt: ISODateString;
  department?: EDDepartmentSummary;
  stockLocation?: EDStockLocationSummary;
  activeEncounterId?: ID;
  activePatientName?: string;
}

export interface EDTimerSummary {
  waitMinutes: number;
  doorToProviderMinutes?: number;
  doorToLabMinutes?: number;
  doorToImagingMinutes?: number;
  unattendedMinutes?: number;
  breachedThresholds: string[];
}

export interface EDEncounter {
  id: ID;
  encounterNumber: string;
  patientId: ID;
  visitId?: ID;
  departmentId?: ID;
  arrivalMode: EDArrivalMode;
  ambulanceUnit?: string;
  status: EDEncounterStatus;
  acuityLevelId?: ID;
  acuityScore?: number;
  chiefComplaint: string;
  triageNotes?: string;
  traumaFlag: boolean;
  infectiousIsolation: boolean;
  sepsisFlag: boolean;
  strokeFlag: boolean;
  roomId?: ID;
  assignedProviderId?: ID;
  triageNurseId?: ID;
  primaryNurseId?: ID;
  disposition?: string;
  dispositionNotes?: string;
  inpatientAdmissionId?: ID;
  destinationDepartmentId?: ID;
  destination?: string;
  arrivedAt: ISODateString;
  triageStartedAt?: ISODateString;
  triagedAt?: ISODateString;
  providerAssignedAt?: ISODateString;
  providerSeenAt?: ISODateString;
  firstLabOrderedAt?: ISODateString;
  firstImagingOrderedAt?: ISODateString;
  dispositionDecidedAt?: ISODateString;
  dischargedAt?: ISODateString;
  admittedAt?: ISODateString;
  transferredAt?: ISODateString;
  lastStaffContactAt?: ISODateString;
  metadata?: Record<string, unknown>;
  createdAt: ISODateString;
  updatedAt: ISODateString;
  patient?: EDPatientSummary;
  department?: EDDepartmentSummary;
  destinationDepartment?: EDDepartmentSummary;
  acuityLevel?: EDAcuityLevel;
  room?: EDRoom;
  assignedProvider?: EDUserSummary;
  triageNurse?: EDUserSummary;
  primaryNurse?: EDUserSummary;
  timerSummary?: EDTimerSummary;
}

export interface EDEscalationEvent {
  id: ID;
  encounterId?: ID;
  patientId?: ID;
  departmentId?: ID;
  alertType: EDEscalationType;
  priority: string;
  thresholdMinutes?: number;
  observedMinutes?: number;
  message: string;
  status: EDEscalationStatus;
  dedupeKey: string;
  resolvedAt?: ISODateString;
  metadata?: Record<string, unknown>;
  createdAt: ISODateString;
  updatedAt: ISODateString;
  encounter?: EDEncounter;
}

export interface EDQueueBundle {
  waitingRoom: EDEncounter[];
  triageQueue: EDEncounter[];
  providerQueue: EDEncounter[];
  labImagingPendingQueue: EDEncounter[];
  admissionQueue: EDEncounter[];
  dischargeQueue: EDEncounter[];
  criticalPatientQueue: EDEncounter[];
}

export interface EDMetricSummary {
  active: number;
  waiting: number;
  triage: number;
  provider: number;
  labImagingPending: number;
  admission: number;
  discharge: number;
  critical: number;
  ambulanceEnRouteOrArrived: number;
  occupiedRooms: number;
  totalRooms: number;
  roomOccupancyRate: number;
  averageWaitMinutes: number;
}

export interface EDDashboard {
  generatedAt: ISODateString;
  roleBoard: string;
  metrics: EDMetricSummary;
  queues: EDQueueBundle;
  rooms: EDRoom[];
  acuityLevels: EDAcuityLevel[];
  escalations: EDEscalationEvent[];
}

export interface EDEncounterPayload {
  patientId: ID;
  visitId?: ID;
  departmentId?: ID;
  arrivalMode: EDArrivalMode;
  ambulanceUnit?: string;
  chiefComplaint: string;
  traumaFlag?: boolean;
  infectiousIsolation?: boolean;
  sepsisFlag?: boolean;
  strokeFlag?: boolean;
  assignedProviderId?: ID;
  primaryNurseId?: ID;
  arrivedAt?: ISODateString;
  metadata?: Record<string, unknown>;
}

export interface EDTriagePayload {
  acuityLevelId?: ID;
  acuityScore?: number;
  chiefComplaint?: string;
  triageNotes?: string;
  traumaFlag?: boolean;
  infectiousIsolation?: boolean;
  sepsisFlag?: boolean;
  strokeFlag?: boolean;
}

export interface EDProviderPayload {
  providerId: ID;
  primaryNurseId?: ID;
}

export interface EDRoomAssignmentPayload {
  roomId: ID;
  reason?: string;
}

export interface EDDispositionPayload {
  disposition: EDDisposition;
  destinationDepartmentId?: ID;
  destination?: string;
  notes?: string;
  attendingPhysicianId?: ID;
  primaryNurseId?: ID;
  inpatientBedId?: ID;
  finalize?: boolean;
}

