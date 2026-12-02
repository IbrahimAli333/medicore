import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { act, renderHook } from "@testing-library/react";
import { type ReactNode } from "react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { patientsApi } from "@/lib/api/patients";
import { patientKeys, useArchivePatient, useReactivatePatient } from "@/lib/hooks/use-patients";
import { type Paginated } from "@/types/common";
import { type Patient } from "@/types/patient";

function createQueryClient() {
  return new QueryClient({
    defaultOptions: {
      queries: { retry: false },
      mutations: { retry: false },
    },
  });
}

function wrapper(queryClient: QueryClient) {
  return function TestWrapper({ children }: { children: ReactNode }) {
    return <QueryClientProvider client={queryClient}>{children}</QueryClientProvider>;
  };
}

function patient(status: Patient["status"]): Patient {
  return {
    id: "patient-1",
    mrn: "MRN-1",
    firstName: "Ada",
    lastName: "Lovelace",
    dateOfBirth: "1980-01-01",
    sex: "female",
    status,
    registeredAt: "2030-01-01T00:00:00Z",
  };
}

function page(data: Patient[]): Paginated<Patient> {
  return {
    data,
    page: 1,
    pageSize: 25,
    total: data.length,
  };
}

describe("patient lifecycle hooks", () => {
  afterEach(() => {
    vi.restoreAllMocks();
  });

  it("archives through the API and invalidates patient queries", async () => {
    const queryClient = createQueryClient();
    const listKey = patientKeys.list(undefined, { page: 1 });
    const archived = patient("inactive");
    queryClient.setQueryData(listKey, page([patient("active")]));
    vi.spyOn(patientsApi, "archive").mockResolvedValue(archived);

    const { result } = renderHook(() => useArchivePatient(), {
      wrapper: wrapper(queryClient),
    });

    await act(async () => {
      await result.current.mutateAsync("patient-1");
    });

    expect(patientsApi.archive).toHaveBeenCalledWith("patient-1");
    expect(queryClient.getQueryData(patientKeys.detail(undefined, "patient-1"))).toEqual(archived);
    expect(queryClient.getQueryState(listKey)?.isInvalidated).toBe(true);
  });

  it("reactivates through the API and updates the detail cache", async () => {
    const queryClient = createQueryClient();
    const active = patient("active");
    vi.spyOn(patientsApi, "reactivate").mockResolvedValue(active);

    const { result } = renderHook(() => useReactivatePatient(), {
      wrapper: wrapper(queryClient),
    });

    await act(async () => {
      await result.current.mutateAsync("patient-1");
    });

    expect(patientsApi.reactivate).toHaveBeenCalledWith("patient-1");
    expect(queryClient.getQueryData(patientKeys.detail(undefined, "patient-1"))).toEqual(active);
  });
});
