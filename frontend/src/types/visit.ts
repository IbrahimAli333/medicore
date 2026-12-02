import { type ID, type ISODateString } from "./common";
import { type AppointmentType } from "./appointment";

/**
 * Patient visits / encounters. A "visit" is the operational view (queue,
 * waiting room, in-progress). An "encounter" is the clinical view (notes,
 * orders, charges) — same record, different lens.
 */

export type VisitStatus =
  | "scheduled"
  | "checked_in"
  | "triaged"
  | "with_provider"
  | "ready_for_discharge"
  | "completed"
  | "left_without_being_seen"
  | "cancelled";

export type VisitType = "outpatient" | "inpatient" | "emergency" | "telehealth";

export type AcuityLevel = 1 | 2 | 3 | 4 | 5;

export interface Vitals {
  capturedAt: ISODateString;
  temperatureC?: number;
  heartRate?: number;
  systolic?: number;
  diastolic?: number;
  spo2?: number;
  respiratoryRate?: number;
  painScore?: number;
}

export interface Visit {
  id: ID;
  encounterNumber: string;
  patientId: ID;
  patientName: string;
  patientMrn: string;
  patientDob?: ISODateString;
  patientSex?: "male" | "female" | "other" | "unknown";
  type: VisitType;
  /** Scheduling service selected at appointment booking or walk-in routing. */
  serviceType?: AppointmentType;
  status: VisitStatus;
  /** ESI / triage acuity (1 = most acute). */
  acuity?: AcuityLevel;
  chiefComplaint?: string;
  departmentId: ID;
  departmentName: string;
  /** Assigned provider, if any. */
  doctorId?: ID;
  doctorName?: string;
  assignedNurseId?: ID;
  assignedNurseName?: string;
  /** Originating appointment, if scheduled. */
  appointmentId?: ID;
  arrivedAt?: ISODateString;
  triagedAt?: ISODateString;
  seenAt?: ISODateString;
  dischargedAt?: ISODateString;
  /** Soft estimate for the operational dashboard. */
  estimatedWaitMinutes?: number;
  latestVitals?: Vitals;
  location?: string;
  notes?: string;
}

export interface VisitNote {
  id: ID;
  visitId: ID;
  authorId: ID;
  authorName: string;
  authorRole: string;
  at: ISODateString;
  body: string;
  kind: "triage" | "soap" | "nurse" | "discharge" | "addendum";
}
