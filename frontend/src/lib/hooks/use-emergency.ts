"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { emergencyApi, type EDEncounterListParams, type EDRoomListParams } from "@/lib/api/emergency";
import { useHospitalStore } from "@/store/hospital-store";
import { type ID, type Paginated } from "@/types/common";
import {
  type EDDispositionPayload,
  type EDEncounter,
  type EDEncounterPayload,
  type EDProviderPayload,
  type EDRoomAssignmentPayload,
  type EDTriagePayload,
} from "@/types/emergency";

export const emergencyKeys = {
  all: (hospitalId?: string | null) => ["emergency", hospitalId ?? "global"] as const,
  dashboard: (hospitalId?: string | null, params?: { departmentId?: ID }) =>
    [...emergencyKeys.all(hospitalId), "dashboard", params ?? {}] as const,
  encounters: (hospitalId?: string | null) => [...emergencyKeys.all(hospitalId), "encounters"] as const,
  encounterList: (hospitalId: string | null | undefined, params?: EDEncounterListParams) =>
    [...emergencyKeys.encounters(hospitalId), params ?? {}] as const,
  rooms: (hospitalId?: string | null) => [...emergencyKeys.all(hospitalId), "rooms"] as const,
  roomList: (hospitalId: string | null | undefined, params?: EDRoomListParams) =>
    [...emergencyKeys.rooms(hospitalId), params ?? {}] as const,
  acuity: (hospitalId?: string | null) => [...emergencyKeys.all(hospitalId), "acuity"] as const,
  staffOptions: (hospitalId: string | null | undefined, params?: { departmentId?: ID }) =>
    [...emergencyKeys.all(hospitalId), "staff-options", params ?? {}] as const,
  escalations: (hospitalId?: string | null) => [...emergencyKeys.all(hospitalId), "escalations"] as const,
};

function updateEncounterInPage(page: Paginated<EDEncounter> | undefined, encounter: EDEncounter) {
  if (!page) return page;
  return { ...page, data: page.data.map((item) => (item.id === encounter.id ? encounter : item)) };
}

function useEmergencyInvalidation() {
  const queryClient = useQueryClient();
  const hospitalId = useHospitalStore((s) => s.current?.id);
  return {
    hospitalId,
    queryClient,
    invalidateEmergency: () => queryClient.invalidateQueries({ queryKey: emergencyKeys.all(hospitalId) }),
    storeEncounter: (encounter: EDEncounter) => {
      queryClient.setQueriesData<Paginated<EDEncounter>>(
        { queryKey: emergencyKeys.encounters(hospitalId) },
        (page) => updateEncounterInPage(page, encounter),
      );
      queryClient.invalidateQueries({ queryKey: emergencyKeys.all(hospitalId) });
    },
  };
}

export function useEmergencyDashboard(params?: { departmentId?: ID }) {
  const hospitalId = useHospitalStore((s) => s.current?.id);
  return useQuery({
    queryKey: emergencyKeys.dashboard(hospitalId, params),
    queryFn: () => emergencyApi.dashboard(params),
    refetchInterval: 15_000,
  });
}

export function useEDEncounters(params?: EDEncounterListParams) {
  const hospitalId = useHospitalStore((s) => s.current?.id);
  return useQuery({
    queryKey: emergencyKeys.encounterList(hospitalId, params),
    queryFn: () => emergencyApi.listEncounters(params),
    refetchInterval: 15_000,
  });
}

export function useEDRooms(params?: EDRoomListParams) {
  const hospitalId = useHospitalStore((s) => s.current?.id);
  return useQuery({
    queryKey: emergencyKeys.roomList(hospitalId, params),
    queryFn: () => emergencyApi.listRooms(params),
    refetchInterval: 30_000,
  });
}

export function useEDAcuityLevels() {
  const hospitalId = useHospitalStore((s) => s.current?.id);
  return useQuery({
    queryKey: emergencyKeys.acuity(hospitalId),
    queryFn: emergencyApi.acuityLevels,
  });
}

export function useEDStaffOptions(params?: { departmentId?: ID }) {
  const hospitalId = useHospitalStore((s) => s.current?.id);
  return useQuery({
    queryKey: emergencyKeys.staffOptions(hospitalId, params),
    queryFn: () => emergencyApi.staffOptions(params),
  });
}

export function useEDEscalations() {
  const hospitalId = useHospitalStore((s) => s.current?.id);
  return useQuery({
    queryKey: emergencyKeys.escalations(hospitalId),
    queryFn: emergencyApi.escalations,
    refetchInterval: 15_000,
  });
}

export function useCreateEDEncounter() {
  const { storeEncounter } = useEmergencyInvalidation();
  return useMutation({
    mutationFn: (payload: EDEncounterPayload) => emergencyApi.createEncounter(payload),
    onSuccess: storeEncounter,
  });
}

export function useTriageEDEncounter() {
  const { storeEncounter } = useEmergencyInvalidation();
  return useMutation({
    mutationFn: ({ id, payload }: { id: ID; payload: EDTriagePayload }) => emergencyApi.triage(id, payload),
    onSuccess: storeEncounter,
  });
}

export function useAssignEDProvider() {
  const { storeEncounter } = useEmergencyInvalidation();
  return useMutation({
    mutationFn: ({ id, payload }: { id: ID; payload: EDProviderPayload }) => emergencyApi.assignProvider(id, payload),
    onSuccess: storeEncounter,
  });
}

export function useAssignEDRoom() {
  const { storeEncounter } = useEmergencyInvalidation();
  return useMutation({
    mutationFn: ({ id, payload }: { id: ID; payload: EDRoomAssignmentPayload }) => emergencyApi.assignRoom(id, payload),
    onSuccess: storeEncounter,
  });
}

export function useSetEDDisposition() {
  const { storeEncounter } = useEmergencyInvalidation();
  return useMutation({
    mutationFn: ({ id, payload }: { id: ID; payload: EDDispositionPayload }) => emergencyApi.disposition(id, payload),
    onSuccess: storeEncounter,
  });
}

export function useRunEDEscalations() {
  const { invalidateEmergency } = useEmergencyInvalidation();
  return useMutation({
    mutationFn: emergencyApi.runEscalations,
    onSuccess: invalidateEmergency,
  });
}
