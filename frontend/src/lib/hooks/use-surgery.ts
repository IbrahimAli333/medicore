"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { surgeryApi, type ORRoomListParams, type SurgicalCaseListParams } from "@/lib/api/surgery";
import { useHospitalStore } from "@/store/hospital-store";
import { type ID, type Paginated } from "@/types/common";
import {
  type ORRoomStatus,
  type AnesthesiaEventPayload,
  type PACUDischargePayload,
  type PACUStatusPayload,
  type PACUTransferPayload,
  type SurgerySchedulePayload,
  type SurgicalComplicationPayload,
  type SurgicalCase,
  type SurgicalCaseEndPayload,
  type SurgicalCasePayload,
  type SurgicalChecklistPayload,
  type SurgicalSupplyUsagePayload,
} from "@/types/surgery";

export const surgeryKeys = {
  all: (hospitalId?: string | null) => ["surgery", hospitalId ?? "global"] as const,
  dashboard: (hospitalId?: string | null, params?: { departmentId?: ID }) =>
    [...surgeryKeys.all(hospitalId), "dashboard", params ?? {}] as const,
  options: (hospitalId?: string | null) => [...surgeryKeys.all(hospitalId), "options"] as const,
  cases: (hospitalId?: string | null) => [...surgeryKeys.all(hospitalId), "cases"] as const,
  caseList: (hospitalId: string | null | undefined, params?: SurgicalCaseListParams) =>
    [...surgeryKeys.cases(hospitalId), params ?? {}] as const,
  calendar: (hospitalId: string | null | undefined, params?: { startAt?: string; endAt?: string; departmentId?: ID; roomId?: ID }) =>
    [...surgeryKeys.all(hospitalId), "calendar", params ?? {}] as const,
  rooms: (hospitalId?: string | null) => [...surgeryKeys.all(hospitalId), "rooms"] as const,
  roomList: (hospitalId: string | null | undefined, params?: ORRoomListParams) =>
    [...surgeryKeys.rooms(hospitalId), params ?? {}] as const,
};

export function useSurgeryOptions() {
  const hospitalId = useHospitalStore((s) => s.current?.id);
  return useQuery({
    queryKey: surgeryKeys.options(hospitalId),
    queryFn: surgeryApi.options,
  });
}

function updateCaseInPage(page: Paginated<SurgicalCase> | undefined, surgicalCase: SurgicalCase) {
  if (!page) return page;
  return { ...page, data: page.data.map((item) => (item.id === surgicalCase.id ? surgicalCase : item)) };
}

function useSurgeryInvalidation() {
  const queryClient = useQueryClient();
  const hospitalId = useHospitalStore((s) => s.current?.id);
  return {
    hospitalId,
    queryClient,
    invalidateSurgery: () => queryClient.invalidateQueries({ queryKey: surgeryKeys.all(hospitalId) }),
    storeCase: (surgicalCase: SurgicalCase) => {
      queryClient.setQueriesData<Paginated<SurgicalCase>>(
        { queryKey: surgeryKeys.cases(hospitalId) },
        (page) => updateCaseInPage(page, surgicalCase),
      );
      queryClient.invalidateQueries({ queryKey: surgeryKeys.all(hospitalId) });
    },
  };
}

export function useSurgeryDashboard(params?: { departmentId?: ID }) {
  const hospitalId = useHospitalStore((s) => s.current?.id);
  return useQuery({
    queryKey: surgeryKeys.dashboard(hospitalId, params),
    queryFn: () => surgeryApi.dashboard(params),
    refetchInterval: 20_000,
  });
}

export function useSurgicalCases(params?: SurgicalCaseListParams) {
  const hospitalId = useHospitalStore((s) => s.current?.id);
  return useQuery({
    queryKey: surgeryKeys.caseList(hospitalId, params),
    queryFn: () => surgeryApi.listCases(params),
    refetchInterval: 20_000,
  });
}

export function useSurgeryCalendar(params?: { startAt?: string; endAt?: string; departmentId?: ID; roomId?: ID }) {
  const hospitalId = useHospitalStore((s) => s.current?.id);
  return useQuery({
    queryKey: surgeryKeys.calendar(hospitalId, params),
    queryFn: () => surgeryApi.calendar(params),
    refetchInterval: 30_000,
  });
}

export function useORRooms(params?: ORRoomListParams) {
  const hospitalId = useHospitalStore((s) => s.current?.id);
  return useQuery({
    queryKey: surgeryKeys.roomList(hospitalId, params),
    queryFn: () => surgeryApi.listRooms(params),
    refetchInterval: 30_000,
  });
}

export function useCreateSurgicalCase() {
  const { storeCase } = useSurgeryInvalidation();
  return useMutation({
    mutationFn: (payload: SurgicalCasePayload) => surgeryApi.createCase(payload),
    onSuccess: storeCase,
  });
}

export function useScheduleSurgicalCase() {
  const { storeCase } = useSurgeryInvalidation();
  return useMutation({
    mutationFn: ({ id, payload }: { id: ID; payload: SurgerySchedulePayload }) => surgeryApi.scheduleCase(id, payload),
    onSuccess: storeCase,
  });
}

export function useUpdateSurgicalChecklist() {
  const { storeCase } = useSurgeryInvalidation();
  return useMutation({
    mutationFn: ({ id, payload }: { id: ID; payload: SurgicalChecklistPayload }) => surgeryApi.updateChecklist(id, payload),
    onSuccess: storeCase,
  });
}

export function useStartSurgicalCase() {
  const { storeCase } = useSurgeryInvalidation();
  return useMutation({
    mutationFn: (id: ID) => surgeryApi.startCase(id),
    onSuccess: storeCase,
  });
}

export function useEndSurgicalCase() {
  const { storeCase } = useSurgeryInvalidation();
  return useMutation({
    mutationFn: ({ id, payload }: { id: ID; payload: SurgicalCaseEndPayload }) => surgeryApi.endCase(id, payload),
    onSuccess: storeCase,
  });
}

export function useCancelSurgicalCase() {
  const { storeCase } = useSurgeryInvalidation();
  return useMutation({
    mutationFn: ({ id, reason }: { id: ID; reason: string }) => surgeryApi.cancelCase(id, reason),
    onSuccess: storeCase,
  });
}

export function useTransferSurgicalCaseToPacu() {
  const { storeCase } = useSurgeryInvalidation();
  return useMutation({
    mutationFn: ({ id, payload }: { id: ID; payload: PACUTransferPayload }) => surgeryApi.transferToPacu(id, payload),
    onSuccess: storeCase,
  });
}

export function useUpdatePacuStatus() {
  const { storeCase } = useSurgeryInvalidation();
  return useMutation({
    mutationFn: ({ id, payload }: { id: ID; payload: PACUStatusPayload }) => surgeryApi.updatePacuStatus(id, payload),
    onSuccess: storeCase,
  });
}

export function useDischargeFromPacu() {
  const { storeCase } = useSurgeryInvalidation();
  return useMutation({
    mutationFn: ({ id, payload }: { id: ID; payload: PACUDischargePayload }) => surgeryApi.dischargeFromPacu(id, payload),
    onSuccess: storeCase,
  });
}

export function useConsumeSurgicalSupply() {
  const { invalidateSurgery } = useSurgeryInvalidation();
  return useMutation({
    mutationFn: ({ id, payload }: { id: ID; payload: SurgicalSupplyUsagePayload }) => surgeryApi.consumeSupply(id, payload),
    onSuccess: invalidateSurgery,
  });
}

export function useRecordAnesthesiaEvent() {
  const { invalidateSurgery } = useSurgeryInvalidation();
  return useMutation({
    mutationFn: ({ id, payload }: { id: ID; payload: AnesthesiaEventPayload }) => surgeryApi.recordAnesthesiaEvent(id, payload),
    onSuccess: invalidateSurgery,
  });
}

export function useRecordSurgicalComplication() {
  const { invalidateSurgery } = useSurgeryInvalidation();
  return useMutation({
    mutationFn: ({ id, payload }: { id: ID; payload: SurgicalComplicationPayload }) => surgeryApi.recordComplication(id, payload),
    onSuccess: invalidateSurgery,
  });
}

export function useUpdateORRoomStatus() {
  const { invalidateSurgery } = useSurgeryInvalidation();
  return useMutation({
    mutationFn: ({ id, status }: { id: ID; status: ORRoomStatus }) => surgeryApi.updateRoomStatus(id, status),
    onSuccess: invalidateSurgery,
  });
}
