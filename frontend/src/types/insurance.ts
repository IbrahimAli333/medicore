import { type ID, type ISODateString } from "./common";

export type ClaimStatus =
  | "pending"
  | "submitted"
  | "denied"
  | "approved"
  | "partially_approved";

export type PolicyStatus = "active" | "inactive" | "expired" | "pending_verification";
export type EligibilityStatus = "not_checked" | "eligible" | "ineligible" | "pending" | "error";
export type AuthorizationStatus = "pending" | "approved" | "denied" | "expired" | "cancelled";

export interface InsuranceProvider {
  id: ID;
  name: string;
  payerId?: string;
  contactEmail?: string;
  contactPhone?: string;
  address?: string;
  ediEndpoint?: string;
  isActive: boolean;
  createdAt: ISODateString;
  updatedAt: ISODateString;
}

export interface InsuranceProviderPayload {
  name: string;
  payerId?: string;
  contactEmail?: string;
  contactPhone?: string;
  address?: string;
  ediEndpoint?: string;
  isActive?: boolean;
}

export interface InsurancePolicy {
  id: ID;
  patientId: ID;
  patientName: string;
  patientMrn: string;
  providerId: ID;
  providerName: string;
  payerId?: string;
  planName: string;
  policyNumber: string;
  groupNumber?: string;
  subscriberName?: string;
  subscriberRelationship?: string;
  coverageStart: ISODateString;
  coverageEnd?: ISODateString;
  isPrimary: boolean;
  status: PolicyStatus;
  eligibilityStatus: EligibilityStatus;
  eligibilityCheckedAt?: ISODateString;
  eligibilityReference?: string;
  eligibilityNotes?: string;
  createdAt: ISODateString;
  updatedAt: ISODateString;
}

export interface InsurancePolicyPayload {
  patientId: ID;
  providerId: ID;
  planName: string;
  policyNumber: string;
  groupNumber?: string;
  subscriberName?: string;
  subscriberRelationship?: string;
  coverageStart: ISODateString;
  coverageEnd?: ISODateString;
  isPrimary?: boolean;
  status?: PolicyStatus;
}

export interface InsuranceAuthorization {
  id: ID;
  policyId: ID;
  patientId: ID;
  patientName: string;
  patientMrn: string;
  appointmentId?: ID;
  visitId?: ID;
  visitReference?: string;
  authorizationNumber?: string;
  serviceType: string;
  status: AuthorizationStatus;
  requestedAt?: ISODateString;
  approvedAt?: ISODateString;
  expiresAt?: ISODateString;
  notes?: string;
  createdAt: ISODateString;
  updatedAt: ISODateString;
}

export interface InsuranceAuthorizationPayload {
  policyId: ID;
  patientId: ID;
  appointmentId?: ID;
  visitId?: ID;
  authorizationNumber?: string;
  serviceType: string;
  status?: AuthorizationStatus;
  requestedAt?: ISODateString;
  approvedAt?: ISODateString;
  expiresAt?: ISODateString;
  notes?: string;
}

export interface Claim {
  id: ID;
  claimNumber: string;
  patientId: ID;
  patientName: string;
  patientMrn: string;
  policyId: ID;
  providerId: ID;
  providerName: string;
  payerId?: string;
  appointmentId?: ID;
  appointmentReference?: string;
  visitId?: ID;
  visitReference?: string;
  authorizationId?: ID;
  authorizationNumber?: string;
  status: ClaimStatus;
  serviceDate?: ISODateString;
  diagnosisCode?: string;
  procedureCode?: string;
  billedAmount: number;
  allowedAmount: number;
  payerPaidAmount: number;
  patientResponsibilityAmount: number;
  deductibleAmount: number;
  copayAmount: number;
  coinsuranceAmount: number;
  denialReason?: string;
  submittedAt?: ISODateString;
  adjudicatedAt?: ISODateString;
  notes?: string;
  createdAt: ISODateString;
  updatedAt: ISODateString;
}

export interface ClaimPayload {
  patientId: ID;
  policyId: ID;
  providerId?: ID;
  appointmentId?: ID;
  visitId?: ID;
  authorizationId?: ID;
  status?: ClaimStatus;
  serviceDate?: ISODateString;
  diagnosisCode?: string;
  procedureCode?: string;
  billedAmount?: number;
  allowedAmount?: number;
  payerPaidAmount?: number;
  patientResponsibilityAmount?: number;
  deductibleAmount?: number;
  copayAmount?: number;
  coinsuranceAmount?: number;
  denialReason?: string;
  submittedAt?: ISODateString;
  adjudicatedAt?: ISODateString;
  notes?: string;
}

export interface ClaimStatusPayload {
  status: ClaimStatus;
  denialReason?: string;
  notes?: string;
  allowedAmount?: number;
  payerPaidAmount?: number;
  deductibleAmount?: number;
  copayAmount?: number;
  coinsuranceAmount?: number;
}

export interface InsuranceAuditEvent {
  id: ID;
  actorId?: ID;
  actorName?: string;
  entityType: string;
  entityId?: string;
  action: string;
  patientId?: ID;
  claimId?: ID;
  policyId?: ID;
  details?: Record<string, unknown>;
  createdAt: ISODateString;
}

export interface InsuranceDashboard {
  totalClaims: number;
  pendingClaims: number;
  submittedClaims: number;
  approvedClaims: number;
  deniedClaims: number;
  partiallyApprovedClaims: number;
  totalBilledAmount: number;
  totalAllowedAmount: number;
  totalPayerPaidAmount: number;
  totalPatientResponsibilityAmount: number;
  activePolicies: number;
  activeProviders: number;
  statusBreakdown: Array<{ status: ClaimStatus; count: number }>;
  recentClaims: Claim[];
}
