import { afterEach, describe, expect, it, vi } from "vitest";

import {
  patientFormToPayload,
  type PatientFormValues,
} from "@/components/patients/patient-form";

import { apiClient } from "./client";
import { patientsApi, type PatientUpdatePayload } from "./patients";

function patchResponse(data: unknown) {
  return {
    data,
    status: 200,
    statusText: "OK",
    headers: {},
    config: {},
  } as unknown as Awaited<ReturnType<typeof apiClient.patch>>;
}

function getResponse(data: unknown) {
  return {
    data,
    status: 200,
    statusText: "OK",
    headers: {},
    config: {},
  } as unknown as Awaited<ReturnType<typeof apiClient.get>>;
}

function postResponse(data: unknown) {
  return {
    data,
    status: 200,
    statusText: "OK",
    headers: {},
    config: {},
  } as unknown as Awaited<ReturnType<typeof apiClient.post>>;
}

function patientDto(overrides: Record<string, unknown> = {}) {
  return {
    id: "patient-1",
    hospital_id: "hospital-1",
    medical_record_number: "MRN-1",
    first_name: "Ada",
    middle_name: null,
    last_name: "Lovelace",
    date_of_birth: "1980-01-01",
    gender: "female",
    identity_number: null,
    organization: null,
    social_guarantee_number: null,
    archive_number: null,
    file_number: null,
    blood_group: null,
    workplace: null,
    priority_reason: null,
    preferred_language: null,
    phone: "555-0101",
    email: null,
    address: null,
    address_line1: null,
    address_line2: null,
    city: null,
    state: null,
    postal_code: null,
    country: null,
    emergency_contact_name: null,
    emergency_contact_relationship: null,
    emergency_contact_phone: null,
    insurance_provider_name: null,
    insurance_policy_number: null,
    insurance_provider_id: null,
    primary_doctor_id: null,
    status: "active",
    allergies: null,
    notes: "Keep existing note",
    is_deleted: false,
    created_by_id: null,
    updated_by_id: null,
    deleted_by_id: null,
    deleted_at: null,
    created_at: "2030-01-01T00:00:00Z",
    updated_at: "2030-01-01T00:00:00Z",
    ...overrides,
  };
}

function patientFormValues(overrides: Partial<PatientFormValues> = {}): PatientFormValues {
  return {
    firstName: "Ada",
    middleName: "",
    lastName: "Lovelace",
    dateOfBirth: "1980-01-01",
    sex: "female",
    identityNumber: "",
    organization: "",
    socialGuaranteeNumber: "",
    archiveNumber: "",
    fileNumber: "",
    bloodGroup: "",
    workplace: "",
    priorityReason: "",
    preferredLanguage: "",
    email: "",
    phone: "",
    addressLine1: "",
    addressLine2: "",
    city: "",
    state: "",
    postalCode: "",
    country: "United States",
    emergencyName: "",
    emergencyRelationship: "",
    emergencyPhone: "",
    primaryInsurance: "",
    policyNumber: "",
    primaryInsuranceId: "",
    allergies: "",
    notes: "",
    ...overrides,
  };
}

describe("patientsApi.get", () => {
  afterEach(() => {
    vi.restoreAllMocks();
  });

  it("maps manual intake fields from patient read DTOs", async () => {
    vi.spyOn(apiClient, "get").mockResolvedValue(
      getResponse(
        patientDto({
          identity_number: "FAKE-ID-1001",
          organization: "Fake Community Clinic",
          social_guarantee_number: "FAKE-SGN-42",
          archive_number: "ARCH-FAKE-7",
          file_number: "FILE-FAKE-8",
          blood_group: "O+",
          workplace: "Example Workshop",
          priority_reason: "Manual intake review",
          preferred_language: "English",
        }),
      ),
    );

    const patient = await patientsApi.get("patient-1");

    expect(patient.identityNumber).toBe("FAKE-ID-1001");
    expect(patient.organization).toBe("Fake Community Clinic");
    expect(patient.socialGuaranteeNumber).toBe("FAKE-SGN-42");
    expect(patient.archiveNumber).toBe("ARCH-FAKE-7");
    expect(patient.fileNumber).toBe("FILE-FAKE-8");
    expect(patient.bloodGroup).toBe("O+");
    expect(patient.workplace).toBe("Example Workshop");
    expect(patient.priorityReason).toBe("Manual intake review");
    expect(patient.preferredLanguage).toBe("English");
  });
});

describe("patientsApi.list", () => {
  afterEach(() => {
    vi.restoreAllMocks();
  });

  it("clamps oversized ED patient option requests to the backend maximum", async () => {
    const getSpy = vi.spyOn(apiClient, "get").mockResolvedValue(
      getResponse({ items: [], page: 1, page_size: 200, total: 0, has_next: false }),
    );

    await patientsApi.list({ pageSize: 300, status: "active" });

    expect(getSpy).toHaveBeenCalledWith("/patients", {
      params: expect.objectContaining({ page: 1, page_size: 200, status: "active" }),
    });
  });
});

describe("patientsApi.create", () => {
  afterEach(() => {
    vi.restoreAllMocks();
  });

  it("maps manual intake fields into patient create DTOs", async () => {
    const postSpy = vi.spyOn(apiClient, "post").mockResolvedValue(postResponse(patientDto()));

    await patientsApi.create({
      firstName: "Ada",
      lastName: "Lovelace",
      dateOfBirth: "1980-01-01",
      sex: "female",
      identityNumber: "FAKE-ID-1001",
      organization: "Fake Community Clinic",
      socialGuaranteeNumber: "FAKE-SGN-42",
      archiveNumber: "ARCH-FAKE-7",
      fileNumber: "FILE-FAKE-8",
      bloodGroup: "O+",
      workplace: "Example Workshop",
      priorityReason: "Manual intake review",
      preferredLanguage: "English",
    });

    expect(postSpy).toHaveBeenCalledWith(
      "/patients",
      expect.objectContaining({
        identity_number: "FAKE-ID-1001",
        organization: "Fake Community Clinic",
        social_guarantee_number: "FAKE-SGN-42",
        archive_number: "ARCH-FAKE-7",
        file_number: "FILE-FAKE-8",
        blood_group: "O+",
        workplace: "Example Workshop",
        priority_reason: "Manual intake review",
        preferred_language: "English",
      }),
      undefined,
    );
  });
});

describe("patientsApi.update", () => {
  afterEach(() => {
    vi.restoreAllMocks();
  });

  it("sends only provided fields for sparse updates", async () => {
    const patchSpy = vi.spyOn(apiClient, "patch").mockResolvedValue(patchResponse(patientDto()));

    await patientsApi.update("patient-1", { phone: "555-0199" });

    expect(patchSpy).toHaveBeenCalledWith("/patients/patient-1", { phone: "555-0199" }, undefined);
  });

  it("preserves explicit null clears for nullable fields", async () => {
    const patchSpy = vi.spyOn(apiClient, "patch").mockResolvedValue(patchResponse(patientDto()));

    await patientsApi.update("patient-1", {
      notes: null,
      primaryInsuranceId: null,
      priorityReason: null,
    } satisfies PatientUpdatePayload);

    expect(patchSpy).toHaveBeenCalledWith(
      "/patients/patient-1",
      {
        insurance_provider_id: null,
        notes: null,
        priority_reason: null,
      },
      undefined,
    );
  });

  it("maps manual intake fields into sparse update DTOs", async () => {
    const patchSpy = vi.spyOn(apiClient, "patch").mockResolvedValue(patchResponse(patientDto()));

    await patientsApi.update("patient-1", {
      identityNumber: "FAKE-ID-1001",
      organization: "Fake Community Clinic",
      socialGuaranteeNumber: "FAKE-SGN-42",
      archiveNumber: "ARCH-FAKE-7",
      fileNumber: "FILE-FAKE-8",
      bloodGroup: "O+",
      workplace: "Example Workshop",
      preferredLanguage: "English",
    });

    expect(patchSpy).toHaveBeenCalledWith(
      "/patients/patient-1",
      {
        identity_number: "FAKE-ID-1001",
        organization: "Fake Community Clinic",
        social_guarantee_number: "FAKE-SGN-42",
        archive_number: "ARCH-FAKE-7",
        file_number: "FILE-FAKE-8",
        blood_group: "O+",
        workplace: "Example Workshop",
        preferred_language: "English",
      },
      undefined,
    );
  });

  it("sends null clears for manual intake fields cleared in the edit form", async () => {
    const patchSpy = vi.spyOn(apiClient, "patch").mockResolvedValue(patchResponse(patientDto()));

    await patientsApi.update(
      "patient-1",
      patientFormToPayload(
        patientFormValues({
          identityNumber: "",
          organization: "",
          socialGuaranteeNumber: "",
          archiveNumber: "",
          fileNumber: "",
          bloodGroup: "",
          workplace: "",
          priorityReason: "",
          preferredLanguage: "",
        }),
      ),
    );

    expect(patchSpy).toHaveBeenCalledWith(
      "/patients/patient-1",
      expect.objectContaining({
        identity_number: null,
        organization: null,
        social_guarantee_number: null,
        archive_number: null,
        file_number: null,
        blood_group: null,
        workplace: null,
        priority_reason: null,
        preferred_language: null,
      }),
      undefined,
    );
  });

  it("links the picked insurer and unlinks it when switched to self-pay", async () => {
    const patchSpy = vi.spyOn(apiClient, "patch").mockResolvedValue(patchResponse(patientDto()));

    await patientsApi.update(
      "patient-1",
      patientFormToPayload(
        patientFormValues({ primaryInsuranceId: "provider-1", primaryInsurance: "Synthetic Payer", policyNumber: "P-1" }),
      ),
    );
    expect(patchSpy).toHaveBeenLastCalledWith(
      "/patients/patient-1",
      expect.objectContaining({
        insurance_provider_id: "provider-1",
        insurance_provider_name: "Synthetic Payer",
        insurance_policy_number: "P-1",
      }),
      undefined,
    );

    await patientsApi.update(
      "patient-1",
      patientFormToPayload(patientFormValues({ primaryInsuranceId: "", primaryInsurance: "", policyNumber: "" })),
    );
    expect(patchSpy).toHaveBeenLastCalledWith(
      "/patients/patient-1",
      expect.objectContaining({
        insurance_provider_id: null,
        insurance_provider_name: null,
        insurance_policy_number: null,
      }),
      undefined,
    );
  });
});

describe("patientsApi lifecycle", () => {
  afterEach(() => {
    vi.restoreAllMocks();
  });

  it("archives patients through the explicit lifecycle endpoint", async () => {
    const postSpy = vi.spyOn(apiClient, "post").mockResolvedValue(
      postResponse(patientDto({ status: "inactive", is_deleted: true })),
    );

    const patient = await patientsApi.archive("patient-1");

    expect(postSpy).toHaveBeenCalledWith("/patients/patient-1/archive", {}, undefined);
    expect(patient.status).toBe("inactive");
  });

  it("reactivates patients through the explicit lifecycle endpoint", async () => {
    const postSpy = vi.spyOn(apiClient, "post").mockResolvedValue(
      postResponse(patientDto({ status: "active", is_deleted: false })),
    );

    const patient = await patientsApi.reactivate("patient-1");

    expect(postSpy).toHaveBeenCalledWith("/patients/patient-1/reactivate", {}, undefined);
    expect(patient.status).toBe("active");
  });
});
