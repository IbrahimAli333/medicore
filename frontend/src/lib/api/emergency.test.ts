import { afterEach, describe, expect, it, vi } from "vitest";

import { apiClient } from "./client";
import { emergencyApi } from "./emergency";

function getResponse(data: unknown) {
  return {
    data,
    status: 200,
    statusText: "OK",
    headers: {},
    config: {},
  } as unknown as Awaited<ReturnType<typeof apiClient.get>>;
}

describe("emergencyApi supporting requests", () => {
  afterEach(() => {
    vi.restoreAllMocks();
  });

  it("clamps oversized room requests to the backend maximum", async () => {
    const getSpy = vi.spyOn(apiClient, "get").mockResolvedValue(getResponse([]));

    await emergencyApi.listRooms({ pageSize: 500 });

    expect(getSpy).toHaveBeenCalledWith("/ed/rooms", {
      params: expect.objectContaining({ skip: 0, limit: 200 }),
    });
  });

  it("loads minimal ED assignment options without using staff management", async () => {
    const getSpy = vi.spyOn(apiClient, "get").mockResolvedValue(
      getResponse([{ id: "user-1", full_name: "Nathan Reed", role: "doctor" }]),
    );

    await expect(emergencyApi.staffOptions({ departmentId: "ed-department" })).resolves.toEqual([
      { id: "user-1", fullName: "Nathan Reed", role: "doctor" },
    ]);
    expect(getSpy).toHaveBeenCalledWith("/ed/staff-options", {
      params: { department_id: "ed-department" },
    });
  });
});
