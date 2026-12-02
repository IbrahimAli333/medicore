import { type ID, type ListParams, type Paginated } from "@/types/common";
import { type ClinicalNote, type ClinicalNoteType } from "@/types/clinical";
import { type AcuityLevel, type Visit, type VisitNote, type VisitStatus, type VisitType, type Vitals } from "@/types/visit";
import { type AppointmentType } from "@/types/appointment";
import { visitWaitMinutes } from "@/lib/utils/visit-wait";

import { translateStatic } from "@/i18n/static";

import { apiGet, apiPatch, apiPost } from "./client";
import { clinicalApi } from "./clinical";
import { endpoints } from "./endpoints";
import { type components } from "./generated";

export interface VisitListParams extends ListParams {
  status?: VisitStatus | VisitStatus[];
  departmentId?: ID;
  doctorId?: ID;
  serviceType?: AppointmentType;
  patientId?: ID;
  active?: boolean;
}

export interface VisitCreatePayload {
  patientId: ID;
  appointmentId?: ID;
  doctorId?: ID;
  assignedNurseId?: ID;
  departmentId?: ID;
  type: VisitType;
  serviceType?: AppointmentType;
  reason: string;
  status?: VisitStatus;
  acuity?: AcuityLevel;
  latestVitals?: Partial<Vitals>;
  admittedAt?: string;
  dischargedAt?: string;
  notes?: string;
}

type VisitDto = components["schemas"]["VisitRead"];
type VisitPayloadDto = components["schemas"]["VisitCreate"] | components["schemas"]["VisitUpdate"];

const SERVICE_TYPES: AppointmentType[] = [
  "consultation",
  "follow_up",
  "procedure",
  "lab",
  "imaging",
  "telehealth",
];

const VISIT_NOTE_TYPE: Record<VisitNote["kind"], ClinicalNoteType> = {
  triage: "nurse_note",
  soap: "doctor_note",
  nurse: "nurse_note",
  discharge: "discharge_summary",
  addendum: "progress",
};

const VISIT_NOTE_TITLE: Record<VisitNote["kind"], string> = {
  triage: "Triage note",
  soap: "Visit note",
  nurse: "Nursing note",
  discharge: "Discharge note",
  addendum: "Visit addendum",
};

interface VisitNotesMetadata {
  serviceType?: AppointmentType;
  notes?: string;
}

function normalizeStatus(value: string): VisitStatus {
  if (
    value === "scheduled" ||
    value === "checked_in" ||
    value === "triaged" ||
    value === "with_provider" ||
    value === "ready_for_discharge" ||
    value === "completed" ||
    value === "left_without_being_seen" ||
    value === "cancelled"
  ) {
    return value;
  }
  if (value === "active") return "with_provider";
  return "scheduled";
}

function normalizeType(value: string): VisitType {
  if (value === "outpatient" || value === "inpatient" || value === "emergency" || value === "telehealth") return value;
  return "outpatient";
}

function isServiceType(value: unknown): value is AppointmentType {
  return typeof value === "string" && SERVICE_TYPES.includes(value as AppointmentType);
}

function serviceType(value: unknown, fallback: AppointmentType = "consultation"): AppointmentType {
  return isServiceType(value) ? value : fallback;
}

function parseVisitNotes(raw?: string | null): VisitNotesMetadata {
  if (!raw) return {};
  try {
    const parsed = JSON.parse(raw) as unknown;
    if (!parsed || typeof parsed !== "object" || Array.isArray(parsed)) {
      return { notes: raw };
    }
    const metadata = parsed as Record<string, unknown>;
    return {
      serviceType: isServiceType(metadata.serviceType) ? metadata.serviceType : undefined,
      notes: typeof metadata.notes === "string" ? metadata.notes : undefined,
    };
  } catch {
    return { notes: raw };
  }
}

function encodeVisitNotes(payload: Pick<VisitCreatePayload, "serviceType" | "notes">): string | null {
  return payload.notes ?? null;
}

function hasVitals(vitals?: Partial<Vitals>): vitals is Partial<Vitals> {
  return Boolean(
    vitals &&
      (
        vitals.temperatureC != null ||
        vitals.heartRate != null ||
        vitals.systolic != null ||
        vitals.diastolic != null ||
        vitals.spo2 != null ||
        vitals.respiratoryRate != null ||
        vitals.painScore != null
      ),
  );
}

function latestVitals(dto: VisitDto): Vitals | undefined {
  if (
    dto.vitals_captured_at == null &&
    dto.temperature_c == null &&
    dto.heart_rate == null &&
    dto.systolic_bp == null &&
    dto.diastolic_bp == null &&
    dto.spo2 == null &&
    dto.respiratory_rate == null &&
    dto.pain_score == null
  ) {
    return undefined;
  }
  return {
    capturedAt: dto.vitals_captured_at ?? dto.updated_at,
    temperatureC: dto.temperature_c ?? undefined,
    heartRate: dto.heart_rate ?? undefined,
    systolic: dto.systolic_bp ?? undefined,
    diastolic: dto.diastolic_bp ?? undefined,
    spo2: dto.spo2 ?? undefined,
    respiratoryRate: dto.respiratory_rate ?? undefined,
    painScore: dto.pain_score ?? undefined,
  };
}

function patientName(dto: VisitDto): string {
  const patient = dto.patient;
  if (!patient) return "Unknown patient";
  return [patient.first_name, patient.middle_name, patient.last_name].filter(Boolean).join(" ");
}

export function toVisit(dto: VisitDto): Visit {
  const notes = parseVisitNotes(dto.notes);
  const visit: Visit = {
    id: dto.id,
    encounterNumber: `ENC-${dto.created_at.slice(0, 10).replaceAll("-", "")}-${dto.id.slice(0, 8)}`,
    patientId: dto.patient_id,
    patientName: patientName(dto),
    patientMrn: dto.patient?.medical_record_number ?? "—",
    patientDob: dto.patient?.date_of_birth ?? undefined,
    patientSex: dto.patient?.gender === "male" || dto.patient?.gender === "female" || dto.patient?.gender === "other" || dto.patient?.gender === "unknown"
      ? dto.patient.gender
      : undefined,
    type: normalizeType(dto.visit_type),
    serviceType: serviceType(dto.service_type, notes.serviceType),
    status: normalizeStatus(dto.status),
    acuity: dto.acuity != null ? (dto.acuity as AcuityLevel) : undefined,
    chiefComplaint: dto.reason_for_visit,
    departmentId: dto.department_id ?? "",
    departmentName: dto.department?.name ?? translateStatic("common.unassigned"),
    doctorId: dto.attending_doctor_id ?? undefined,
    doctorName: dto.attending_doctor?.full_name ?? translateStatic("common.unassigned"),
    assignedNurseId: dto.assigned_nurse_id ?? undefined,
    assignedNurseName: dto.assigned_nurse?.full_name ?? undefined,
    appointmentId: dto.appointment_id ?? undefined,
    arrivedAt: dto.admitted_at ?? dto.created_at,
    triagedAt: dto.triaged_at ?? undefined,
    seenAt: dto.seen_at ?? (normalizeStatus(dto.status) === "with_provider" ? dto.updated_at : undefined),
    dischargedAt: dto.discharged_at ?? undefined,
    latestVitals: latestVitals(dto),
    notes: notes.notes ?? dto.notes ?? undefined,
  };
  return {
    ...visit,
    estimatedWaitMinutes: visitWaitMinutes(visit) ?? undefined,
  };
}

function toVisitPayload(payload: VisitCreatePayload): VisitPayloadDto {
  const vitals = payload.latestVitals;
  return {
    patient_id: payload.patientId,
    appointment_id: payload.appointmentId ?? null,
    attending_doctor_id: payload.doctorId ?? null,
    assigned_nurse_id: payload.assignedNurseId ?? null,
    department_id: payload.departmentId || null,
    visit_type: payload.type,
    service_type: payload.serviceType ?? "consultation",
    reason_for_visit: payload.reason,
    status: payload.status ?? "checked_in",
    acuity: payload.acuity ?? null,
    admitted_at: payload.admittedAt ?? new Date().toISOString(),
    discharged_at: payload.dischargedAt ?? null,
    vitals_captured_at: hasVitals(vitals) ? vitals.capturedAt ?? new Date().toISOString() : null,
    temperature_c: vitals?.temperatureC ?? null,
    heart_rate: vitals?.heartRate ?? null,
    systolic_bp: vitals?.systolic ?? null,
    diastolic_bp: vitals?.diastolic ?? null,
    spo2: vitals?.spo2 ?? null,
    respiratory_rate: vitals?.respiratoryRate ?? null,
    pain_score: vitals?.painScore ?? null,
    notes: encodeVisitNotes(payload),
  };
}

function appendBackendParam(backendParams: URLSearchParams, key: string, value: unknown) {
  if (value === undefined || value === null || value === "") return;
  backendParams.append(key, String(value));
}

function pageToBackendParams(params?: VisitListParams) {
  const page = params?.page ?? 1;
  const pageSize = params?.pageSize ?? 25;
  const backendParams = new URLSearchParams();
  const statuses = Array.isArray(params?.status)
    ? params.status
    : params?.status
      ? [params.status]
      : [];

  appendBackendParam(backendParams, "q", params?.search || params?.q || undefined);
  appendBackendParam(backendParams, "skip", (page - 1) * pageSize);
  appendBackendParam(backendParams, "limit", pageSize);
  statuses.forEach((status) => appendBackendParam(backendParams, "status", status));
  appendBackendParam(backendParams, "department_id", params?.departmentId);
  appendBackendParam(backendParams, "attending_doctor_id", params?.doctorId);
  appendBackendParam(backendParams, "service_type", params?.serviceType);
  appendBackendParam(backendParams, "patient_id", params?.patientId);

  return backendParams;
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

function toVisitNote(note: ClinicalNote): VisitNote {
  const kind: VisitNote["kind"] =
    note.noteType === "nurse_note"
      ? "nurse"
      : note.noteType === "discharge_summary"
        ? "discharge"
        : "soap";
  return {
    id: note.id,
    visitId: note.visitId ?? "",
    authorId: note.authorId,
    authorName: note.author?.fullName ?? translateStatic("common.unknownClinician"),
    authorRole: note.author?.role ?? "staff",
    at: note.createdAt,
    body: note.body ?? note.subjective ?? note.objective ?? note.assessment ?? note.plan ?? "",
    kind,
  };
}

export const visitsApi = {
  list: async (params?: VisitListParams) => {
    const data = await apiGet<VisitDto[]>(endpoints.visits.list, {
      params: pageToBackendParams(params),
    });
    const visits = data.map(toVisit);
    const filtered = Array.isArray(params?.status)
      ? visits.filter((visit) => params.status!.includes(visit.status))
      : visits;
    return toPaginated(filtered, params);
  },

  get: async (id: string | number) => toVisit(await apiGet<VisitDto>(endpoints.visits.get(id))),

  create: (payload: VisitCreatePayload) =>
    apiPost<VisitDto, VisitPayloadDto>(endpoints.visits.create, toVisitPayload(payload)).then(toVisit),

  update: (id: string | number, payload: Partial<VisitCreatePayload> & { status?: VisitStatus }) => {
    const body: VisitPayloadDto = {};
    if (payload.appointmentId !== undefined) body.appointment_id = payload.appointmentId ?? null;
    if (payload.doctorId !== undefined) body.attending_doctor_id = payload.doctorId ?? null;
    if (payload.assignedNurseId !== undefined) body.assigned_nurse_id = payload.assignedNurseId ?? null;
    if (payload.departmentId !== undefined) body.department_id = payload.departmentId || null;
    if (payload.type) body.visit_type = payload.type;
    if (payload.serviceType) body.service_type = payload.serviceType;
    if (payload.reason) body.reason_for_visit = payload.reason;
    if (payload.status) body.status = payload.status;
    if (payload.acuity !== undefined) body.acuity = payload.acuity ?? null;
    if (payload.admittedAt !== undefined) body.admitted_at = payload.admittedAt ?? null;
    if (payload.dischargedAt !== undefined) body.discharged_at = payload.dischargedAt ?? null;
    if (payload.latestVitals !== undefined) {
      const vitals = payload.latestVitals;
      body.vitals_captured_at = hasVitals(vitals) ? vitals.capturedAt ?? new Date().toISOString() : null;
      body.temperature_c = vitals.temperatureC ?? null;
      body.heart_rate = vitals.heartRate ?? null;
      body.systolic_bp = vitals.systolic ?? null;
      body.diastolic_bp = vitals.diastolic ?? null;
      body.spo2 = vitals.spo2 ?? null;
      body.respiratory_rate = vitals.respiratoryRate ?? null;
      body.pain_score = vitals.painScore ?? null;
    }
    if (payload.notes !== undefined) {
      body.notes = encodeVisitNotes(payload);
    }
    return apiPatch<VisitDto, VisitPayloadDto>(endpoints.visits.update(id), body).then(toVisit);
  },

  assignProvider: (
    id: string | number,
    payload: { doctorId: ID; nurseId?: ID },
  ) =>
    apiPost<VisitDto, { attending_doctor_id: ID; assigned_nurse_id?: ID | null }>(
      endpoints.visits.assignProvider(id),
      {
        attending_doctor_id: payload.doctorId,
        assigned_nurse_id: payload.nurseId ?? null,
      },
    ).then(toVisit),

  take: (id: string | number) =>
    apiPost<VisitDto, Record<string, never>>(endpoints.visits.take(id), {}).then(toVisit),

  transition: (id: string | number, status: VisitStatus, reason?: string) =>
    visitsApi.update(id, {
      status,
      notes: reason,
      dischargedAt: status === "completed" ? new Date().toISOString() : undefined,
    }),

  listNotes: async (id: string | number): Promise<VisitNote[]> => {
    const notes = await clinicalApi.listNotes({ visitId: String(id), pageSize: 100 });
    return notes.map(toVisitNote);
  },

  addNote: async (
    id: string | number,
    payload: Pick<VisitNote, "body" | "kind">,
  ): Promise<VisitNote> => {
    const visit = await visitsApi.get(id);
    const note = await clinicalApi.createNote({
      patientId: visit.patientId,
      visitId: visit.id,
      noteType: VISIT_NOTE_TYPE[payload.kind],
      title: VISIT_NOTE_TITLE[payload.kind],
      body: payload.body,
    });
    return toVisitNote(note);
  },
};
