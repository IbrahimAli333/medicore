import { describe, expect, it } from "vitest";

import {
  toPatientCreatePayload,
  type PatientRegistrationValues,
} from "@/components/patients/patient-registration-flow";

function registrationValues(overrides: Partial<PatientRegistrationValues> = {}): PatientRegistrationValues {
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
    primaryInsuranceId: "",
    primaryInsurance: "",
    policyNumber: "",
    allergies: "",
    medications: "",
    conditions: "",
    notes: "",
    consentToTreat: true,
    consentToShare: false,
    ...overrides,
  };
}

describe("toPatientCreatePayload", () => {
  it("includes manual patient intake fields from registration values", () => {
    const payload = toPatientCreatePayload(
      registrationValues({
        identityNumber: "FAKE-ID-1001",
        organization: "Fake Community Clinic",
        socialGuaranteeNumber: "FAKE-SGN-42",
        archiveNumber: "ARCH-FAKE-7",
        fileNumber: "FILE-FAKE-8",
        bloodGroup: "O+",
        workplace: "Example Workshop",
        priorityReason: "Manual intake review",
        preferredLanguage: "English",
      }),
    );

    expect(payload).toMatchObject({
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
  });
});
