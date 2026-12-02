import { type ID, type ISODateString } from "./common";

export type SurgicalCaseType = "elective" | "emergency";
export type SurgicalPriority = "routine" | "urgent" | "emergent" | "stat";
export type SurgicalCaseStatus =
  | "requested"
  | "scheduled"
  | "pre_op"
  | "patient_arriving"
  | "in_operation"
  | "closing"
  | "pacu"
  | "completed"
  | "cancelled";
export type PreOpStatus = "not_started" | "incomplete" | "ready" | "blocked";
export type PostOpStatus = "not_started" | "pacu" | "inpatient_transfer" | "discharged" | "completed";
export type ORRoomType = "operating_room" | "trauma_or" | "hybrid_or" | "endoscopy" | "procedure_room";
export type ORRoomStatus = "available" | "preparing" | "patient_arriving" | "in_operation" | "closing" | "cleaning" | "out_of_service";
export type PACUStatus = "assigned" | "recovering" | "ready_for_transfer" | "transferred_inpatient" | "discharged";
export type SurgicalComplicationSeverity = "minor" | "moderate" | "major" | "critical";

export interface SurgeryPatientSummary {
  id: ID;
  mrn: string;
  firstName: string;
  middleName?: string;
  lastName: string;
  dateOfBirth?: ISODateString;
  gender?: string;
  allergies?: string;
}

export interface SurgeryUserSummary {
  id: ID;
  fullName: string;
  role: string;
}

export interface SurgeryDepartmentSummary {
  id: ID;
  code: string;
  name: string;
  careSetting?: string;
}

export interface SurgeryStockLocationSummary {
  id: ID;
  name: string;
  code: string;
  careSetting?: string;
  locationType: string;
}

export interface SurgeryInventoryItemSummary {
  id: ID;
  itemCode: string;
  name: string;
  itemType: string;
  manufacturer?: string;
  modelNumber?: string;
}

export interface SurgeryInventoryItemOption {
  id: ID;
  itemCode: string;
  name: string;
}

export interface SurgeryStockLocationOption {
  id: ID;
  name: string;
  code: string;
}

export interface SurgeryOptions {
  staff: SurgeryUserSummary[];
  inventoryItems: SurgeryInventoryItemOption[];
  stockLocations: SurgeryStockLocationOption[];
}

export interface ORRoom {
  id: ID;
  departmentId?: ID;
  stockLocationId?: ID;
  roomNumber: string;
  name?: string;
  roomType: ORRoomType;
  status: ORRoomStatus;
  turnoverMinutes: number;
  outOfServiceReason?: string;
  notes?: string;
  createdAt: ISODateString;
  updatedAt: ISODateString;
  department?: SurgeryDepartmentSummary;
  stockLocation?: SurgeryStockLocationSummary;
  activeCaseId?: ID;
  activeCaseNumber?: string;
  activePatientName?: string;
}

export interface SurgicalChecklist {
  id: ID;
  caseId: ID;
  consentSigned: boolean;
  labsComplete: boolean;
  imagingComplete: boolean;
  anesthesiaClearance: boolean;
  bloodAvailability: boolean;
  allergiesReviewed: boolean;
  medicationHolds: boolean;
  npoConfirmed: boolean;
  notes?: string;
  completedAt?: ISODateString;
  completedById?: ID;
  updatedById?: ID;
  createdAt: ISODateString;
  updatedAt: ISODateString;
}

export interface SurgicalSupplyUsage {
  id: ID;
  caseId: ID;
  patientId: ID;
  itemId: ID;
  quantity: number;
  locationId?: ID;
  stockLotId?: ID;
  movementIds?: string[];
  surgicalKitCode?: string;
  isImplant: boolean;
  implantName?: string;
  implantSerialNumber?: string;
  implantLotNumber?: string;
  implantManufacturer?: string;
  deviceIssue?: string;
  reason?: string;
  notes?: string;
  usedById?: ID;
  usedAt: ISODateString;
  createdAt: ISODateString;
  item?: SurgeryInventoryItemSummary;
  location?: SurgeryStockLocationSummary;
}

export interface AnesthesiaEvent {
  id: ID;
  caseId: ID;
  eventType: string;
  eventTime: ISODateString;
  medication?: string;
  notes?: string;
  vitals?: Record<string, unknown>;
  recordedById?: ID;
  createdAt: ISODateString;
}

export interface SurgicalComplication {
  id: ID;
  caseId: ID;
  complicationType: string;
  severity: SurgicalComplicationSeverity;
  description: string;
  occurredAt: ISODateString;
  resolved: boolean;
  resolutionNotes?: string;
  recordedById?: ID;
  createdAt: ISODateString;
}

export interface SurgicalTimerSummary {
  minutesUntilScheduled?: number;
  delayMinutes: number;
  procedureMinutes?: number;
  pacuMinutes?: number;
  breachedThresholds: string[];
}

export interface SurgicalCase {
  id: ID;
  caseNumber: string;
  patientId: ID;
  visitId?: ID;
  admissionId?: ID;
  edEncounterId?: ID;
  departmentId?: ID;
  roomId?: ID;
  caseType: SurgicalCaseType;
  procedureType: string;
  surgicalSpecialty: string;
  priority: SurgicalPriority;
  diagnosis: string;
  status: SurgicalCaseStatus;
  preOpStatus: PreOpStatus;
  postOpStatus: PostOpStatus;
  cancellationReason?: string;
  scheduledStartAt?: ISODateString;
  scheduledEndAt?: ISODateString;
  estimatedDurationMinutes: number;
  turnoverMinutes: number;
  patientArrivalAt?: ISODateString;
  procedureStartAt?: ISODateString;
  procedureEndAt?: ISODateString;
  closedAt?: ISODateString;
  cancelledAt?: ISODateString;
  surgeonId?: ID;
  assistantSurgeonId?: ID;
  anesthesiologistId?: ID;
  scrubNurseId?: ID;
  circulatingNurseId?: ID;
  orTechnicianId?: ID;
  intraOpNotes?: string;
  procedureSummary?: string;
  anesthesiaNotes?: string;
  postOpInstructions?: string;
  pacuBay?: string;
  pacuStatus?: PACUStatus;
  pacuAssignedAt?: ISODateString;
  pacuDischargedAt?: ISODateString;
  destinationDepartmentId?: ID;
  destination?: string;
  transferredToInpatientAt?: ISODateString;
  inpatientAdmissionId?: ID;
  metadata?: Record<string, unknown>;
  createdAt: ISODateString;
  updatedAt: ISODateString;
  patient?: SurgeryPatientSummary;
  department?: SurgeryDepartmentSummary;
  destinationDepartment?: SurgeryDepartmentSummary;
  room?: ORRoom;
  surgeon?: SurgeryUserSummary;
  assistantSurgeon?: SurgeryUserSummary;
  anesthesiologist?: SurgeryUserSummary;
  scrubNurse?: SurgeryUserSummary;
  circulatingNurse?: SurgeryUserSummary;
  orTechnician?: SurgeryUserSummary;
  checklist?: SurgicalChecklist;
  supplyUsages: SurgicalSupplyUsage[];
  anesthesiaEvents: AnesthesiaEvent[];
  complications: SurgicalComplication[];
  timerSummary?: SurgicalTimerSummary;
}

export interface SurgeryMetricSummary {
  scheduledToday: number;
  activeCases: number;
  inOperation: number;
  preOpIncomplete: number;
  pacu: number;
  delayed: number;
  cancelledToday: number;
  totalRooms: number;
  availableRooms: number;
  roomOccupancyRate: number;
}

export interface SurgeryDashboard {
  generatedAt: ISODateString;
  roleBoard: string;
  metrics: SurgeryMetricSummary;
  rooms: ORRoom[];
  scheduledCases: SurgicalCase[];
  activeCases: SurgicalCase[];
  pacuQueue: SurgicalCase[];
  delayedCases: SurgicalCase[];
}

export interface SurgicalCasePayload {
  patientId: ID;
  visitId?: ID;
  admissionId?: ID;
  edEncounterId?: ID;
  departmentId?: ID;
  roomId?: ID;
  caseType: SurgicalCaseType;
  procedureType: string;
  surgicalSpecialty: string;
  priority: SurgicalPriority;
  diagnosis: string;
  scheduledStartAt?: ISODateString;
  estimatedDurationMinutes?: number;
  turnoverMinutes?: number;
  surgeonId?: ID;
  assistantSurgeonId?: ID;
  anesthesiologistId?: ID;
  scrubNurseId?: ID;
  circulatingNurseId?: ID;
  orTechnicianId?: ID;
  metadata?: Record<string, unknown>;
}

export interface SurgerySchedulePayload {
  roomId: ID;
  scheduledStartAt: ISODateString;
  estimatedDurationMinutes: number;
  turnoverMinutes?: number;
  surgeonId?: ID;
  assistantSurgeonId?: ID;
  anesthesiologistId?: ID;
  scrubNurseId?: ID;
  circulatingNurseId?: ID;
  orTechnicianId?: ID;
}

export interface SurgicalChecklistPayload {
  consentSigned?: boolean;
  labsComplete?: boolean;
  imagingComplete?: boolean;
  anesthesiaClearance?: boolean;
  bloodAvailability?: boolean;
  allergiesReviewed?: boolean;
  medicationHolds?: boolean;
  npoConfirmed?: boolean;
  notes?: string;
}

export interface SurgicalCaseEndPayload {
  intraOpNotes?: string;
  procedureSummary?: string;
  anesthesiaNotes?: string;
  postOpInstructions?: string;
  sendToPacu?: boolean;
  pacuBay?: string;
}

export interface PACUTransferPayload {
  pacuBay: string;
  recoveryStatus?: PACUStatus;
  notes?: string;
}

export interface PACUStatusPayload {
  pacuStatus: PACUStatus;
  notes?: string;
}

export interface PACUDischargePayload {
  destination?: string;
  destinationDepartmentId?: ID;
  attendingPhysicianId?: ID;
  primaryNurseId?: ID;
  inpatientBedId?: ID;
  postOpInstructions?: string;
  createInpatientAdmission?: boolean;
}

export interface SurgicalSupplyUsagePayload {
  itemId: ID;
  quantity: number;
  locationId?: ID;
  stockLotId?: ID;
  surgicalKitCode?: string;
  isImplant?: boolean;
  implantName?: string;
  implantSerialNumber?: string;
  implantLotNumber?: string;
  implantManufacturer?: string;
  deviceIssue?: string;
  reason?: string;
  notes?: string;
}

export interface AnesthesiaEventPayload {
  eventType: string;
  eventTime?: ISODateString;
  medication?: string;
  notes?: string;
  vitals?: Record<string, unknown>;
}

export interface SurgicalComplicationPayload {
  complicationType: string;
  severity: SurgicalComplicationSeverity;
  description: string;
  occurredAt?: ISODateString;
  resolved?: boolean;
  resolutionNotes?: string;
}
