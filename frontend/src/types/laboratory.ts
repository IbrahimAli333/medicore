import { type ID, type ISODateString } from "./common";

/**
 * Laboratory / LIS domain. Mirrors HL7 v2 ORM / ORU semantics:
 *   Order   = ORM (the request)
 *   Specimen = the physical sample collected to satisfy that order
 *   Result   = ORU (one row per analyte returned)
 *
 * Backend integration is owned by Codex — this file is the UI contract every
 * lab component reads from. Once `lib/api/laboratory.ts` is implemented these
 * types should match the wire shapes exactly.
 */

export type LabPriority = "stat" | "urgent" | "routine";

export type LabOrderStatus =
  | "requested" // provider placed the order, no specimen yet
  | "collected" // specimen drawn, in transit
  | "in_lab" // received and accessioned
  | "processing" // analyzer is running
  | "result_pending" // resulted, awaiting tech verification
  | "resulted" // verified results released to chart
  | "cancelled";

export type SpecimenStatus =
  | "ordered"
  | "collected"
  | "in_transit"
  | "received"
  | "processing"
  | "stored"
  | "discarded";

export type SpecimenType =
  | "blood"
  | "serum"
  | "plasma"
  | "urine"
  | "csf"
  | "tissue"
  | "swab"
  | "stool"
  | "other";

/**
 * Per-analyte result flag. Color-blind safe pairing: every variant has
 * a distinct icon and label so the UI never relies on color alone.
 */
export type ResultFlag =
  | "normal"
  | "low"
  | "high"
  | "critical_low"
  | "critical_high"
  | "abnormal" // qualitative abnormal (e.g. positive culture)
  | "pending";

export interface LabPanel {
  id: ID;
  code: string;
  name: string;
  /** LOINC code where applicable. */
  loinc?: string;
  /** Tests included in the panel. */
  testCodes: string[];
  /** Typical turnaround in minutes. */
  turnaroundMinutes: number;
  /** Required specimen type. */
  specimenType: SpecimenType;
}

export interface LabTestCatalog {
  id: ID;
  code: string;
  name: string;
  loinc?: string;
  panelCode: string;
  panelName: string;
  specimenType: SpecimenType;
  defaultContainer?: string;
  unit?: string;
  referenceLow?: number;
  referenceHigh?: number;
  criticalLow?: number;
  criticalHigh?: number;
  referenceText?: string;
  turnaroundMinutes: number;
  isActive: boolean;
  createdAt: ISODateString;
  updatedAt: ISODateString;
}

export interface LabTest {
  id?: ID;
  catalogTestId?: ID;
  code: string;
  name: string;
  unit?: string;
  /** Reference range, expressed numerically when possible. */
  referenceLow?: number;
  referenceHigh?: number;
  /** Critical thresholds. */
  criticalLow?: number;
  criticalHigh?: number;
  /** Free-text reference range for qualitative tests. */
  referenceText?: string;
}

export interface Specimen {
  id: ID;
  accessionNumber: string;
  orderId: ID;
  type: SpecimenType;
  container?: string;
  /** Anatomic site or draw location. */
  source?: string;
  collectedAt?: ISODateString;
  collectedById?: ID;
  collectedByName?: string;
  receivedAt?: ISODateString;
  receivedById?: ID;
  status: SpecimenStatus;
  /** Free-text issues (hemolysis, clotted, etc.). */
  conditions?: string[];
}

export interface LabResult {
  id: ID;
  orderId: ID;
  orderTestId?: ID;
  testCode: string;
  testName: string;
  /** String so we can hold qualitative results like "Positive". */
  value: string;
  unit?: string;
  flag: ResultFlag;
  referenceLow?: number;
  referenceHigh?: number;
  referenceText?: string;
  enteredAt?: ISODateString;
  enteredById?: ID;
  enteredByName?: string;
  verifiedAt?: ISODateString;
  verifiedById?: ID;
  verifiedByName?: string;
  /** Recorded when a critical value is called to the ordering provider. */
  criticalAck?: {
    id?: ID;
    acknowledgedAt: ISODateString;
    acknowledgedById: ID;
    acknowledgedByName: string;
    notifiedTo: string;
    notes?: string;
  };
  /** Methodology / analyzer used. */
  methodology?: string;
}

export interface LabOrder {
  id: ID;
  orderNumber: string;
  patientId: ID;
  patientName: string;
  patientMrn: string;
  patientDob?: ISODateString;
  patientSex?: "male" | "female" | "other" | "unknown";
  /** Originating visit / encounter. */
  visitId?: ID;
  encounterNumber?: string;
  /** Ordering clinician. */
  orderedById: ID;
  orderedByName: string;
  /** Department or floor the patient is on. */
  departmentName?: string;
  status: LabOrderStatus;
  priority: LabPriority;
  /** Panel ordered (e.g. "CBC", "BMP"). */
  panelCode: string;
  panelName: string;
  /** Tests inside the panel — used for the result-entry rows. */
  tests: LabTest[];
  /** Free-text clinical context surfaced to the lab tech. */
  clinicalNote?: string;
  /** Critical or routine? Computed by backend or derived from priority. */
  hasCriticalResult?: boolean;
  requestedAt: ISODateString;
  collectedAt?: ISODateString;
  reportedAt?: ISODateString;
  specimen?: Specimen;
  results: LabResult[];
}

export interface LabCatalogPayload {
  code: string;
  name: string;
  loinc?: string;
  panelCode: string;
  panelName: string;
  specimenType: SpecimenType;
  defaultContainer?: string;
  unit?: string;
  referenceLow?: number;
  referenceHigh?: number;
  criticalLow?: number;
  criticalHigh?: number;
  referenceText?: string;
  turnaroundMinutes?: number;
  isActive?: boolean;
}

export interface LabOrderTestPayload {
  catalogTestId?: ID;
  testCode?: string;
  testName?: string;
  loinc?: string;
  unit?: string;
  referenceLow?: number;
  referenceHigh?: number;
  criticalLow?: number;
  criticalHigh?: number;
  referenceText?: string;
}

export interface LabOrderCreatePayload {
  patientId: ID;
  visitId?: ID;
  orderingProviderId?: ID;
  departmentId?: ID;
  priority: LabPriority;
  panelCode: string;
  panelName: string;
  clinicalNote?: string;
  requestedAt?: ISODateString;
  tests: LabOrderTestPayload[];
}

export interface LabOrderUpdatePayload {
  orderingProviderId?: ID;
  departmentId?: ID;
  priority?: LabPriority;
  clinicalNote?: string;
}

export interface LabSpecimenCollectPayload {
  specimenType: SpecimenType;
  container?: string;
  source?: string;
  collectedAt?: ISODateString;
  conditions?: string[];
}

export interface LabSpecimenReceivePayload {
  receivedAt?: ISODateString;
  conditions?: string[];
}

export interface LabResultEntryPayload {
  orderTestId?: ID;
  testCode?: string;
  value: string;
  methodology?: string;
  notes?: string;
}

export interface LabCriticalAcknowledgePayload {
  notifiedTo: string;
  notes?: string;
}

export interface LabAuditEvent {
  id: ID;
  actorId?: ID;
  entityType: string;
  entityId?: string;
  action: string;
  patientId?: ID;
  orderId?: ID;
  specimenId?: ID;
  resultId?: ID;
  details?: Record<string, unknown>;
  createdAt: ISODateString;
}

export interface CriticalResultSummary {
  orderId: ID;
  orderNumber: string;
  patientId: ID;
  patientName: string;
  patientMrn: string;
  resultId: ID;
  testCode: string;
  testName: string;
  value: string;
  unit?: string;
  flag: Extract<ResultFlag, "critical_low" | "critical_high">;
  resultedAt: ISODateString;
  acknowledged: boolean;
  acknowledgedAt?: ISODateString;
  acknowledgedByName?: string;
  orderingProviderName: string;
}

export interface LabDashboardSummary {
  ordersOpen: number;
  ordersStat: number;
  awaitingCollection: number;
  awaitingResult: number;
  awaitingVerification: number;
  criticalUnacknowledged: number;
  avgTurnaroundMinutes: number;
  /** Pipeline counts. */
  pipeline: Array<{ status: LabOrderStatus; count: number }>;
}
