"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import {
  clinicalApi,
  type CarePlanListParams,
  type ClinicalNoteListParams,
  type ClinicalOrderListParams,
} from "@/lib/api/clinical";
import { imagingKeys } from "@/lib/hooks/use-imaging";
import { useHospitalStore } from "@/store/hospital-store";
import { type ID, type ListParams } from "@/types/common";
import {
  type CarePlanPayload,
  type CarePlanProgressPayload,
  type ClinicalNoteAddendumPayload,
  type ClinicalNoteAmendPayload,
  type ClinicalNotePayload,
  type ClinicalOrderActionPayload,
  type ClinicalOrderPayload,
  type DischargeSummaryPayload,
} from "@/types/clinical";

export const clinicalKeys = {
  all: (hospitalId?: string | null) => ["clinical", hospitalId ?? "global"] as const,
  dashboard: (hospitalId?: string | null) => [...clinicalKeys.all(hospitalId), "dashboard"] as const,
  chart: (hospitalId: string | null | undefined, patientId: ID) =>
    [...clinicalKeys.all(hospitalId), "chart", patientId] as const,
  notes: (hospitalId?: string | null) => [...clinicalKeys.all(hospitalId), "notes"] as const,
  noteList: (hospitalId: string | null | undefined, params?: ClinicalNoteListParams) =>
    [...clinicalKeys.notes(hospitalId), params ?? {}] as const,
  orders: (hospitalId?: string | null) => [...clinicalKeys.all(hospitalId), "orders"] as const,
  orderList: (hospitalId: string | null | undefined, params?: ClinicalOrderListParams) =>
    [...clinicalKeys.orders(hospitalId), params ?? {}] as const,
  orderQueue: (hospitalId: string | null | undefined, params?: ListParams) =>
    [...clinicalKeys.orders(hospitalId), "queue", params ?? {}] as const,
  consultationQueue: (hospitalId: string | null | undefined, params?: ListParams) =>
    [...clinicalKeys.orders(hospitalId), "consultations", params ?? {}] as const,
  carePlans: (hospitalId?: string | null) => [...clinicalKeys.all(hospitalId), "care-plans"] as const,
  carePlanList: (hospitalId: string | null | undefined, params?: CarePlanListParams) =>
    [...clinicalKeys.carePlans(hospitalId), params ?? {}] as const,
  dischargeSummaries: (hospitalId?: string | null) => [...clinicalKeys.all(hospitalId), "discharge-summaries"] as const,
  dischargeList: (hospitalId: string | null | undefined, params?: CarePlanListParams) =>
    [...clinicalKeys.dischargeSummaries(hospitalId), params ?? {}] as const,
};

function useClinicalInvalidation() {
  const queryClient = useQueryClient();
  const hospitalId = useHospitalStore((s) => s.current?.id);
  return {
    hospitalId,
    queryClient,
    invalidateClinical: () => queryClient.invalidateQueries({ queryKey: clinicalKeys.all(hospitalId) }),
  };
}

export function useClinicalDashboard() {
  const hospitalId = useHospitalStore((s) => s.current?.id);
  return useQuery({
    queryKey: clinicalKeys.dashboard(hospitalId),
    queryFn: () => clinicalApi.dashboard(),
  });
}

export function useClinicalPatientChart(patientId: ID | undefined) {
  const hospitalId = useHospitalStore((s) => s.current?.id);
  return useQuery({
    queryKey: clinicalKeys.chart(hospitalId, patientId ?? ""),
    queryFn: () => clinicalApi.patientChart(patientId ?? ""),
    enabled: Boolean(patientId),
  });
}

export function useClinicalNotes(params?: ClinicalNoteListParams, options?: { enabled?: boolean }) {
  const hospitalId = useHospitalStore((s) => s.current?.id);
  return useQuery({
    queryKey: clinicalKeys.noteList(hospitalId, params),
    queryFn: () => clinicalApi.listNotes(params),
    enabled: options?.enabled ?? true,
  });
}

export function useClinicalOrders(params?: ClinicalOrderListParams) {
  const hospitalId = useHospitalStore((s) => s.current?.id);
  return useQuery({
    queryKey: clinicalKeys.orderList(hospitalId, params),
    queryFn: () => clinicalApi.listOrders(params),
  });
}

export function useClinicalOrderQueue(params?: ListParams) {
  const hospitalId = useHospitalStore((s) => s.current?.id);
  return useQuery({
    queryKey: clinicalKeys.orderQueue(hospitalId, params),
    queryFn: () => clinicalApi.orderQueue(params),
  });
}

export function useClinicalConsultationQueue(params?: ListParams) {
  const hospitalId = useHospitalStore((s) => s.current?.id);
  return useQuery({
    queryKey: clinicalKeys.consultationQueue(hospitalId, params),
    queryFn: () => clinicalApi.consultationQueue(params),
  });
}

export function useClinicalCarePlans(params?: CarePlanListParams) {
  const hospitalId = useHospitalStore((s) => s.current?.id);
  return useQuery({
    queryKey: clinicalKeys.carePlanList(hospitalId, params),
    queryFn: () => clinicalApi.listCarePlans(params),
  });
}

export function useClinicalDischargeSummaries(params?: CarePlanListParams) {
  const hospitalId = useHospitalStore((s) => s.current?.id);
  return useQuery({
    queryKey: clinicalKeys.dischargeList(hospitalId, params),
    queryFn: () => clinicalApi.listDischargeSummaries(params),
  });
}

export function useCreateClinicalNote() {
  const { invalidateClinical } = useClinicalInvalidation();
  return useMutation({
    mutationFn: (payload: ClinicalNotePayload) => clinicalApi.createNote(payload),
    onSuccess: invalidateClinical,
  });
}

export function useUpdateClinicalNote() {
  const { invalidateClinical } = useClinicalInvalidation();
  return useMutation({
    mutationFn: ({ id, payload }: { id: ID; payload: Partial<ClinicalNotePayload> }) => clinicalApi.updateNote(id, payload),
    onSuccess: invalidateClinical,
  });
}

export function useSignClinicalNote() {
  const { invalidateClinical } = useClinicalInvalidation();
  return useMutation({
    mutationFn: (id: ID) => clinicalApi.signNote(id),
    onSuccess: invalidateClinical,
  });
}

export function useAmendClinicalNote() {
  const { invalidateClinical } = useClinicalInvalidation();
  return useMutation({
    mutationFn: ({ id, payload }: { id: ID; payload: ClinicalNoteAmendPayload }) => clinicalApi.amendNote(id, payload),
    onSuccess: invalidateClinical,
  });
}

export function useAddClinicalNoteAddendum() {
  const { invalidateClinical } = useClinicalInvalidation();
  return useMutation({
    mutationFn: ({ id, payload }: { id: ID; payload: ClinicalNoteAddendumPayload }) => clinicalApi.addAddendum(id, payload),
    onSuccess: invalidateClinical,
  });
}

export function useArchiveClinicalNote() {
  const { invalidateClinical } = useClinicalInvalidation();
  return useMutation({
    mutationFn: (id: ID) => clinicalApi.archiveNote(id),
    onSuccess: invalidateClinical,
  });
}

export function useCreateClinicalOrder() {
  const { hospitalId, invalidateClinical, queryClient } = useClinicalInvalidation();
  return useMutation({
    mutationFn: (payload: ClinicalOrderPayload) => clinicalApi.createOrder(payload),
    onSuccess: (order) => {
      invalidateClinical();
      if (order.orderType === "imaging") {
        queryClient.invalidateQueries({ queryKey: imagingKeys.all(hospitalId) });
      }
    },
  });
}

export function useClinicalOrderAction() {
  const { invalidateClinical } = useClinicalInvalidation();
  return useMutation({
    mutationFn: ({
      id,
      action,
      payload,
    }: {
      id: ID;
      action: "acknowledge" | "start" | "complete" | "cancel";
      payload?: ClinicalOrderActionPayload;
    }) => clinicalApi.orderAction(id, action, payload),
    onSuccess: invalidateClinical,
  });
}

export function useCreateClinicalCarePlan() {
  const { invalidateClinical } = useClinicalInvalidation();
  return useMutation({
    mutationFn: (payload: CarePlanPayload) => clinicalApi.createCarePlan(payload),
    onSuccess: invalidateClinical,
  });
}

export function useAddCarePlanProgress() {
  const { invalidateClinical } = useClinicalInvalidation();
  return useMutation({
    mutationFn: ({ id, payload }: { id: ID; payload: CarePlanProgressPayload }) => clinicalApi.addCarePlanProgress(id, payload),
    onSuccess: invalidateClinical,
  });
}

export function useCreateDischargeSummary() {
  const { invalidateClinical } = useClinicalInvalidation();
  return useMutation({
    mutationFn: (payload: DischargeSummaryPayload) => clinicalApi.createDischargeSummary(payload),
    onSuccess: invalidateClinical,
  });
}

export function useSignDischargeSummary() {
  const { invalidateClinical } = useClinicalInvalidation();
  return useMutation({
    mutationFn: (id: ID) => clinicalApi.signDischargeSummary(id),
    onSuccess: invalidateClinical,
  });
}
