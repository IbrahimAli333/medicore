import { afterEach, describe, expect, it, vi } from "vitest";

import { apiClient } from "./client";
import { departmentsApi } from "./departments";

function getResponse(data: unknown) {
  return {
    data,
    status: 200,
    statusText: "OK",
    headers: {},
    config: {},
  } as unknown as Awaited<ReturnType<typeof apiClient.get>>;
}

function departmentDto(overrides: Record<string, unknown> = {}) {
  return {
    id: "department-1",
    code: "CARD",
    name: "Cardiology",
    description: null,
    care_setting: "ambulator",
    is_active: true,
    is_deleted: false,
    created_at: "2030-01-01T00:00:00Z",
    updated_at: "2030-01-02T00:00:00Z",
    ...overrides,
  };
}

function departmentPage(overrides: Record<string, unknown> = {}) {
  return {
    items: [departmentDto()],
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

describe("departmentsApi.list", () => {
  afterEach(() => {
    vi.restoreAllMocks();
  });

  it("sends page and pageSize as backend page/page_size params", async () => {
    const getSpy = vi.spyOn(apiClient, "get").mockResolvedValue(getResponse(departmentPage()));

    await departmentsApi.list({ page: 2, pageSize: 50, search: "card", status: "active" });

    expect(getSpy).toHaveBeenCalledWith("/departments", {
      params: expect.objectContaining({
        page: 2,
        page_size: 50,
        q: "card",
        is_active: true,
      }),
    });
    const params = capturedParams(getSpy);
    expect(params.pageSize).toBeUndefined();
    expect(params.limit).toBeUndefined();
  });

  it("clamps oversized pageSize to the backend max", async () => {
    const getSpy = vi.spyOn(apiClient, "get").mockResolvedValue(getResponse(departmentPage()));

    await departmentsApi.list({ pageSize: 300 });

    expect(capturedParams(getSpy).page_size).toBe(200);
  });

  it("still supports legacy skip/limit and clamps oversized limit", async () => {
    const getSpy = vi.spyOn(apiClient, "get").mockResolvedValue(getResponse(departmentPage()));

    await departmentsApi.list({ skip: 400, limit: 500, status: "paused" });

    expect(capturedParams(getSpy)).toEqual(
      expect.objectContaining({
        skip: 400,
        limit: 200,
        is_active: false,
      }),
    );
    expect(capturedParams(getSpy).page).toBeUndefined();
    expect(capturedParams(getSpy).page_size).toBeUndefined();
  });

  it("maps the backend page envelope to Paginated", async () => {
    vi.spyOn(apiClient, "get").mockResolvedValue(
      getResponse(
        departmentPage({
          items: [
            departmentDto({
              id: "department-archived",
              is_active: false,
              is_deleted: true,
            }),
          ],
          page: 3,
          page_size: 17,
          total: 42,
          has_next: true,
        }),
      ),
    );

    const result = await departmentsApi.list({ page: 3, pageSize: 25 });

    expect(result).toMatchObject({
      page: 3,
      pageSize: 17,
      total: 42,
      hasNext: true,
    });
    expect(result.data).toHaveLength(1);
    expect(result.data[0]).toMatchObject({
      id: "department-archived",
      status: "archived",
      careSetting: "ambulator",
    });
  });
});
