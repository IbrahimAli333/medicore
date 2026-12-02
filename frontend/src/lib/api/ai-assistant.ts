import { type ID, type ListParams } from "@/types/common";
import {
  type AIAssistantMessage,
  type AIAssistantMessagePayload,
  type AIAssistantSession,
  type AIAssistantSessionPayload,
  type AIAuditEvent,
  type AINoteDraftPayload,
  type AIOperationalSummaryPayload,
  type AISafetyRule,
  type AISessionStatus,
  type AISuggestion,
  type AISuggestionDecisionPayload,
  type AISuggestionStatus,
  type AIMessageSender,
} from "@/types/ai-assistant";

import { apiGet, apiPost } from "./client";
import { endpoints } from "./endpoints";
import { type components } from "./generated";

type UserDto = components["schemas"]["AIUserSummary"];
type PatientDto = components["schemas"]["AIPatientSummary"];
type MessageDto = components["schemas"]["AIAssistantMessageRead"];
type MessagePayloadDto = components["schemas"]["AIAssistantMessageCreate"];
type SuggestionDto = components["schemas"]["AISuggestionRead"];
type SessionDto = components["schemas"]["AIAssistantSessionRead"];
type SessionPayloadDto = components["schemas"]["AIAssistantSessionCreate"];
type AuditEventDto = components["schemas"]["AIAuditEventRead"];
type NoteDraftPayloadDto = components["schemas"]["AINoteDraftRequest"];
type OperationalPayloadDto = components["schemas"]["AIOperationalSummaryRequest"];
type SuggestionDecisionDto = components["schemas"]["AISuggestionDecision"];

export interface AISessionListParams extends ListParams {
  patientId?: ID;
  moduleContext?: string;
  status?: AISessionStatus;
}

export interface AISuggestionListParams extends ListParams {
  patientId?: ID;
  moduleContext?: string;
  suggestionType?: string;
  status?: AISuggestionStatus;
}

export interface AIAuditListParams extends ListParams {
  patientId?: ID;
  moduleContext?: string;
  action?: string;
  createdFrom?: string;
  createdTo?: string;
}

function cleanParams(params?: Record<string, unknown>) {
  return Object.fromEntries(Object.entries(params ?? {}).filter(([, value]) => value !== undefined && value !== "" && value !== null));
}

function messageSender(value: string): AIMessageSender {
  if (value === "assistant" || value === "system") return value;
  return "user";
}

function sessionStatus(value: string): AISessionStatus {
  if (value === "closed" || value === "archived") return value;
  return "active";
}

function suggestionStatus(value: string): AISuggestionStatus {
  if (value === "accepted" || value === "rejected") return value;
  return "pending";
}

function toPatient(dto?: PatientDto | null) {
  if (!dto) return undefined;
  return {
    id: dto.id,
    mrn: dto.medical_record_number,
    firstName: dto.first_name,
    middleName: dto.middle_name ?? undefined,
    lastName: dto.last_name,
  };
}

function toUser(dto?: UserDto | null) {
  if (!dto) return undefined;
  return {
    id: dto.id,
    fullName: dto.full_name,
    role: dto.role,
  };
}

function toMessage(dto: MessageDto): AIAssistantMessage {
  return {
    id: dto.id,
    sessionId: dto.session_id,
    sender: messageSender(dto.sender),
    content: dto.content,
    isAiGenerated: dto.is_ai_generated,
    metadata: dto.metadata_json ?? undefined,
    createdAt: dto.created_at,
  };
}

function toSuggestion(dto: SuggestionDto): AISuggestion {
  return {
    id: dto.id,
    sessionId: dto.session_id ?? undefined,
    messageId: dto.message_id ?? undefined,
    requestingUserId: dto.requesting_user_id,
    patientId: dto.patient_id ?? undefined,
    moduleContext: dto.module_context,
    suggestionType: dto.suggestion_type,
    title: dto.title,
    content: dto.content,
    status: suggestionStatus(dto.status),
    acceptedById: dto.accepted_by_id ?? undefined,
    acceptedAt: dto.accepted_at ?? undefined,
    rejectedById: dto.rejected_by_id ?? undefined,
    rejectedAt: dto.rejected_at ?? undefined,
    reviewNote: dto.review_note ?? undefined,
    safetyFlags: dto.safety_flags_json ?? undefined,
    sourceContext: dto.source_context_json ?? undefined,
    createdAt: dto.created_at,
    updatedAt: dto.updated_at,
    patient: toPatient(dto.patient),
    requestingUser: toUser(dto.requesting_user),
  };
}

function toSession(dto: SessionDto): AIAssistantSession {
  return {
    id: dto.id,
    requestingUserId: dto.requesting_user_id,
    patientId: dto.patient_id ?? undefined,
    moduleContext: dto.module_context,
    title: dto.title ?? undefined,
    status: sessionStatus(dto.status),
    safetyScope: dto.safety_scope_json ?? undefined,
    createdAt: dto.created_at,
    updatedAt: dto.updated_at,
    patient: toPatient(dto.patient),
    requestingUser: toUser(dto.requesting_user),
    messages: (dto.messages ?? []).map(toMessage),
    suggestions: (dto.suggestions ?? []).map(toSuggestion),
  };
}

function toAudit(dto: AuditEventDto): AIAuditEvent {
  return {
    id: dto.id,
    actorId: dto.actor_id ?? undefined,
    sessionId: dto.session_id ?? undefined,
    suggestionId: dto.suggestion_id ?? undefined,
    patientId: dto.patient_id ?? undefined,
    moduleContext: dto.module_context,
    action: dto.action,
    details: dto.details_json ?? undefined,
    createdAt: dto.created_at,
    actor: toUser(dto.actor),
    patient: toPatient(dto.patient),
  };
}

function sessionPayload(payload: AIAssistantSessionPayload): SessionPayloadDto {
  return {
    patient_id: payload.patientId,
    module_context: payload.moduleContext,
    title: payload.title,
  };
}

function messagePayload(payload: AIAssistantMessagePayload): MessagePayloadDto {
  return {
    content: payload.content,
    metadata_json: payload.metadata,
  };
}

function noteDraftPayload(payload: AINoteDraftPayload): NoteDraftPayloadDto {
  return {
    patient_id: payload.patientId,
    draft_type: payload.draftType,
    module_context: payload.moduleContext ?? "clinical",
    session_id: payload.sessionId,
    visit_id: payload.visitId,
    admission_id: payload.admissionId,
    surgical_case_id: payload.surgicalCaseId,
    prompt: payload.prompt,
  };
}

function operationalPayload(payload: AIOperationalSummaryPayload): OperationalPayloadDto {
  return {
    summary_type: payload.summaryType,
    module_context: payload.moduleContext,
    session_id: payload.sessionId,
    department_id: payload.departmentId,
    prompt: payload.prompt,
  };
}

export const aiAssistantApi = {
  safetyRules: () => apiGet<AISafetyRule[]>(endpoints.aiAssistant.safetyRules),
  listSessions: async (params?: AISessionListParams) => {
    const data = await apiGet<SessionDto[]>(endpoints.aiAssistant.sessions, {
      params: cleanParams({
        skip: params?.page ? (params.page - 1) * (params.pageSize ?? 20) : params?.skip,
        limit: params?.pageSize,
        patient_id: params?.patientId,
        module_context: params?.moduleContext,
        status: params?.status,
      }),
    });
    return data.map(toSession);
  },
  createSession: async (payload: AIAssistantSessionPayload) => {
    const data = await apiPost<SessionDto, SessionPayloadDto>(endpoints.aiAssistant.sessions, sessionPayload(payload));
    return toSession(data);
  },
  getSession: async (id: ID) => {
    const data = await apiGet<SessionDto>(endpoints.aiAssistant.session(id));
    return toSession(data);
  },
  addMessage: async (id: ID, payload: AIAssistantMessagePayload) => {
    const data = await apiPost<MessageDto, MessagePayloadDto>(endpoints.aiAssistant.messages(id), messagePayload(payload));
    return toMessage(data);
  },
  listSuggestions: async (params?: AISuggestionListParams) => {
    const data = await apiGet<SuggestionDto[]>(endpoints.aiAssistant.suggestions, {
      params: cleanParams({
        skip: params?.page ? (params.page - 1) * (params.pageSize ?? 20) : params?.skip,
        limit: params?.pageSize,
        patient_id: params?.patientId,
        module_context: params?.moduleContext,
        suggestion_type: params?.suggestionType,
        status: params?.status,
      }),
    });
    return data.map(toSuggestion);
  },
  generateNoteDraft: async (payload: AINoteDraftPayload) => {
    const data = await apiPost<SuggestionDto, NoteDraftPayloadDto>(endpoints.aiAssistant.noteDrafts, noteDraftPayload(payload));
    return toSuggestion(data);
  },
  generateOperationalSummary: async (payload: AIOperationalSummaryPayload) => {
    const data = await apiPost<SuggestionDto, OperationalPayloadDto>(endpoints.aiAssistant.operationalSummaries, operationalPayload(payload));
    return toSuggestion(data);
  },
  acceptSuggestion: async (id: ID, payload?: AISuggestionDecisionPayload) => {
    const data = await apiPost<SuggestionDto, SuggestionDecisionDto>(endpoints.aiAssistant.acceptSuggestion(id), { review_note: payload?.reviewNote });
    return toSuggestion(data);
  },
  rejectSuggestion: async (id: ID, payload?: AISuggestionDecisionPayload) => {
    const data = await apiPost<SuggestionDto, SuggestionDecisionDto>(endpoints.aiAssistant.rejectSuggestion(id), { review_note: payload?.reviewNote });
    return toSuggestion(data);
  },
  listAuditEvents: async (params?: AIAuditListParams) => {
    const data = await apiGet<AuditEventDto[]>(endpoints.aiAssistant.auditEvents, {
      params: cleanParams({
        skip: params?.page ? (params.page - 1) * (params.pageSize ?? 20) : params?.skip,
        limit: params?.pageSize,
        patient_id: params?.patientId,
        module_context: params?.moduleContext,
        action: params?.action,
        created_from: params?.createdFrom,
        created_to: params?.createdTo,
      }),
    });
    return data.map(toAudit);
  },
};
