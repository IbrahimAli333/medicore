import { afterEach, describe, expect, it, vi } from "vitest";

import { ROLES } from "@/lib/constants/roles";

import { apiClient } from "./client";
import { staffApi } from "./staff";

function getResponse(data: unknown) {
  return {
    data,
    status: 200,
    statusText: "OK",
    headers: {},
    config: {},
  } as unknown as Awaited<ReturnType<typeof apiClient.get>>;
}

function staffDto(overrides: Record<string, unknown> = {}) {
  return {
    id: "staff-1",
    user_id: "user-1",
    department_id: "department-1",
    title: "Attending physician",
    specialization: "Cardiology",
    employee_id: "EMP-001",
    phone: "555-0101",
    emergency_contact: null,
    hire_date: null,
    status: "active",
    is_active: true,
    created_at: "2030-01-01T00:00:00Z",
    updated_at: "2030-01-02T00:00:00Z",
    user: {
      id: "user-1",
      email: "ada@example.com",
      full_name: "Ada Lovelace",
      role: ROLES.DOCTOR,
      is_active: true,
    },
    department: {
      id: "department-1",
      code: "CARD",
      name: "Cardiology",
    },
    module_assignments: [],
    patient_assignments: [],
    ...overrides,
  };
}

function staffPage(overrides: Record<string, unknown> = {}) {
  return {
    items: [staffDto()],
    page: 1,
    page_size: 25,
    total: 1,
    has_next: false,
    ...overrides,
  };
}

function capturedParams(spy: ReturnType<typeof vi.spyOn>) {
  return spy.mock.calls[0]?.[1]?.params as Record<string, unknown>;
}

describe("staffApi.list", () => {
  afterEach(() => {
    vi.restoreAllMocks();
  });

  it("sends page and pageSize as backend page/page_size params", async () => {
    const getSpy = vi.spyOn(apiClient, "get").mockResolvedValue(getResponse(staffPage()));

    await staffApi.list({
      page: 4,
      pageSize: 75,
      search: "ada",
      role: ROLES.DOCTOR,
      departmentId: "department-1",
      status: "active",
    });

    expect(getSpy).toHaveBeenCalledWith("/staff", {
      params: expect.objectContaining({
        page: 4,
        page_size: 75,
        q: "ada",
        role: ROLES.DOCTOR,
        department_id: "department-1",
        status: "active",
      }),
    });
    const params = capturedParams(getSpy);
    expect(params.pageSize).toBeUndefined();
    expect(params.limit).toBeUndefined();
  });

  it("clamps oversized pageSize to the backend max", async () => {
    const getSpy = vi.spyOn(apiClient, "get").mockResolvedValue(getResponse(staffPage()));

    await staffApi.list({ pageSize: 500 });

    expect(capturedParams(getSpy).page_size).toBe(200);
  });

  it("still supports legacy skip/limit and clamps oversized limit", async () => {
    const getSpy = vi.spyOn(apiClient, "get").mockResolvedValue(getResponse(staffPage()));

    await staffApi.list({ skip: 600, limit: 500, role: ROLES.NURSE, status: "active" });

    expect(capturedParams(getSpy)).toEqual(
      expect.objectContaining({
        skip: 600,
        limit: 200,
        role: ROLES.NURSE,
        status: "active",
      }),
    );
    expect(capturedParams(getSpy).page).toBeUndefined();
    expect(capturedParams(getSpy).page_size).toBeUndefined();
  });

  it("maps the backend page envelope to Paginated", async () => {
    vi.spyOn(apiClient, "get").mockResolvedValue(
      getResponse(
        staffPage({
          items: [
            staffDto({
              id: "staff-mapped",
              user: {
                id: "user-mapped",
                email: "grace@example.com",
                full_name: "Grace Hopper",
                role: ROLES.NURSE,
                is_active: true,
              },
            }),
          ],
          page: 5,
          page_size: 19,
          total: 87,
          has_next: true,
        }),
      ),
    );

    const result = await staffApi.list({ page: 5, pageSize: 25 });

    expect(result).toMatchObject({
      page: 5,
      pageSize: 19,
      total: 87,
      hasNext: true,
    });
    expect(result.data).toHaveLength(1);
    expect(result.data[0]).toMatchObject({
      id: "staff-mapped",
      firstName: "Grace",
      lastName: "Hopper",
      email: "grace@example.com",
      role: ROLES.NURSE,
      departmentName: "Cardiology",
    });
  });
});
