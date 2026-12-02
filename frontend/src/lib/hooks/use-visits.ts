"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { visitsApi, type VisitCreatePayload, type VisitListParams } from "@/lib/api/visits";
import { appointmentKeys } from "@/lib/hooks/use-appointments";
import { useHospitalStore } from "@/store/hospital-store";
import { type Paginated } from "@/types/common";
import { type Visit } from "@/types/visit";

export const visitKeys = {
  all: (hospitalId?: string | null) => ["visits", hospitalId ?? "global"] as const,
  lists: (hospitalId?: string | null) => [...visitKeys.all(hospitalId), "list"] as const,
  list: (hospitalId: string | null | undefined, params?: VisitListParams) =>
    [...visitKeys.lists(hospitalId), params ?? {}] as const,
  detail: (hospitalId: string | null | undefined, id: string) =>
    [...visitKeys.all(hospitalId), "detail", id] as const,
};

function updateVisitInPage(page: Paginated<Visit> | undefined, visit: Visit) {
  if (!page) return page;
  return {
    ...page,
    data: page.data.map((item) => (item.id === visit.id ? visit : item)),
  };
}

export function useVisits(params?: VisitListParams, options?: { enabled?: boolean }) {
  const hospitalId = useHospitalStore((s) => s.current?.id);
  return useQuery({
    queryKey: visitKeys.list(hospitalId, params),
    queryFn: () => visitsApi.list(params),
    enabled: options?.enabled ?? true,
  });
}

export function useVisit(id: string) {
  const hospitalId = useHospitalStore((s) => s.current?.id);
  return useQuery({
    queryKey: visitKeys.detail(hospitalId, id),
    queryFn: () => visitsApi.get(id),
    enabled: Boolean(id),
  });
}

export function useCreateVisit() {
  const queryClient = useQueryClient();
  const hospitalId = useHospitalStore((s) => s.current?.id);
  return useMutation({
    mutationFn: (payload: VisitCreatePayload) => visitsApi.create(payload),
    onSuccess: (visit) => {
      queryClient.invalidateQueries({ queryKey: visitKeys.lists(hospitalId) });
      queryClient.invalidateQueries({ queryKey: appointmentKeys.all(hospitalId) });
      queryClient.setQueryData(visitKeys.detail(hospitalId, visit.id), visit);
    },
  });
}

export function useUpdateVisit() {
  const queryClient = useQueryClient();
  const hospitalId = useHospitalStore((s) => s.current?.id);
  return useMutation({
    mutationFn: ({ id, payload }: { id: string; payload: Partial<VisitCreatePayload> }) =>
      visitsApi.update(id, payload),
    onSuccess: (visit) => {
      queryClient.setQueriesData<Paginated<Visit>>(
        { queryKey: visitKeys.lists(hospitalId) },
        (page) => updateVisitInPage(page, visit),
      );
      queryClient.setQueryData(visitKeys.detail(hospitalId, visit.id), visit);
    },
    onSettled: () => {
      queryClient.invalidateQueries({ queryKey: visitKeys.all(hospitalId) });
    },
  });
}

export function useAssignVisitProvider() {
  const queryClient = useQueryClient();
  const hospitalId = useHospitalStore((s) => s.current?.id);
  return useMutation({
    mutationFn: ({ id, doctorId, nurseId }: { id: string; doctorId: string; nurseId?: string }) =>
      visitsApi.assignProvider(id, { doctorId, nurseId }),
    onSuccess: (visit) => {
      queryClient.setQueriesData<Paginated<Visit>>(
        { queryKey: visitKeys.lists(hospitalId) },
        (page) => updateVisitInPage(page, visit),
      );
      queryClient.setQueryData(visitKeys.detail(hospitalId, visit.id), visit);
    },
    onSettled: () => {
      queryClient.invalidateQueries({ queryKey: visitKeys.all(hospitalId) });
    },
  });
}

export function useTakeVisit() {
  const queryClient = useQueryClient();
  const hospitalId = useHospitalStore((s) => s.current?.id);
  return useMutation({
    mutationFn: (id: string) => visitsApi.take(id),
    onSuccess: (visit) => {
      queryClient.setQueriesData<Paginated<Visit>>(
        { queryKey: visitKeys.lists(hospitalId) },
        (page) => updateVisitInPage(page, visit),
      );
      queryClient.setQueryData(visitKeys.detail(hospitalId, visit.id), visit);
    },
    onSettled: () => {
      queryClient.invalidateQueries({ queryKey: visitKeys.all(hospitalId) });
    },
  });
}
