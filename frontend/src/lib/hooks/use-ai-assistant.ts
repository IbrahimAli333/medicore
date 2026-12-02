"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import {
  aiAssistantApi,
  type AIAuditListParams,
  type AISessionListParams,
  type AISuggestionListParams,
} from "@/lib/api/ai-assistant";
import { useHospitalStore } from "@/store/hospital-store";
import { type ID } from "@/types/common";
import {
  type AIAssistantMessagePayload,
  type AIAssistantSessionPayload,
  type AINoteDraftPayload,
  type AIOperationalSummaryPayload,
  type AISuggestionDecisionPayload,
} from "@/types/ai-assistant";

export const aiAssistantKeys = {
  all: (hospitalId?: string | null) => ["ai-assistant", hospitalId ?? "global"] as const,
  safetyRules: (hospitalId?: string | null) => [...aiAssistantKeys.all(hospitalId), "safety-rules"] as const,
  sessions: (hospitalId?: string | null) => [...aiAssistantKeys.all(hospitalId), "sessions"] as const,
  sessionList: (hospitalId: string | null | undefined, params?: AISessionListParams) =>
    [...aiAssistantKeys.sessions(hospitalId), params ?? {}] as const,
  session: (hospitalId: string | null | undefined, id?: ID) => [...aiAssistantKeys.sessions(hospitalId), id] as const,
  suggestions: (hospitalId?: string | null) => [...aiAssistantKeys.all(hospitalId), "suggestions"] as const,
  suggestionList: (hospitalId: string | null | undefined, params?: AISuggestionListParams) =>
    [...aiAssistantKeys.suggestions(hospitalId), params ?? {}] as const,
  auditEvents: (hospitalId: string | null | undefined, params?: AIAuditListParams) =>
    [...aiAssistantKeys.all(hospitalId), "audit-events", params ?? {}] as const,
};

function useAIInvalidation() {
  const queryClient = useQueryClient();
  const hospitalId = useHospitalStore((s) => s.current?.id);
  return {
    hospitalId,
    invalidateAI: () => queryClient.invalidateQueries({ queryKey: aiAssistantKeys.all(hospitalId) }),
  };
}

export function useAISafetyRules() {
  const hospitalId = useHospitalStore((s) => s.current?.id);
  return useQuery({
    queryKey: aiAssistantKeys.safetyRules(hospitalId),
    queryFn: () => aiAssistantApi.safetyRules(),
    staleTime: 10 * 60_000,
  });
}

export function useAISessions(params?: AISessionListParams) {
  const hospitalId = useHospitalStore((s) => s.current?.id);
  return useQuery({
    queryKey: aiAssistantKeys.sessionList(hospitalId, params),
    queryFn: () => aiAssistantApi.listSessions(params),
  });
}

export function useAISession(id?: ID) {
  const hospitalId = useHospitalStore((s) => s.current?.id);
  return useQuery({
    queryKey: aiAssistantKeys.session(hospitalId, id),
    queryFn: () => aiAssistantApi.getSession(id as ID),
    enabled: Boolean(id),
  });
}

export function useAISuggestions(params?: AISuggestionListParams) {
  const hospitalId = useHospitalStore((s) => s.current?.id);
  return useQuery({
    queryKey: aiAssistantKeys.suggestionList(hospitalId, params),
    queryFn: () => aiAssistantApi.listSuggestions(params),
    refetchInterval: 30_000,
  });
}

export function useAIAuditEvents(params?: AIAuditListParams) {
  const hospitalId = useHospitalStore((s) => s.current?.id);
  return useQuery({
    queryKey: aiAssistantKeys.auditEvents(hospitalId, params),
    queryFn: () => aiAssistantApi.listAuditEvents(params),
    refetchInterval: 30_000,
  });
}

export function useCreateAISession() {
  const { invalidateAI } = useAIInvalidation();
  return useMutation({
    mutationFn: (payload: AIAssistantSessionPayload) => aiAssistantApi.createSession(payload),
    onSuccess: invalidateAI,
  });
}

export function useAddAIMessage() {
  const { invalidateAI } = useAIInvalidation();
  return useMutation({
    mutationFn: ({ id, payload }: { id: ID; payload: AIAssistantMessagePayload }) => aiAssistantApi.addMessage(id, payload),
    onSuccess: invalidateAI,
  });
}

export function useGenerateAINoteDraft() {
  const { invalidateAI } = useAIInvalidation();
  return useMutation({
    mutationFn: (payload: AINoteDraftPayload) => aiAssistantApi.generateNoteDraft(payload),
    onSuccess: invalidateAI,
  });
}

export function useGenerateAIOperationalSummary() {
  const { invalidateAI } = useAIInvalidation();
  return useMutation({
    mutationFn: (payload: AIOperationalSummaryPayload) => aiAssistantApi.generateOperationalSummary(payload),
    onSuccess: invalidateAI,
  });
}

export function useAcceptAISuggestion() {
  const { invalidateAI } = useAIInvalidation();
  return useMutation({
    mutationFn: ({ id, payload }: { id: ID; payload?: AISuggestionDecisionPayload }) => aiAssistantApi.acceptSuggestion(id, payload),
    onSuccess: invalidateAI,
  });
}

export function useRejectAISuggestion() {
  const { invalidateAI } = useAIInvalidation();
  return useMutation({
    mutationFn: ({ id, payload }: { id: ID; payload?: AISuggestionDecisionPayload }) => aiAssistantApi.rejectSuggestion(id, payload),
    onSuccess: invalidateAI,
  });
}
