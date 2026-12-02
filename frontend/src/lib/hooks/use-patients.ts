"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { patientsApi, type PatientListParams, type PatientUpdatePayload } from "@/lib/api/patients";
import { useHospitalStore } from "@/store/hospital-store";
import { type Paginated } from "@/types/common";
import { type Patient, type PatientCreatePayload } from "@/types/patient";

export const patientKeys = {
  all: (hospitalId?: string | null) => ["patients", hospitalId ?? "global"] as const,
  lists: (hospitalId?: string | null) => [...patientKeys.all(hospitalId), "list"] as const,
  list: (hospitalId: string | null | undefined, params?: PatientListParams) =>
    [...patientKeys.lists(hospitalId), params ?? {}] as const,
  detail: (hospitalId: string | null | undefined, id: string) =>
    [...patientKeys.all(hospitalId), "detail", id] as const,
};

function updatePatientInPage(page: Paginated<Patient> | undefined, patient: Patient) {
  if (!page) return page;
  return {
    ...page,
    data: page.data.map((item) => (item.id === patient.id ? patient : item)),
  };
}

export function usePatients(params?: PatientListParams, options?: { enabled?: boolean }) {
  const hospitalId = useHospitalStore((s) => s.current?.id);
  return useQuery({
    queryKey: patientKeys.list(hospitalId, params),
    queryFn: () => patientsApi.list(params),
    enabled: options?.enabled ?? true,
  });
}

export function usePatient(id: string) {
  const hospitalId = useHospitalStore((s) => s.current?.id);
  return useQuery({
    queryKey: patientKeys.detail(hospitalId, id),
    queryFn: () => patientsApi.get(id),
    enabled: Boolean(id),
  });
}

export function useCreatePatient() {
  const queryClient = useQueryClient();
  const hospitalId = useHospitalStore((s) => s.current?.id);
  return useMutation({
    mutationFn: (payload: PatientCreatePayload) => patientsApi.create(payload),
    onSuccess: (patient) => {
      queryClient.invalidateQueries({ queryKey: patientKeys.lists(hospitalId) });
      queryClient.setQueryData(patientKeys.detail(hospitalId, patient.id), patient);
    },
  });
}

export function useUpdatePatient() {
  const queryClient = useQueryClient();
  const hospitalId = useHospitalStore((s) => s.current?.id);
  return useMutation({
    mutationFn: ({ id, payload }: { id: string; payload: PatientUpdatePayload }) =>
      patientsApi.update(id, payload),
    onSuccess: (patient) => {
      queryClient.setQueriesData<Paginated<Patient>>(
        { queryKey: patientKeys.lists(hospitalId) },
        (page) => updatePatientInPage(page, patient),
      );
      queryClient.setQueryData(patientKeys.detail(hospitalId, patient.id), patient);
    },
    onSettled: () => {
      queryClient.invalidateQueries({ queryKey: patientKeys.all(hospitalId) });
    },
  });
}

function usePatientLifecycleMutation(mutationFn: (id: string) => Promise<Patient>) {
  const queryClient = useQueryClient();
  const hospitalId = useHospitalStore((s) => s.current?.id);
  return useMutation({
    mutationFn,
    onSuccess: (patient) => {
      queryClient.setQueryData(patientKeys.detail(hospitalId, patient.id), patient);
      queryClient.invalidateQueries({ queryKey: patientKeys.all(hospitalId) });
    },
  });
}

export function useArchivePatient() {
  return usePatientLifecycleMutation((id) => patientsApi.archive(id));
}

export function useReactivatePatient() {
  return usePatientLifecycleMutation((id) => patientsApi.reactivate(id));
}

export function useDeletePatient() {
  const queryClient = useQueryClient();
  const hospitalId = useHospitalStore((s) => s.current?.id);
  return useMutation({
    mutationFn: (id: string) => patientsApi.remove(id),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: patientKeys.all(hospitalId) });
    },
  });
}
