import { AxiosHeaders } from "axios";
import { describe, expect, it, beforeEach } from "vitest";

import { apiClient } from "@/lib/api/client";
import { useAuthStore } from "@/store/auth-store";
import { useHospitalStore } from "@/store/hospital-store";
import { type Hospital } from "@/types/hospital";

function hospital(role: Hospital["role"], id: string = role): Hospital {
  return {
    id,
    name: `${role} Hospital`,
    shortName: role,
    timezone: "UTC",
    country: "US",
    isActive: true,
    role,
    isDefault: false,
    membershipIsActive: true,
    assignedModules: [],
  };
}

describe("hospital store", () => {
  beforeEach(() => {
    useHospitalStore.getState().clear();
    useAuthStore.getState().clear();
  });

  it("updates the session role when the active hospital changes", () => {
    useAuthStore.getState().setUser({
      id: "user-1",
      name: "Scoped User",
      email: "scoped@example.com",
      role: "admin",
      globalRole: "admin",
      mfaEnabled: false,
    });

    useHospitalStore.getState().setCurrent(hospital("doctor"));
    expect(useAuthStore.getState().user?.role).toBe("doctor");

    useHospitalStore.getState().setCurrent(hospital("receptionist"));
    expect(useAuthStore.getState().user?.role).toBe("receptionist");
  });

  it("does not restore the global role when active hospital is cleared", () => {
    useAuthStore.getState().setUser({
      id: "user-1",
      name: "Scoped User",
      email: "scoped@example.com",
      role: "admin",
      globalRole: "admin",
      mfaEnabled: false,
    });

    useHospitalStore.getState().setCurrent(hospital("nurse"));
    useHospitalStore.getState().setCurrent(null);

    expect(useAuthStore.getState().user?.role).toBeNull();
  });

  it("does not scope permissions to inactive hospital memberships", () => {
    useAuthStore.getState().setUser({
      id: "user-1",
      name: "Scoped User",
      email: "scoped@example.com",
      role: null,
      globalRole: "admin",
      mfaEnabled: false,
    });

    useHospitalStore.getState().setCurrent({
      ...hospital("admin"),
      membershipIsActive: false,
    });

    expect(useHospitalStore.getState().current).toBeNull();
    expect(useAuthStore.getState().user?.role).toBeNull();
  });

  it("clears selected hospitals and scoped permission state", () => {
    useAuthStore.getState().setUser({
      id: "user-1",
      name: "Scoped User",
      email: "scoped@example.com",
      role: null,
      globalRole: "admin",
      mfaEnabled: false,
    });
    const selected = hospital("admin");
    useHospitalStore.getState().setAvailable([selected]);
    useHospitalStore.getState().setCurrent(selected);

    useHospitalStore.getState().clear();

    expect(useHospitalStore.getState().current).toBeNull();
    expect(useHospitalStore.getState().available).toEqual([]);
    expect(useAuthStore.getState().user?.role).toBeNull();
  });

  it("does not keep sending X-Hospital-Id after auth is cleared", async () => {
    let capturedHospitalId: string | null = null;
    const selected = hospital("doctor", "hospital-1");

    useHospitalStore.getState().setCurrent(selected);
    await apiClient.get("/header-check", {
      adapter: async (config) => {
        capturedHospitalId = (AxiosHeaders.from(config.headers).get("X-Hospital-Id") as string | undefined) ?? null;
        return { data: {}, status: 200, statusText: "OK", headers: {}, config };
      },
    });
    expect(capturedHospitalId).toBe(selected.id);

    useAuthStore.getState().clear();
    await apiClient.get("/header-check", {
      adapter: async (config) => {
        capturedHospitalId = (AxiosHeaders.from(config.headers).get("X-Hospital-Id") as string | undefined) ?? null;
        return { data: {}, status: 200, statusText: "OK", headers: {}, config };
      },
    });

    expect(capturedHospitalId).toBeNull();
  });
});
