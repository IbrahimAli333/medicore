import { type ID, type ISODateString } from "./common";
import { type PatientStatus } from "@/components/patients/patient-status-badge";

export type Sex = "male" | "female" | "other" | "unknown";

export interface Address {
  line1: string;
  line2?: string;
  city: string;
  state: string;
  postalCode: string;
  country: string;
}

export interface EmergencyContact {
  name: string;
  relationship: string;
  phone: string;
}

export interface Patient {
  id: ID;
  mrn: string;
  firstName: string;
  lastName: string;
  middleName?: string;
  dateOfBirth: ISODateString;
  sex: Sex;
  identityNumber?: string;
  organization?: string;
  socialGuaranteeNumber?: string;
  archiveNumber?: string;
  fileNumber?: string;
  bloodGroup?: string;
  workplace?: string;
  priorityReason?: string;
  preferredLanguage?: string;
  email?: string;
  phone?: string;
  address?: Address;
  emergencyContact?: EmergencyContact;
  primaryInsurance?: string;
  primaryInsuranceId?: ID;
  insurancePolicyNumber?: string;
  status: PatientStatus;
  registeredAt: ISODateString;
  lastVisitAt?: ISODateString;
  allergies?: string[];
  notes?: string;
}

export type PatientCreatePayload = Omit<
  Patient,
  "id" | "mrn" | "status" | "registeredAt" | "lastVisitAt"
>;
