import { afterEach, describe, expect, it, vi } from "vitest";

import { apiClient } from "./client";
import { imagingApi } from "./imaging";
import { inpatientApi } from "./inpatient";
import { inventoryApi } from "./inventory";
import { pharmacyApi } from "./pharmacy";
import { surgeryApi } from "./surgery";

function getResponse(data: unknown) {
  return {
    data,
    status: 200,
    statusText: "OK",
    headers: {},
    config: {},
  } as unknown as Awaited<ReturnType<typeof apiClient.get>>;
}

function requestParams(spy: ReturnType<typeof vi.spyOn>) {
  return spy.mock.calls[0]?.[1]?.params as Record<string, unknown>;
}

describe("operational API contracts", () => {
  afterEach(() => {
    vi.restoreAllMocks();
  });

  it.each([
    ["pharmacy orders", () => pharmacyApi.listOrders({ pageSize: 500 }), "/pharmacy/orders"],
    ["imaging orders", () => imagingApi.listOrders({ pageSize: 500 }), "/imaging/orders"],
    ["inpatient wards", () => inpatientApi.listWards({ pageSize: 300 }), "/inpatient/wards"],
    ["surgery rooms", () => surgeryApi.listRooms({ pageSize: 300 }), "/surgery/rooms"],
    ["inventory items", () => inventoryApi.items({ pageSize: 300 }), "/inventory/items"],
  ])("clamps oversized %s requests to 200", async (_label, request, endpoint) => {
    const getSpy = vi.spyOn(apiClient, "get").mockResolvedValue(getResponse([]));

    await request();

    expect(getSpy).toHaveBeenCalledWith(endpoint, expect.any(Object));
    expect(requestParams(getSpy)).toEqual(expect.objectContaining({ skip: 0, limit: 200 }));
  });

  it("loads surgery-only assignment and supply options", async () => {
    const getSpy = vi.spyOn(apiClient, "get").mockResolvedValue(
      getResponse({
        staff: [{ id: "user-1", full_name: "Sara Kim", role: "doctor" }],
        inventory_items: [{ id: "item-1", item_code: "SURG-1", name: "Surgical kit" }],
        stock_locations: [{ id: "location-1", name: "Main OR", code: "OR-MAIN" }],
      }),
    );

    await expect(surgeryApi.options()).resolves.toEqual({
      staff: [{ id: "user-1", fullName: "Sara Kim", role: "doctor" }],
      inventoryItems: [{ id: "item-1", itemCode: "SURG-1", name: "Surgical kit" }],
      stockLocations: [{ id: "location-1", name: "Main OR", code: "OR-MAIN" }],
    });
    expect(getSpy).toHaveBeenCalledWith("/surgery/options", undefined);
  });

  it("loads minimal inventory department options", async () => {
    const getSpy = vi.spyOn(apiClient, "get").mockResolvedValue(
      getResponse([{ id: "department-1", name: "Cardiology" }]),
    );

    await expect(inventoryApi.departmentOptions()).resolves.toEqual([
      { id: "department-1", name: "Cardiology" },
    ]);
    expect(getSpy).toHaveBeenCalledWith("/inventory/department-options", undefined);
  });
});
