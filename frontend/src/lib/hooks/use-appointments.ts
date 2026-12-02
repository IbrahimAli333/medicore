"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { appointmentsApi, type AppointmentListParams, type SlotQuery } from "@/lib/api/appointments";
import { useHospitalStore } from "@/store/hospital-store";
import { type Paginated } from "@/types/common";
import { type Appointment, type AppointmentCreatePayload, type AppointmentProvider } from "@/types/appointment";

export const appointmentKeys = {
  all: (hospitalId?: string | null) => ["appointments", hospitalId ?? "global"] as const,
  lists: (hospitalId?: string | null) => [...appointmentKeys.all(hospitalId), "list"] as const,
  list: (hospitalId: string | null | undefined, params?: AppointmentListParams) =>
    [...appointmentKeys.lists(hospitalId), params ?? {}] as const,
  providers: (
    hospitalId: string | null | undefined,
    params?: Pick<AppointmentListParams, "page" | "pageSize" | "search" | "q" | "departmentId">,
  ) => [...appointmentKeys.all(hospitalId), "providers", params ?? {}] as const,
  slots: (hospitalId: string | null | undefined, params?: SlotQuery) =>
    [...appointmentKeys.all(hospitalId), "slots", params ?? {}] as const,
  detail: (hospitalId: string | null | undefined, id: string) =>
    [...appointmentKeys.all(hospitalId), "detail", id] as const,
};

function updateAppointmentInPage(
  page: Paginated<Appointment> | undefined,
  appointment: Appointment,
) {
  if (!page) return page;
  return {
    ...page,
    data: page.data.map((item) => (item.id === appointment.id ? appointment : item)),
  };
}

export function useAppointments(params?: AppointmentListParams, options?: { enabled?: boolean }) {
  const hospitalId = useHospitalStore((s) => s.current?.id);
  return useQuery({
    queryKey: appointmentKeys.list(hospitalId, params),
    queryFn: () => appointmentsApi.list(params),
    enabled: options?.enabled ?? true,
  });
}

export function useAppointmentProviders(
  params?: Pick<AppointmentListParams, "page" | "pageSize" | "search" | "q" | "departmentId">,
  options?: { enabled?: boolean },
) {
  const hospitalId = useHospitalStore((s) => s.current?.id);
  return useQuery<Paginated<AppointmentProvider>>({
    queryKey: appointmentKeys.providers(hospitalId, params),
    queryFn: () => appointmentsApi.providers(params),
    enabled: options?.enabled ?? true,
  });
}

export function useAvailableAppointmentSlots(params?: SlotQuery, options?: { enabled?: boolean }) {
  const hospitalId = useHospitalStore((s) => s.current?.id);
  return useQuery({
    queryKey: appointmentKeys.slots(hospitalId, params),
    queryFn: () => appointmentsApi.availableSlots(params!),
    enabled: Boolean(params?.doctorId && params?.date) && (options?.enabled ?? true),
  });
}

export function useAppointment(id: string) {
  const hospitalId = useHospitalStore((s) => s.current?.id);
  return useQuery({
    queryKey: appointmentKeys.detail(hospitalId, id),
    queryFn: () => appointmentsApi.get(id),
    enabled: Boolean(id),
  });
}

export function useCreateAppointment() {
  const queryClient = useQueryClient();
  const hospitalId = useHospitalStore((s) => s.current?.id);
  return useMutation({
    mutationFn: (payload: AppointmentCreatePayload) => appointmentsApi.create(payload),
    onSuccess: (appointment) => {
      queryClient.invalidateQueries({ queryKey: appointmentKeys.lists(hospitalId) });
      queryClient.setQueryData(appointmentKeys.detail(hospitalId, appointment.id), appointment);
    },
  });
}

export function useUpdateAppointment() {
  const queryClient = useQueryClient();
  const hospitalId = useHospitalStore((s) => s.current?.id);
  return useMutation({
    mutationFn: ({ id, payload }: { id: string; payload: Partial<AppointmentCreatePayload> }) =>
      appointmentsApi.update(id, payload),
    onSuccess: (appointment) => {
      queryClient.setQueriesData<Paginated<Appointment>>(
        { queryKey: appointmentKeys.lists(hospitalId) },
        (page) => updateAppointmentInPage(page, appointment),
      );
      queryClient.setQueryData(appointmentKeys.detail(hospitalId, appointment.id), appointment);
    },
    onSettled: () => {
      queryClient.invalidateQueries({ queryKey: appointmentKeys.all(hospitalId) });
    },
  });
}
