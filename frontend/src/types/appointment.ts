import { type ID, type ISODateString } from "./common";

export type AppointmentStatus =
  | "scheduled"
  | "confirmed"
  | "checked_in"
  | "in_progress"
  | "completed"
  | "cancelled"
  | "no_show";

export type AppointmentType =
  | "consultation"
  | "follow_up"
  | "procedure"
  | "lab"
  | "imaging"
  | "telehealth";

export interface Appointment {
  id: ID;
  patientId: ID;
  patientName: string;
  patientMrn: string;
  doctorId: ID;
  doctorName: string;
  departmentId: ID;
  departmentName: string;
  type: AppointmentType;
  /** UTC ISO string for the slot start. */
  startAt: ISODateString;
  /** Duration in minutes. */
  durationMinutes: number;
  status: AppointmentStatus;
  reason?: string;
  location?: string;
  /** Telehealth link, when applicable. */
  joinUrl?: string;
}

export interface AppointmentProvider {
  /** User id accepted by appointment doctorId fields. */
  id: ID;
  fullName: string;
  firstName: string;
  lastName: string;
  role: "doctor";
  title?: string;
  departmentId?: ID;
  departmentName?: string;
  specialties?: string[];
  status: "active";
}

export interface TimeSlot {
  /** UTC ISO string. */
  start: ISODateString;
  durationMinutes: number;
  available: boolean;
  /** Optional reason a slot is unavailable. */
  unavailableReason?: "booked" | "out_of_hours" | "blocked";
}

export type AppointmentCreatePayload = Omit<
  Appointment,
  "id" | "patientName" | "patientMrn" | "doctorName" | "departmentName"
>;
