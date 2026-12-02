import { type ID, type ISODateString } from "./common";

export type ImagingModality =
  | "XRAY"
  | "CT"
  | "MRI"
  | "Ultrasound"
  | "Mammography"
  | "Nuclear medicine";

export type ImagingPriority = "stat" | "urgent" | "routine";

export type ImagingOrderStatus =
  | "ordered"
  | "scheduled"
  | "checked_in"
  | "in_progress"
  | "completed"
  | "cancelled";

export type ReportStatus = "draft" | "final" | "amended";
export type FindingSeverity = "critical" | "urgent";

export interface ImagingModalityCatalog {
  id: ID;
  code: ImagingModality;
  name: string;
  description?: string;
  isActive: boolean;
  createdAt: ISODateString;
  updatedAt: ISODateString;
}

export interface RadiologyReport {
  id: ID;
  orderId: ID;
  status: ReportStatus;
  radiologistId?: ID;
  radiologistName?: string;
  technique?: string;
  findings?: string;
  impression?: string;
  recommendation?: string;
  dictatedAt?: ISODateString;
  finalizedAt?: ISODateString;
}

export interface CriticalFinding {
  id: ID;
  orderId: ID;
  reportId?: ID;
  patientId: ID;
  severity: FindingSeverity;
  finding: string;
  notifiedTo: string;
  notificationMethod: string;
  readBackConfirmed: boolean;
  communicatedAt: ISODateString;
  communicatedById: ID;
  communicatedByName?: string;
  acknowledgedAt?: ISODateString;
  acknowledgedById?: ID;
  acknowledgedByName?: string;
  notes?: string;
}

export interface ImagingOrder {
  id: ID;
  orderNumber: string;
  patientId: ID;
  patientName: string;
  patientMrn: string;
  patientDob?: ISODateString;
  patientSex?: "male" | "female" | "other" | "unknown";
  visitId?: ID;
  encounterNumber?: string;
  orderingProviderId: ID;
  orderingProviderName: string;
  departmentName?: string;
  modalityId?: ID;
  modalityCode: ImagingModality;
  modalityName: string;
  assignedRadiologistId?: ID;
  assignedRadiologistName?: string;
  technologistId?: ID;
  technologistName?: string;
  status: ImagingOrderStatus;
  priority: ImagingPriority;
  bodyPart: string;
  studyDescription: string;
  clinicalIndication?: string;
  hasCriticalFinding: boolean;
  orderedAt: ISODateString;
  scheduledStartAt?: ISODateString;
  scheduledEndAt?: ISODateString;
  checkedInAt?: ISODateString;
  startedAt?: ISODateString;
  completedAt?: ISODateString;
  cancelledAt?: ISODateString;
  cancelReason?: string;
  report?: RadiologyReport;
  criticalFindings: CriticalFinding[];
}

export interface ImagingOrderCreatePayload {
  patientId: ID;
  visitId?: ID;
  orderingProviderId?: ID;
  departmentId?: ID;
  modalityCode: ImagingModality;
  priority: ImagingPriority;
  bodyPart: string;
  studyDescription: string;
  clinicalIndication?: string;
  orderedAt?: ISODateString;
}

export interface ImagingOrderUpdatePayload {
  orderingProviderId?: ID;
  departmentId?: ID;
  assignedRadiologistId?: ID;
  technologistId?: ID;
  priority?: ImagingPriority;
  bodyPart?: string;
  studyDescription?: string;
  clinicalIndication?: string;
}

export interface ImagingSchedulePayload {
  scheduledStartAt: ISODateString;
  scheduledEndAt?: ISODateString;
  assignedRadiologistId?: ID;
  technologistId?: ID;
}

export interface ImagingReportPayload {
  radiologistId?: ID;
  technique?: string;
  findings: string;
  impression: string;
  recommendation?: string;
}

export interface CriticalFindingFlagPayload {
  severity: FindingSeverity;
  finding: string;
  notifiedTo: string;
  notificationMethod: string;
  readBackConfirmed: boolean;
  notes?: string;
}

export interface CriticalFindingAckPayload {
  notes?: string;
}

export interface CriticalFindingSummary {
  findingId: ID;
  orderId: ID;
  orderNumber: string;
  patientId: ID;
  patientName: string;
  patientMrn: string;
  modalityCode: ImagingModality;
  bodyPart: string;
  severity: FindingSeverity;
  finding: string;
  notifiedTo: string;
  communicatedAt: ISODateString;
  acknowledged: boolean;
  acknowledgedAt?: ISODateString;
  radiologistName?: string;
  orderingProviderName: string;
}

export interface ImagingDashboardSummary {
  ordersOpen: number;
  scheduledToday: number;
  checkedIn: number;
  inProgress: number;
  awaitingReport: number;
  completedToday: number;
  criticalOpen: number;
  avgTurnaroundMinutes: number;
  pipeline: Array<{ status: ImagingOrderStatus; count: number }>;
}

export interface ImagingAuditEvent {
  id: ID;
  actorId?: ID;
  entityType: string;
  entityId?: string;
  action: string;
  patientId?: ID;
  orderId?: ID;
  reportId?: ID;
  criticalFindingId?: ID;
  details?: Record<string, unknown>;
  createdAt: ISODateString;
}
