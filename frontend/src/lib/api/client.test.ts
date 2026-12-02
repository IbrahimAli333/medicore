import { AxiosError, AxiosHeaders } from "axios";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { useHospitalStore } from "@/store/hospital-store";
import { type Hospital } from "@/types/hospital";

import { PASSWORD_CHANGE_REQUIRED_DETAIL, apiClient, resolveApiBaseUrl } from "./client";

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

describe("resolveApiBaseUrl", () => {
  it("appends the API v1 prefix when only the backend origin is provided", () => {
    expect(resolveApiBaseUrl("http://localhost:8000")).toBe("http://localhost:8000/api/v1");
  });

  it("does not duplicate the API v1 prefix", () => {
    expect(resolveApiBaseUrl("http://localhost:8000/api/v1")).toBe("http://localhost:8000/api/v1");
  });
});

describe("apiClient auth expiry handling", () => {
  beforeEach(() => {
    useHospitalStore.getState().clear();
    window.history.pushState({}, "", "/login");
  });

  it("stops sending X-Hospital-Id after a non-login 401", async () => {
    let capturedHospitalId: string | null = null;
    const selected = hospital("doctor", "hospital-401");
    useHospitalStore.getState().setCurrent(selected);

    await apiClient.get("/header-check", {
      adapter: async (config) => {
        capturedHospitalId = (AxiosHeaders.from(config.headers).get("X-Hospital-Id") as string | undefined) ?? null;
        return { data: {}, status: 200, statusText: "OK", headers: {}, config };
      },
    });
    expect(capturedHospitalId).toBe(selected.id);

    await expect(
      apiClient.get("/auth/me", {
        adapter: async (config) => {
          throw new AxiosError(
            "Unauthorized",
            AxiosError.ERR_BAD_REQUEST,
            config,
            undefined,
            {
              data: { detail: "Unauthorized" },
              status: 401,
              statusText: "Unauthorized",
              headers: {},
              config,
            },
          );
        },
      }),
    ).rejects.toMatchObject({ status: 401 });

    await apiClient.get("/header-check", {
      adapter: async (config) => {
        capturedHospitalId = (AxiosHeaders.from(config.headers).get("X-Hospital-Id") as string | undefined) ?? null;
        return { data: {}, status: 200, statusText: "OK", headers: {}, config };
      },
    });
    expect(capturedHospitalId).toBeNull();
  });
});

describe("apiClient password change enforcement", () => {
  const assign = vi.fn();
  const originalLocation = window.location;

  beforeEach(() => {
    window.history.pushState({}, "", "/patients?tab=today");
    Object.defineProperty(window, "location", {
      configurable: true,
      value: { ...originalLocation, pathname: "/patients", search: "?tab=today", origin: "http://localhost:3000", assign },
    });
  });

  afterEach(() => {
    Object.defineProperty(window, "location", { configurable: true, value: originalLocation });
    assign.mockReset();
  });

  function forbidden(detail: string) {
    return apiClient.get("/users", {
      adapter: async (config) => {
        throw new AxiosError("Forbidden", AxiosError.ERR_BAD_REQUEST, config, undefined, {
          data: { detail },
          status: 403,
          statusText: "Forbidden",
          headers: {},
          config,
        });
      },
    });
  }

  it("sends the user to the change password screen with a return route", async () => {
    await expect(forbidden(PASSWORD_CHANGE_REQUIRED_DETAIL)).rejects.toMatchObject({ status: 403 });

    expect(assign).toHaveBeenCalledWith("http://localhost:3000/change-password?next=%2Fpatients%3Ftab%3Dtoday");
  });

  it("leaves ordinary permission errors alone", async () => {
    await expect(forbidden("Insufficient permissions")).rejects.toMatchObject({ status: 403 });

    expect(assign).not.toHaveBeenCalled();
  });
});
