import { afterEach, describe, expect, it, vi } from "vitest";

import {
  type ClaimPayload,
  type InsuranceAuthorizationPayload,
  type InsurancePolicyPayload,
} from "@/types/insurance";

import { apiClient } from "./client";
import {
  insuranceApi,
  type ClaimUpdatePayload,
  type InsuranceAuthorizationUpdatePayload,
  type InsurancePolicyUpdatePayload,
} from "./insurance";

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

function patientDto() {
  return {
    id: "patient-1",
    first_name: "Ada",
    middle_name: null,
    last_name: "Lovelace",
    medical_record_number: "MRN-1",
  };
}

function providerDto() {
  return {
    id: "provider-1",
    name: "Acme Health",
    payer_id: "ACME",
    phone: null,
    email: null,
    address: null,
    edi_endpoint: null,
    is_active: true,
    created_at: "2030-01-01T00:00:00Z",
    updated_at: "2030-01-01T00:00:00Z",
  };
}

function policyDto(overrides: Record<string, unknown> = {}) {
  return {
    id: "policy-1",
    patient_id: "patient-1",
    patient: patientDto(),
    provider_id: "provider-1",
    provider: providerDto(),
    plan_name: "Gold",
    policy_number: "POL-1",
    group_number: "GRP-1",
    subscriber_name: null,
    subscriber_relationship: null,
    coverage_start: "2030-01-01",
    coverage_end: "2030-12-31",
    is_primary: true,
    status: "active",
    eligibility_status: "eligible",
    eligibility_checked_at: null,
    eligibility_reference: null,
    eligibility_notes: null,
    created_by_id: null,
    updated_by_id: null,
    created_at: "2030-01-01T00:00:00Z",
    updated_at: "2030-01-01T00:00:00Z",
    ...overrides,
  };
}

function authorizationDto(overrides: Record<string, unknown> = {}) {
  return {
    id: "authorization-1",
    policy_id: "policy-1",
    patient_id: "patient-1",
    patient: patientDto(),
    policy: policyDto(),
    appointment_id: "appointment-1",
    visit_id: "visit-1",
    visit_reference: "VIS-20300102-MRN-1",
    authorization_number: "AUTH-1",
    service_type: "MRI",
    status: "pending",
    requested_at: "2030-01-02T00:00:00Z",
    approved_at: null,
    expires_at: null,
    notes: "Existing note",
    created_by_id: null,
    updated_by_id: null,
    created_at: "2030-01-01T00:00:00Z",
    updated_at: "2030-01-01T00:00:00Z",
    ...overrides,
  };
}

function claimDto(overrides: Record<string, unknown> = {}) {
  return {
    id: "claim-1",
    claim_number: "CLM-1",
    patient_id: "patient-1",
    patient: patientDto(),
    policy_id: "policy-1",
    policy: policyDto(),
    provider_id: "provider-1",
    provider: providerDto(),
    appointment_id: "appointment-1",
    visit_id: "visit-1",
    authorization_id: "authorization-1",
    authorization: authorizationDto(),
    status: "pending",
    service_date: "2030-01-02",
    diagnosis_code: "A00",
    procedure_code: "PROC",
    billed_amount: "100.00",
    allowed_amount: "90.00",
    payer_paid_amount: "0.00",
    patient_responsibility_amount: "0.00",
    deductible_amount: "0.00",
    copay_amount: "0.00",
    coinsurance_amount: "0.00",
    denial_reason: null,
    submitted_at: null,
    adjudicated_at: null,
    notes: "Existing note",
    created_by_id: null,
    updated_by_id: null,
    created_at: "2030-01-01T00:00:00Z",
    updated_at: "2030-01-01T00:00:00Z",
    ...overrides,
  };
}

describe("insuranceApi update payloads", () => {
  afterEach(() => {
    vi.restoreAllMocks();
  });

  it("does not send omitted nullable policy fields during status-only updates", async () => {
    const patchSpy = vi.spyOn(apiClient, "patch").mockResolvedValue(patchResponse(policyDto()));

    await insuranceApi.updatePolicy("policy-1", {
      status: "inactive",
      patientId: "patient-1",
    } as InsurancePolicyUpdatePayload & Pick<InsurancePolicyPayload, "patientId">);

    expect(patchSpy).toHaveBeenCalledWith(
      "/insurance/policies/policy-1",
      { status: "inactive" },
      undefined,
    );
  });

  it("does not send create-only authorization relation keys during note-only updates", async () => {
    const patchSpy = vi.spyOn(apiClient, "patch").mockResolvedValue(patchResponse(authorizationDto()));

    await insuranceApi.updateAuthorization("authorization-1", {
      notes: "Approved by phone",
      policyId: "policy-1",
      patientId: "patient-1",
      appointmentId: "appointment-1",
      visitId: "visit-1",
    } as InsuranceAuthorizationUpdatePayload &
      Pick<InsuranceAuthorizationPayload, "policyId" | "patientId" | "appointmentId" | "visitId">);

    expect(patchSpy).toHaveBeenCalledWith(
      "/insurance/authorizations/authorization-1",
      { notes: "Approved by phone" },
      undefined,
    );
  });

  it("does not clear omitted nullable claim fields during diagnosis-only updates", async () => {
    const patchSpy = vi.spyOn(apiClient, "patch").mockResolvedValue(patchResponse(claimDto()));

    await insuranceApi.updateClaim("claim-1", {
      diagnosisCode: "B99",
      patientId: "patient-1",
    } as ClaimUpdatePayload & Pick<ClaimPayload, "patientId">);

    expect(patchSpy).toHaveBeenCalledWith(
      "/insurance/claims/claim-1",
      { diagnosis_code: "B99" },
      undefined,
    );
  });

  it("sends explicit null when clearing nullable insurance fields", async () => {
    const patchSpy = vi.spyOn(apiClient, "patch").mockResolvedValue(patchResponse(policyDto()));

    await insuranceApi.updatePolicy("policy-1", {
      coverageEnd: null,
      groupNumber: null,
    });

    expect(patchSpy).toHaveBeenCalledWith(
      "/insurance/policies/policy-1",
      {
        group_number: null,
        coverage_end: null,
      },
      undefined,
    );
  });

  it("maps the insurance-authorized visit display reference without replacing the internal id", async () => {
    vi.spyOn(apiClient, "get").mockResolvedValue(getResponse([authorizationDto()]));

    const result = await insuranceApi.listAuthorizations({ policyId: "policy-1" });

    expect(result.data[0]).toMatchObject({
      visitId: "visit-1",
      visitReference: "VIS-20300102-MRN-1",
    });
  });
});
