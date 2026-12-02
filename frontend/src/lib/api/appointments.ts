import { type ID, type ListParams, type Paginated } from "@/types/common";
import {
  type Appointment,
  type AppointmentCreatePayload,
  type AppointmentProvider,
  type AppointmentStatus,
  type AppointmentType,
  type TimeSlot,
} from "@/types/appointment";

import { translateStatic } from "@/i18n/static";

import { apiGet, apiPatch, apiPost } from "./client";
import { endpoints } from "./endpoints";
import { type components } from "./generated";

export interface AppointmentListParams extends ListParams {
  doctorId?: ID;
  departmentId?: ID;
  patientId?: ID;
  status?: AppointmentStatus;
  from?: string;
  to?: string;
}

export interface SlotQuery {
  doctorId: ID;
  departmentId?: ID;
  date: string;
  durationMinutes?: number;
}

type AppointmentDto = components["schemas"]["AppointmentRead"];
type AppointmentPayloadDto = components["schemas"]["AppointmentCreate"];
type AppointmentUpdateDto = components["schemas"]["AppointmentUpdate"];
type AppointmentProviderDto = components["schemas"]["AppointmentProviderRead"];
type AppointmentSlotDto = components["schemas"]["AppointmentSlotRead"];

interface AppointmentNotes {
  type?: AppointmentType;
  durationMinutes?: number;
  reason?: string;
}

function parseNotes(notes?: string | null): AppointmentNotes {
  if (!notes) return {};
  try {
    return JSON.parse(notes) as AppointmentNotes;
  } catch {
    return { reason: notes };
  }
}

function normalizeStatus(value: string): AppointmentStatus {
  if (
    value === "scheduled" ||
    value === "confirmed" ||
    value === "checked_in" ||
    value === "in_progress" ||
    value === "completed" ||
    value === "cancelled" ||
    value === "no_show"
  ) {
    return value;
  }
  return "scheduled";
}

function patientName(dto: AppointmentDto): string {
  const patient = dto.patient;
  if (!patient) return "Unknown patient";
  return [patient.first_name, patient.middle_name, patient.last_name].filter(Boolean).join(" ");
}

function splitName(fullName: string): { firstName: string; lastName: string } {
  const parts = fullName.trim().split(/\s+/);
  return {
    firstName: parts[0] ?? fullName,
    lastName: parts.slice(1).join(" "),
  };
}

export function toAppointment(dto: AppointmentDto): Appointment {
  const notes = parseNotes(dto.notes);
  return {
    id: dto.id,
    patientId: dto.patient_id,
    patientName: patientName(dto),
    patientMrn: dto.patient?.medical_record_number ?? "—",
    doctorId: dto.doctor_id,
    doctorName: dto.doctor?.full_name ?? translateStatic("common.unassignedClinician"),
    departmentId: dto.department_id ?? "",
    departmentName: dto.department?.name ?? translateStatic("common.unassigned"),
    type: notes.type ?? "consultation",
    startAt: dto.appointment_datetime,
    durationMinutes: notes.durationMinutes ?? 30,
    status: normalizeStatus(dto.status),
    reason: notes.reason,
  };
}

function toAppointmentProvider(dto: AppointmentProviderDto): AppointmentProvider {
  const { firstName, lastName } = splitName(dto.full_name);
  return {
    id: dto.id,
    fullName: dto.full_name,
    firstName,
    lastName,
    role: "doctor",
    title: dto.title ?? dto.specialization ?? undefined,
    departmentId: dto.department_id ?? undefined,
    departmentName: dto.department_name ?? undefined,
    specialties: dto.specialization ? [dto.specialization] : [],
    status: "active",
  };
}

function toTimeSlot(dto: AppointmentSlotDto): TimeSlot {
  return {
    start: dto.start,
    durationMinutes: dto.duration_minutes,
    available: dto.available,
    unavailableReason: dto.unavailable_reason === "booked" ||
      dto.unavailable_reason === "out_of_hours" ||
      dto.unavailable_reason === "blocked"
      ? dto.unavailable_reason
      : undefined,
  };
}

function toAppointmentPayload(payload: AppointmentCreatePayload): AppointmentPayloadDto {
  return {
    patient_id: payload.patientId,
    doctor_id: payload.doctorId,
    department_id: payload.departmentId || null,
    appointment_datetime: payload.startAt,
    care_setting: "ambulator",
    status: payload.status ?? "scheduled",
    notes: JSON.stringify({
      type: payload.type,
      durationMinutes: payload.durationMinutes,
      reason: payload.reason ?? "",
    } satisfies AppointmentNotes),
  };
}

function pageToBackendParams(params?: AppointmentListParams) {
  const page = params?.page ?? 1;
  const pageSize = params?.pageSize ?? 25;
  return {
    q: params?.search || params?.q || undefined,
    skip: (page - 1) * pageSize,
    limit: pageSize,
    doctor_id: params?.doctorId,
    department_id: params?.departmentId,
    patient_id: params?.patientId,
    status: params?.status,
    starts_at: params?.from,
    ends_at: params?.to,
  };
}

function providersToBackendParams(params?: Pick<AppointmentListParams, "page" | "pageSize" | "search" | "q" | "departmentId">) {
  const page = params?.page ?? 1;
  const pageSize = params?.pageSize ?? 100;
  return {
    q: params?.search || params?.q || undefined,
    skip: (page - 1) * pageSize,
    limit: pageSize,
    department_id: params?.departmentId,
  };
}

function toPaginated<T>(data: T[], params?: ListParams): Paginated<T> {
  const page = params?.page ?? 1;
  const pageSize = params?.pageSize ?? 25;
  const exactTotal = (page - 1) * pageSize + data.length;
  const totalIsEstimated = data.length === pageSize;
  return {
    data,
    page,
    pageSize,
    total: totalIsEstimated ? exactTotal + 1 : exactTotal,
    totalIsEstimated,
  };
}

export const appointmentsApi = {
  list: async (params?: AppointmentListParams) => {
    const data = await apiGet<AppointmentDto[]>(endpoints.appointments.list, {
      params: pageToBackendParams(params),
    });
    return toPaginated(data.map(toAppointment), params);
  },

  providers: async (
    params?: Pick<AppointmentListParams, "page" | "pageSize" | "search" | "q" | "departmentId">,
  ) => {
    const data = await apiGet<AppointmentProviderDto[]>(endpoints.appointments.providers, {
      params: providersToBackendParams(params),
    });
    return toPaginated(data.map(toAppointmentProvider), params);
  },

  get: async (id: string | number) =>
    toAppointment(await apiGet<AppointmentDto>(endpoints.appointments.get(id))),

  availableSlots: async (params: SlotQuery): Promise<TimeSlot[]> => {
    const data = await apiGet<AppointmentSlotDto[]>(endpoints.appointments.availableSlots, {
      params: {
        doctor_id: params.doctorId,
        department_id: params.departmentId,
        date: params.date,
        duration_minutes: params.durationMinutes,
        timezone_offset_minutes: new Date(`${params.date}T00:00:00`).getTimezoneOffset(),
      },
    });
    return data.map(toTimeSlot);
  },

  create: (payload: AppointmentCreatePayload) =>
    apiPost<AppointmentDto, AppointmentPayloadDto>(
      endpoints.appointments.create,
      toAppointmentPayload(payload),
    ).then(toAppointment),

  update: (id: string | number, payload: Partial<AppointmentCreatePayload>) => {
    const body: AppointmentUpdateDto = {};
    if (payload.doctorId) body.doctor_id = payload.doctorId;
    if (payload.departmentId !== undefined) body.department_id = payload.departmentId || null;
    if (payload.startAt) body.appointment_datetime = payload.startAt;
    if (payload.status) body.status = payload.status;
    if (payload.type || payload.durationMinutes || payload.reason !== undefined) {
      body.notes = JSON.stringify({
        type: payload.type,
        durationMinutes: payload.durationMinutes,
        reason: payload.reason ?? "",
      } satisfies AppointmentNotes);
    }
    return apiPatch<AppointmentDto, AppointmentUpdateDto>(
      endpoints.appointments.update(id),
      body,
    ).then(toAppointment);
  },

  cancel: (id: string | number, reason?: string) =>
    appointmentsApi.update(id, { status: "cancelled", reason }),
};
