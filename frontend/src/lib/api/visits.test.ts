import { afterEach, describe, expect, it, vi } from "vitest";

import { apiClient } from "./client";
import { visitsApi } from "./visits";

function getResponse(data: unknown) {
  return {
    data,
    status: 200,
    statusText: "OK",
    headers: {},
    config: {},
  } as unknown as Awaited<ReturnType<typeof apiClient.get>>;
}

function visitDto(overrides: Record<string, unknown> = {}) {
  return {
    id: "visit-1",
    patient_id: "patient-1",
    appointment_id: null,
    attending_doctor_id: null,
    assigned_nurse_id: null,
    department_id: null,
    care_setting: "ambulator",
    visit_type: "outpatient",
    service_type: "consultation",
    reason_for_visit: "Follow-up",
    status: "checked_in",
    acuity: null,
    admitted_at: "2030-01-01T10:00:00Z",
    triaged_at: null,
    seen_at: null,
    discharged_at: null,
    vitals_captured_at: null,
    temperature_c: null,
    heart_rate: null,
    systolic_bp: null,
    diastolic_bp: null,
    spo2: null,
    respiratory_rate: null,
    pain_score: null,
    notes: null,
    created_by_id: null,
    updated_by_id: null,
    created_at: "2030-01-01T10:00:00Z",
    updated_at: "2030-01-01T10:00:00Z",
    patient: {
      id: "patient-1",
      medical_record_number: "MRN-1",
      first_name: "Ada",
      middle_name: null,
      last_name: "Lovelace",
      date_of_birth: "1980-01-01",
      gender: "female",
    },
    appointment: null,
    attending_doctor: null,
    assigned_nurse: null,
    department: null,
    ...overrides,
  };
}

describe("visitsApi.list", () => {
  afterEach(() => {
    vi.restoreAllMocks();
  });

  it("serializes multiple statuses as repeated backend query params", async () => {
    const getSpy = vi.spyOn(apiClient, "get").mockResolvedValue(
      getResponse([
        visitDto({ id: "visit-checked-in", status: "checked_in" }),
        visitDto({ id: "visit-triaged", status: "triaged" }),
      ]),
    );

    const result = await visitsApi.list({
      page: 2,
      pageSize: 10,
      search: "Ada",
      status: ["checked_in", "triaged"],
      departmentId: "department-1",
    });

    expect(getSpy).toHaveBeenCalledWith("/visits", {
      params: expect.any(URLSearchParams),
    });
    const params = getSpy.mock.calls[0]?.[1]?.params as URLSearchParams;
    expect(params.getAll("status")).toEqual(["checked_in", "triaged"]);
    expect(params.get("q")).toBe("Ada");
    expect(params.get("skip")).toBe("10");
    expect(params.get("limit")).toBe("10");
    expect(params.get("department_id")).toBe("department-1");
    expect(result.data.map((visit) => visit.status)).toEqual(["checked_in", "triaged"]);
  });

  it("preserves single-status query behavior", async () => {
    const getSpy = vi.spyOn(apiClient, "get").mockResolvedValue(
      getResponse([visitDto({ status: "with_provider" })]),
    );

    await visitsApi.list({ status: "with_provider" });

    const params = getSpy.mock.calls[0]?.[1]?.params as URLSearchParams;
    expect(params.getAll("status")).toEqual(["with_provider"]);
  });
});
