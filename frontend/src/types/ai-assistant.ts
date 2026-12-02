import { type ID, type ISODateString } from "./common";

export type AIMessageSender = "user" | "assistant" | "system";
export type AISessionStatus = "active" | "closed" | "archived";
export type AISuggestionStatus = "pending" | "accepted" | "rejected";

export type AINoteDraftType =
  | "soap_note_draft"
  | "discharge_summary_draft"
  | "operative_note_draft"
  | "progress_note_summary"
  | "nursing_handoff_summary";

export type AIOperationalSummaryType =
  | "inventory_shortage_warning"
  | "bed_occupancy_summary"
  | "ed_bottleneck_summary"
  | "or_scheduling_conflict_summary"
  | "critical_alert_summary"
  | "billing_denial_trend_summary";

export interface AIUserSummary {
  id: ID;
  fullName: string;
  role: string;
}

export interface AIPatientSummary {
  id: ID;
  mrn: string;
  firstName: string;
  middleName?: string;
  lastName: string;
}

export interface AISafetyRule {
  key: string;
  label: string;
  description: string;
}

export interface AIAssistantMessage {
  id: ID;
  sessionId: ID;
  sender: AIMessageSender;
  content: string;
  isAiGenerated: boolean;
  metadata?: Record<string, unknown>;
  createdAt: ISODateString;
}

export interface AISuggestion {
  id: ID;
  sessionId?: ID;
  messageId?: ID;
  requestingUserId: ID;
  patientId?: ID;
  moduleContext: string;
  suggestionType: AINoteDraftType | AIOperationalSummaryType | string;
  title: string;
  content: string;
  status: AISuggestionStatus;
  acceptedById?: ID;
  acceptedAt?: ISODateString;
  rejectedById?: ID;
  rejectedAt?: ISODateString;
  reviewNote?: string;
  safetyFlags?: Record<string, unknown>;
  sourceContext?: Record<string, unknown>;
  createdAt: ISODateString;
  updatedAt: ISODateString;
  patient?: AIPatientSummary;
  requestingUser?: AIUserSummary;
}

export interface AIAssistantSession {
  id: ID;
  requestingUserId: ID;
  patientId?: ID;
  moduleContext: string;
  title?: string;
  status: AISessionStatus;
  safetyScope?: Record<string, unknown>;
  createdAt: ISODateString;
  updatedAt: ISODateString;
  patient?: AIPatientSummary;
  requestingUser?: AIUserSummary;
  messages: AIAssistantMessage[];
  suggestions: AISuggestion[];
}

export interface AIAuditEvent {
  id: ID;
  actorId?: ID;
  sessionId?: ID;
  suggestionId?: ID;
  patientId?: ID;
  moduleContext: string;
  action: string;
  details?: Record<string, unknown>;
  createdAt: ISODateString;
  actor?: AIUserSummary;
  patient?: AIPatientSummary;
}

export interface AIAssistantSessionPayload {
  patientId?: ID;
  moduleContext: string;
  title?: string;
}

export interface AIAssistantMessagePayload {
  content: string;
  metadata?: Record<string, unknown>;
}

export interface AINoteDraftPayload {
  patientId: ID;
  draftType: AINoteDraftType;
  moduleContext?: string;
  sessionId?: ID;
  visitId?: ID;
  admissionId?: ID;
  surgicalCaseId?: ID;
  prompt?: string;
}

export interface AIOperationalSummaryPayload {
  summaryType: AIOperationalSummaryType;
  moduleContext?: string;
  sessionId?: ID;
  departmentId?: ID;
  prompt?: string;
}

export interface AISuggestionDecisionPayload {
  reviewNote?: string;
}
