import { type ID, type ISODateString } from "./common";

export type MedicationOrderStatus =
  | "ordered"
  | "verified"
  | "dispensing"
  | "dispensed"
  | "administered"
  | "cancelled"
  | "expired";

export type MedicationPriority = "stat" | "urgent" | "routine";
export type MedicationWarningType = "interaction" | "allergy" | "controlled_substance";
export type MedicationWarningSeverity = "info" | "warning" | "critical";
export type MedicationAdministrationStatus = "administered" | "held" | "refused" | "missed";

export interface MedicationCatalogItem {
  id: ID;
  code: string;
  name: string;
  genericName?: string;
  brandName?: string;
  rxnormCode?: string;
  form: string;
  strength: string;
  route: string;
  therapeuticClass?: string;
  interactionGroup?: string;
  allergyTerms: string[];
  controlledSubstance: boolean;
  controlledSchedule?: string;
  highAlert: boolean;
  isActive: boolean;
  createdAt: ISODateString;
  updatedAt: ISODateString;
}

export interface MedicationWarning {
  id: ID;
  orderId: ID;
  patientId: ID;
  warningType: MedicationWarningType;
  severity: MedicationWarningSeverity;
  message: string;
  relatedMedicationOrderId?: ID;
  acknowledgedAt?: ISODateString;
  acknowledgedById?: ID;
  acknowledgedByName?: string;
  notes?: string;
  createdAt: ISODateString;
}

export interface MedicationDispense {
  id: ID;
  orderId: ID;
  fillNumber: number;
  status: string;
  quantityDispensed: string;
  daysSupply?: number;
  lotNumber?: string;
  expirationDate?: ISODateString;
  dispensedAt: ISODateString;
  dispensedById: ID;
  dispensedByName?: string;
  notes?: string;
}

export interface MedicationAdministration {
  id: ID;
  orderId: ID;
  patientId: ID;
  status: MedicationAdministrationStatus;
  scheduledAt?: ISODateString;
  administeredAt: ISODateString;
  administeredById: ID;
  administeredByName?: string;
  doseGiven: string;
  route: string;
  site?: string;
  patientResponse?: string;
  notes?: string;
}

export interface MedicationOrder {
  id: ID;
  orderNumber: string;
  patientId: ID;
  patientName: string;
  patientMrn: string;
  patientDob?: ISODateString;
  patientSex?: "male" | "female" | "other" | "unknown";
  patientAllergies?: string;
  visitId?: ID;
  admissionId?: ID;
  encounterNumber?: string;
  prescribingProviderId: ID;
  prescribingProviderName: string;
  departmentName?: string;
  medicationId?: ID;
  medicationCode: string;
  medicationName: string;
  genericName?: string;
  status: MedicationOrderStatus;
  priority: MedicationPriority;
  dose: string;
  doseUnit?: string;
  route: string;
  frequency: string;
  quantity?: string;
  daysSupply?: number;
  refillsAllowed: number;
  refillsRemaining: number;
  instructions?: string;
  diagnosis?: string;
  controlledSubstance: boolean;
  controlledSchedule?: string;
  highAlert: boolean;
  hasWarnings: boolean;
  orderedAt: ISODateString;
  startAt?: ISODateString;
  expiresAt?: ISODateString;
  nextDueAt?: ISODateString;
  verifiedAt?: ISODateString;
  verifiedByName?: string;
  dispensingStartedAt?: ISODateString;
  dispensingStartedByName?: string;
  dispensedAt?: ISODateString;
  dispensedByName?: string;
  administeredAt?: ISODateString;
  administeredByName?: string;
  cancelledAt?: ISODateString;
  cancelReason?: string;
  medication?: MedicationCatalogItem;
  warnings: MedicationWarning[];
  dispenses: MedicationDispense[];
  administrations: MedicationAdministration[];
}

export interface MedicationCatalogPayload {
  code: string;
  name: string;
  genericName?: string;
  brandName?: string;
  rxnormCode?: string;
  form: string;
  strength: string;
  route: string;
  therapeuticClass?: string;
  interactionGroup?: string;
  allergyTerms?: string[];
  controlledSubstance?: boolean;
  controlledSchedule?: string;
  highAlert?: boolean;
  isActive?: boolean;
}

export interface MedicationOrderCreatePayload {
  patientId: ID;
  visitId?: ID;
  admissionId?: ID;
  prescribingProviderId?: ID;
  departmentId?: ID;
  medicationId: ID;
  priority: MedicationPriority;
  dose: string;
  doseUnit?: string;
  route?: string;
  frequency: string;
  quantity?: string;
  daysSupply?: number;
  refillsAllowed?: number;
  instructions?: string;
  diagnosis?: string;
  orderedAt?: ISODateString;
  startAt?: ISODateString;
  expiresAt?: ISODateString;
  nextDueAt?: ISODateString;
}

export interface MedicationOrderUpdatePayload {
  prescribingProviderId?: ID;
  departmentId?: ID;
  admissionId?: ID;
  priority?: MedicationPriority;
  dose?: string;
  doseUnit?: string;
  route?: string;
  frequency?: string;
  quantity?: string;
  daysSupply?: number;
  refillsAllowed?: number;
  refillsRemaining?: number;
  instructions?: string;
  diagnosis?: string;
  startAt?: ISODateString;
  expiresAt?: ISODateString;
  nextDueAt?: ISODateString;
}

export interface PharmacyDispensePayload {
  quantityDispensed: string;
  daysSupply?: number;
  lotNumber?: string;
  expirationDate?: ISODateString;
  dispensedAt?: ISODateString;
  notes?: string;
}

export interface PharmacyAdministrationPayload {
  status: MedicationAdministrationStatus;
  scheduledAt?: ISODateString;
  administeredAt?: ISODateString;
  doseGiven?: string;
  route?: string;
  site?: string;
  patientResponse?: string;
  notes?: string;
}

export interface PharmacyWarningAckPayload {
  notes?: string;
}

export interface PharmacyWarningSummary {
  warningId: ID;
  orderId: ID;
  orderNumber: string;
  patientId: ID;
  patientName: string;
  patientMrn: string;
  medicationName: string;
  warningType: MedicationWarningType;
  severity: MedicationWarningSeverity;
  message: string;
  acknowledged: boolean;
  acknowledgedAt?: ISODateString;
  createdAt: ISODateString;
}

export interface PharmacyDashboardSummary {
  ordersOpen: number;
  ordered: number;
  verified: number;
  dispensing: number;
  dispensed: number;
  administeredToday: number;
  cancelled: number;
  expired: number;
  warningsOpen: number;
  controlledOpen: number;
  refillsAvailable: number;
  pipeline: Array<{ status: MedicationOrderStatus; count: number }>;
}

export interface PharmacyAuditEvent {
  id: ID;
  actorId?: ID;
  entityType: string;
  entityId?: string;
  action: string;
  patientId?: ID;
  orderId?: ID;
  medicationId?: ID;
  warningId?: ID;
  dispenseId?: ID;
  administrationId?: ID;
  details?: Record<string, unknown>;
  createdAt: ISODateString;
}
