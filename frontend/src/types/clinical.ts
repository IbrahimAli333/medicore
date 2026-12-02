import { type ID, type ISODateString } from "./common";
import { type ImagingModality } from "./imaging";

export type ClinicalNoteType =
  | "doctor_note"
  | "nurse_note"
  | "soap"
  | "progress"
  | "admission"
  | "discharge_summary"
  | "operative_procedure"
  | "consultation"
  | "care_plan";

export type ClinicalNoteStatus = "draft" | "signed" | "amended" | "archived";
export type ClinicalOrderType = "medication" | "laboratory" | "imaging" | "nursing" | "diet_activity" | "consultation";
export type ClinicalOrderStatus = "ordered" | "acknowledged" | "in_progress" | "completed" | "cancelled";
export type ClinicalPriority = "routine" | "urgent" | "stat";
export type CarePlanStatus = "draft" | "active" | "completed" | "cancelled" | "archived";
export type CarePlanGoalStatus = "active" | "met" | "not_met" | "cancelled";
export type DischargeDisposition = "home" | "transfer" | "deceased" | "rehab" | "nursing_facility";

export interface ClinicalUserSummary {
  id: ID;
  fullName: string;
  role: string;
}

export interface ClinicalPatientSummary {
  id: ID;
  mrn: string;
  firstName: string;
  middleName?: string;
  lastName: string;
  dateOfBirth?: ISODateString;
  gender?: string;
  allergies?: string;
}

export interface ClinicalDepartmentSummary {
  id: ID;
  code: string;
  name: string;
}

export interface ClinicalNoteAddendum {
  id: ID;
  noteId: ID;
  authorId: ID;
  content: string;
  signedAt?: ISODateString;
  metadata?: Record<string, unknown>;
  createdAt: ISODateString;
  author?: ClinicalUserSummary;
}

export interface ClinicalNoteRevision {
  id: ID;
  noteId: ID;
  actorId?: ID;
  action: string;
  previousStatus?: string;
  newStatus?: string;
  reason?: string;
  snapshot?: Record<string, unknown>;
  createdAt: ISODateString;
}

export interface ClinicalNote {
  id: ID;
  noteNumber: string;
  patientId: ID;
  visitId?: ID;
  admissionId?: ID;
  wardId?: ID;
  bedId?: ID;
  authorId: ID;
  authorStaffProfileId?: ID;
  noteType: ClinicalNoteType;
  status: ClinicalNoteStatus;
  title: string;
  body?: string;
  subjective?: string;
  objective?: string;
  assessment?: string;
  plan?: string;
  isCritical: boolean;
  attachments?: Array<Record<string, unknown>>;
  references?: Record<string, unknown>;
  signedById?: ID;
  signedAt?: ISODateString;
  amendedById?: ID;
  amendedAt?: ISODateString;
  archivedById?: ID;
  archivedAt?: ISODateString;
  metadata?: Record<string, unknown>;
  createdAt: ISODateString;
  updatedAt: ISODateString;
  author?: ClinicalUserSummary;
  signedBy?: ClinicalUserSummary;
  addenda: ClinicalNoteAddendum[];
  revisions: ClinicalNoteRevision[];
  limitedView: boolean;
}

export interface ClinicalNotePayload {
  patientId: ID;
  visitId?: ID;
  admissionId?: ID;
  noteType: ClinicalNoteType;
  title: string;
  body?: string;
  subjective?: string;
  objective?: string;
  assessment?: string;
  plan?: string;
  isCritical?: boolean;
  attachments?: Array<Record<string, unknown>>;
  references?: Record<string, unknown>;
  metadata?: Record<string, unknown>;
}

export interface ClinicalNoteAmendPayload {
  reason: string;
  body?: string;
  subjective?: string;
  objective?: string;
  assessment?: string;
  plan?: string;
  isCritical?: boolean;
}

export interface ClinicalNoteAddendumPayload {
  content: string;
  signImmediately?: boolean;
  metadata?: Record<string, unknown>;
}

export interface ClinicalOrder {
  id: ID;
  orderNumber: string;
  patientId: ID;
  visitId?: ID;
  admissionId?: ID;
  orderingProviderId: ID;
  orderType: ClinicalOrderType;
  status: ClinicalOrderStatus;
  priority: ClinicalPriority;
  title: string;
  instructions?: string;
  clinicalIndication?: string;
  targetDepartmentId?: ID;
  assignedToId?: ID;
  assignedStaffProfileId?: ID;
  dueAt?: ISODateString;
  acknowledgedById?: ID;
  acknowledgedAt?: ISODateString;
  startedById?: ID;
  startedAt?: ISODateString;
  completedById?: ID;
  completedAt?: ISODateString;
  cancelledById?: ID;
  cancelledAt?: ISODateString;
  cancelReason?: string;
  linkedMedicationOrderId?: ID;
  linkedLabOrderId?: ID;
  linkedImagingOrderId?: ID;
  linkedInpatientTaskId?: ID;
  references?: Record<string, unknown>;
  metadata?: Record<string, unknown>;
  createdAt: ISODateString;
  updatedAt: ISODateString;
  orderingProvider?: ClinicalUserSummary;
  targetDepartment?: ClinicalDepartmentSummary;
  limitedView: boolean;
}

export interface ClinicalImagingOrderPayload {
  modality: ImagingModality;
  priority: ClinicalPriority;
  bodyPart: string;
  studyDescription: string;
  clinicalIndication: string;
}

export interface ClinicalOrderPayload {
  patientId: ID;
  visitId?: ID;
  admissionId?: ID;
  orderType: ClinicalOrderType;
  priority?: ClinicalPriority;
  title: string;
  instructions?: string;
  clinicalIndication?: string;
  targetDepartmentId?: ID;
  assignedToId?: ID;
  assignedStaffProfileId?: ID;
  dueAt?: ISODateString;
  linkedMedicationOrderId?: ID;
  linkedLabOrderId?: ID;
  linkedImagingOrderId?: ID;
  linkedInpatientTaskId?: ID;
  imagingOrder?: ClinicalImagingOrderPayload;
  references?: Record<string, unknown>;
  metadata?: Record<string, unknown>;
}

export interface ClinicalOrderActionPayload {
  notes?: string;
  cancelReason?: string;
}

export interface CarePlanGoal {
  id: ID;
  carePlanId: ID;
  description: string;
  targetDate?: ISODateString;
  status: CarePlanGoalStatus;
  createdById?: ID;
  createdAt: ISODateString;
  updatedAt: ISODateString;
}

export interface CarePlanIntervention {
  id: ID;
  carePlanId: ID;
  goalId?: ID;
  description: string;
  frequency?: string;
  assignedToId?: ID;
  status: CarePlanGoalStatus;
  dueAt?: ISODateString;
  createdById?: ID;
  createdAt: ISODateString;
  updatedAt: ISODateString;
}

export interface CarePlanProgress {
  id: ID;
  carePlanId: ID;
  goalId?: ID;
  interventionId?: ID;
  authorId: ID;
  progressNote: string;
  status?: string;
  createdAt: ISODateString;
  author?: ClinicalUserSummary;
}

export interface CarePlan {
  id: ID;
  patientId: ID;
  visitId?: ID;
  admissionId?: ID;
  title: string;
  diagnosis?: string;
  summary?: string;
  status: CarePlanStatus;
  assignedToId?: ID;
  assignedStaffProfileId?: ID;
  nextReassessmentAt?: ISODateString;
  lastReassessedAt?: ISODateString;
  completedAt?: ISODateString;
  metadata?: Record<string, unknown>;
  createdById?: ID;
  updatedById?: ID;
  createdAt: ISODateString;
  updatedAt: ISODateString;
  goals: CarePlanGoal[];
  interventions: CarePlanIntervention[];
  progressEntries: CarePlanProgress[];
  limitedView: boolean;
}

export interface CarePlanPayload {
  patientId: ID;
  visitId?: ID;
  admissionId?: ID;
  title: string;
  diagnosis?: string;
  summary?: string;
  status?: CarePlanStatus;
  assignedToId?: ID;
  assignedStaffProfileId?: ID;
  nextReassessmentAt?: ISODateString;
  goals?: Array<{ description: string; targetDate?: ISODateString; status?: CarePlanGoalStatus }>;
  interventions?: Array<{ goalId?: ID; description: string; frequency?: string; assignedToId?: ID; dueAt?: ISODateString; status?: CarePlanGoalStatus }>;
  metadata?: Record<string, unknown>;
}

export interface CarePlanProgressPayload {
  goalId?: ID;
  interventionId?: ID;
  progressNote: string;
  status?: string;
}

export interface DischargeSummary {
  id: ID;
  patientId: ID;
  visitId?: ID;
  admissionId?: ID;
  noteId?: ID;
  status: ClinicalNoteStatus;
  disposition: DischargeDisposition;
  summary?: string;
  dischargeInstructions?: string;
  followUpPlan?: string;
  medicationReconciliation?: Array<Record<string, unknown>>;
  preparedById: ID;
  signedById?: ID;
  signedAt?: ISODateString;
  archivedById?: ID;
  archivedAt?: ISODateString;
  createdAt: ISODateString;
  updatedAt: ISODateString;
  preparedBy?: ClinicalUserSummary;
  signedBy?: ClinicalUserSummary;
  limitedView: boolean;
}

export interface DischargeSummaryPayload {
  patientId: ID;
  visitId?: ID;
  admissionId?: ID;
  noteId?: ID;
  disposition: DischargeDisposition;
  summary: string;
  dischargeInstructions?: string;
  followUpPlan?: string;
  medicationReconciliation?: Array<Record<string, unknown>>;
}

export interface ClinicalTimelineItem {
  id: ID;
  itemType: "note" | "order" | "care_plan" | string;
  status: string;
  title: string;
  occurredAt: ISODateString;
  authorName?: string;
  priority?: string;
  metadata?: Record<string, unknown>;
}

export interface ClinicalChart {
  patient: ClinicalPatientSummary;
  notes: ClinicalNote[];
  orders: ClinicalOrder[];
  carePlans: CarePlan[];
  dischargeSummaries: DischargeSummary[];
  timeline: ClinicalTimelineItem[];
}

export interface ClinicalDashboard {
  unsignedNotes: number;
  activeOrders: number;
  consultRequests: number;
  dischargePlanning: number;
  amendedNotes: number;
  overdueCarePlans: number;
}
