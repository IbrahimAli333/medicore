import { type ID, type ISODateString } from "@/types/common";

export type ReceptionRecordKind = "patient" | "visit" | "inpatient_admission" | "invoice";

export interface ReceptionBillingSummary {
  invoiceId?: ID;
  invoiceNumber?: string;
  invoiceStatus?: string;
  subtotalAmount?: number;
  paidAmount?: number;
  refundedAmount?: number;
  balanceAmount?: number;
  hasBalance?: boolean;
}

export interface ReceptionInsuranceSummary {
  providerName?: string;
  policyId?: ID;
  policyNumber?: string;
  policyStatus?: string;
  eligibilityStatus?: string;
  authorizationId?: ID;
  authorizationNumber?: string;
  authorizationStatus?: string;
  claimId?: ID;
  claimNumber?: string;
  claimStatus?: string;
}

export interface ReceptionSearchRow {
  patientId: ID;
  patientMrn: string;
  patientDisplayName: string;
  patientGender?: string;
  patientDob?: ISODateString;
  recordKind: ReceptionRecordKind;
  recordId: ID;
  recordNumber?: string;
  entryDate: ISODateString;
  departmentId?: ID;
  departmentName?: string;
  doctorId?: ID;
  doctorName?: string;
  careSetting?: string;
  visitType?: string;
  status?: string;
  visitId?: ID;
  admissionId?: ID;
  invoiceId?: ID;
  claimId?: ID;
  claimNumber?: string;
  billingSummary?: ReceptionBillingSummary;
  insuranceSummary?: ReceptionInsuranceSummary;
}
