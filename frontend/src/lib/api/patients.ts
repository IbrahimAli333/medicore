import { type ListParams, type Paginated } from "@/types/common";
import {
  type Address,
  type EmergencyContact,
  type Patient,
  type PatientCreatePayload,
  type Sex,
} from "@/types/patient";

import { apiDelete, apiGet, apiPatch, apiPost } from "./client";
import { endpoints } from "./endpoints";
import { type components } from "./generated";

export interface PatientListParams extends ListParams {
  status?: Patient["status"];
  sex?: Sex;
  insured?: "insured" | "self_pay";
  includeArchived?: boolean;
}

type PatientDto = components["schemas"]["PatientRead"];
type PatientPayloadDto = components["schemas"]["PatientCreate"];
type PatientUpdateDto = components["schemas"]["PatientUpdate"];
type PatientPageDto = components["schemas"]["Page_PatientRead_"];

const PATIENT_LIST_MAX_PAGE_SIZE = 200;

type NullableFields<T> = {
  [K in keyof T]?: T[K] | null;
};

export type PatientUpdatePayload = Omit<
  NullableFields<PatientCreatePayload>,
  "address" | "emergencyContact" | "allergies"
> & {
  address?: NullableFields<Address> | null;
  emergencyContact?: NullableFields<EmergencyContact> | null;
  allergies?: string[] | null;
};

function emptyToNull(value: string | null | undefined): string | null {
  const trimmed = value?.trim();
  return trimmed ? trimmed : null;
}

function emptyToNullIfDefined(value: string | null | undefined): string | null | undefined {
  return value === undefined ? undefined : emptyToNull(value);
}

function setIfDefined<T extends object, K extends keyof T>(
  target: T,
  key: K,
  value: T[K] | undefined,
) {
  if (value !== undefined) {
    target[key] = value;
  }
}

function normalizeSex(value?: string | null): Sex {
  if (value === "male" || value === "female" || value === "other" || value === "unknown") return value;
  return "unknown";
}

function normalizeStatus(value?: string | null): Patient["status"] {
  if (value === "inactive" || value === "deceased" || value === "merged") return value;
  return "active";
}

function splitLines(value?: string | null): string[] {
  return value?.split(",").map((item) => item.trim()).filter(Boolean) ?? [];
}

export function toPatient(dto: PatientDto): Patient {
  const hasAddress =
    dto.address_line1 || dto.address_line2 || dto.city || dto.state || dto.postal_code || dto.country;
  return {
    id: dto.id,
    mrn: dto.medical_record_number,
    firstName: dto.first_name,
    middleName: dto.middle_name ?? undefined,
    lastName: dto.last_name,
    dateOfBirth: dto.date_of_birth,
    sex: normalizeSex(dto.gender),
    identityNumber: dto.identity_number ?? undefined,
    organization: dto.organization ?? undefined,
    socialGuaranteeNumber: dto.social_guarantee_number ?? undefined,
    archiveNumber: dto.archive_number ?? undefined,
    fileNumber: dto.file_number ?? undefined,
    bloodGroup: dto.blood_group ?? undefined,
    workplace: dto.workplace ?? undefined,
    priorityReason: dto.priority_reason ?? undefined,
    preferredLanguage: dto.preferred_language ?? undefined,
    email: dto.email ?? undefined,
    phone: dto.phone ?? undefined,
    address: hasAddress
      ? {
          line1: dto.address_line1 ?? "",
          line2: dto.address_line2 ?? undefined,
          city: dto.city ?? "",
          state: dto.state ?? "",
          postalCode: dto.postal_code ?? "",
          country: dto.country ?? "",
        }
      : undefined,
    emergencyContact: dto.emergency_contact_name
      ? {
          name: dto.emergency_contact_name,
          relationship: dto.emergency_contact_relationship ?? "",
          phone: dto.emergency_contact_phone ?? "",
        }
      : undefined,
    primaryInsurance: dto.insurance_provider_name ?? undefined,
    primaryInsuranceId: dto.insurance_provider_id ?? undefined,
    insurancePolicyNumber: dto.insurance_policy_number ?? undefined,
    status: normalizeStatus(dto.status),
    registeredAt: dto.created_at,
    allergies: splitLines(dto.allergies),
    notes: dto.notes ?? undefined,
  };
}

export function toPatientPayload(values: PatientCreatePayload): PatientPayloadDto {
  const address = values.address;
  return {
    first_name: values.firstName,
    middle_name: emptyToNull(values.middleName),
    last_name: values.lastName,
    date_of_birth: values.dateOfBirth,
    gender: values.sex,
    identity_number: emptyToNull(values.identityNumber),
    organization: emptyToNull(values.organization),
    social_guarantee_number: emptyToNull(values.socialGuaranteeNumber),
    archive_number: emptyToNull(values.archiveNumber),
    file_number: emptyToNull(values.fileNumber),
    blood_group: emptyToNull(values.bloodGroup),
    workplace: emptyToNull(values.workplace),
    priority_reason: emptyToNull(values.priorityReason),
    preferred_language: emptyToNull(values.preferredLanguage),
    email: emptyToNull(values.email),
    phone: emptyToNull(values.phone),
    address: address
      ? [address.line1, address.line2, address.city, address.state, address.postalCode, address.country]
          .filter(Boolean)
          .join(", ")
      : null,
    address_line1: emptyToNull(address?.line1),
    address_line2: emptyToNull(address?.line2),
    city: emptyToNull(address?.city),
    state: emptyToNull(address?.state),
    postal_code: emptyToNull(address?.postalCode),
    country: emptyToNull(address?.country),
    emergency_contact_name: emptyToNull(values.emergencyContact?.name),
    emergency_contact_relationship: emptyToNull(values.emergencyContact?.relationship),
    emergency_contact_phone: emptyToNull(values.emergencyContact?.phone),
    insurance_provider_name: emptyToNull(values.primaryInsurance),
    insurance_policy_number: emptyToNull(values.insurancePolicyNumber),
    insurance_provider_id: values.primaryInsuranceId || null,
    allergies: values.allergies?.join(", ") || null,
    notes: emptyToNull(values.notes),
  };
}

function toAddressText(address: PatientUpdatePayload["address"]): string | null | undefined {
  if (address === undefined) return undefined;
  if (address === null) return null;
  const parts = [
    address.line1,
    address.line2,
    address.city,
    address.state,
    address.postalCode,
    address.country,
  ]
    .filter((value): value is string => typeof value === "string" && value.trim().length > 0)
    .map((value) => value.trim());
  return parts.length > 0 ? parts.join(", ") : null;
}

export function toPatientUpdatePayload(values: PatientUpdatePayload): PatientUpdateDto {
  const payload: PatientUpdateDto = {};
  const address = values.address;
  const emergencyContact = values.emergencyContact;

  setIfDefined(payload, "first_name", values.firstName);
  setIfDefined(payload, "middle_name", emptyToNullIfDefined(values.middleName));
  setIfDefined(payload, "last_name", values.lastName);
  setIfDefined(payload, "date_of_birth", values.dateOfBirth);
  setIfDefined(payload, "gender", values.sex);
  setIfDefined(payload, "identity_number", emptyToNullIfDefined(values.identityNumber));
  setIfDefined(payload, "organization", emptyToNullIfDefined(values.organization));
  setIfDefined(payload, "social_guarantee_number", emptyToNullIfDefined(values.socialGuaranteeNumber));
  setIfDefined(payload, "archive_number", emptyToNullIfDefined(values.archiveNumber));
  setIfDefined(payload, "file_number", emptyToNullIfDefined(values.fileNumber));
  setIfDefined(payload, "blood_group", emptyToNullIfDefined(values.bloodGroup));
  setIfDefined(payload, "workplace", emptyToNullIfDefined(values.workplace));
  setIfDefined(payload, "priority_reason", emptyToNullIfDefined(values.priorityReason));
  setIfDefined(payload, "preferred_language", emptyToNullIfDefined(values.preferredLanguage));
  setIfDefined(payload, "email", emptyToNullIfDefined(values.email));
  setIfDefined(payload, "phone", emptyToNullIfDefined(values.phone));

  setIfDefined(payload, "address", toAddressText(address));
  if (address === null) {
    payload.address_line1 = null;
    payload.address_line2 = null;
    payload.city = null;
    payload.state = null;
    payload.postal_code = null;
    payload.country = null;
  } else if (address !== undefined) {
    payload.address_line1 = emptyToNull(address.line1);
    payload.address_line2 = emptyToNull(address.line2);
    payload.city = emptyToNull(address.city);
    payload.state = emptyToNull(address.state);
    payload.postal_code = emptyToNull(address.postalCode);
    payload.country = emptyToNull(address.country);
  }

  if (emergencyContact === null) {
    payload.emergency_contact_name = null;
    payload.emergency_contact_relationship = null;
    payload.emergency_contact_phone = null;
  } else if (emergencyContact !== undefined) {
    payload.emergency_contact_name = emptyToNull(emergencyContact.name);
    payload.emergency_contact_relationship = emptyToNull(emergencyContact.relationship);
    payload.emergency_contact_phone = emptyToNull(emergencyContact.phone);
  }

  setIfDefined(payload, "insurance_provider_name", emptyToNullIfDefined(values.primaryInsurance));
  setIfDefined(payload, "insurance_policy_number", emptyToNullIfDefined(values.insurancePolicyNumber));
  setIfDefined(
    payload,
    "insurance_provider_id",
    values.primaryInsuranceId === undefined ? undefined : values.primaryInsuranceId || null,
  );
  setIfDefined(
    payload,
    "allergies",
    values.allergies === undefined ? undefined : values.allergies?.join(", ") || null,
  );
  setIfDefined(payload, "notes", emptyToNullIfDefined(values.notes));

  return payload;
}

function pageToBackendParams(params?: PatientListParams) {
  const page = params?.page ?? 1;
  const pageSize = Math.min(params?.pageSize ?? 25, PATIENT_LIST_MAX_PAGE_SIZE);
  return {
    q: params?.search || params?.q || undefined,
    page,
    page_size: pageSize,
    status: params?.status,
    gender: params?.sex,
    insured: params?.insured === "insured" ? true : params?.insured === "self_pay" ? false : undefined,
    include_archived: params?.includeArchived || undefined,
  };
}

function toPaginated(page: PatientPageDto): Paginated<Patient> {
  return {
    data: page.items.map(toPatient),
    page: page.page,
    pageSize: page.page_size,
    total: page.total,
    hasNext: page.has_next,
  };
}

export const patientsApi = {
  list: async (params?: PatientListParams) => {
    const page = await apiGet<PatientPageDto>(endpoints.patients.list, {
      params: pageToBackendParams(params),
    });
    return toPaginated(page);
  },

  get: async (id: string | number) =>
    toPatient(await apiGet<PatientDto>(endpoints.patients.get(id))),

  create: (payload: PatientCreatePayload) =>
    apiPost<PatientDto, PatientPayloadDto>(
      endpoints.patients.create,
      toPatientPayload(payload),
    ).then(toPatient),

  update: (id: string | number, payload: PatientUpdatePayload) =>
    apiPatch<PatientDto, PatientUpdateDto>(
      endpoints.patients.update(id),
      toPatientUpdatePayload(payload),
    ).then(toPatient),

  archive: (id: string | number) =>
    apiPost<PatientDto>(endpoints.patients.archive(id), {}).then(toPatient),

  reactivate: (id: string | number) =>
    apiPost<PatientDto>(endpoints.patients.reactivate(id), {}).then(toPatient),

  remove: (id: string | number) => apiDelete(endpoints.patients.delete(id)),
};
