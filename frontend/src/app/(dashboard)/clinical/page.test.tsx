import { render, screen } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import ClinicalPage from "@/app/(dashboard)/clinical/page";
import { type SessionUser } from "@/lib/api/auth";
import { ROLES, type Role } from "@/lib/constants/roles";
import { usePatients } from "@/lib/hooks/use-patients";
import { useAuthStore } from "@/store/auth-store";

const usePatientsMock = vi.hoisted(() => vi.fn());

const queryResult = <T,>(data: T) => ({
  data,
  error: null,
  isError: false,
  isLoading: false,
  refetch: vi.fn(),
});

vi.mock("@/i18n", () => ({
  useI18n: () => ({
    t: (key: string) => key,
  }),
}));

vi.mock("@/lib/hooks/use-clinical", () => {
  const result = <T,>(data: T) => ({
    data,
    error: null,
    isError: false,
    isLoading: false,
    refetch: vi.fn(),
  });
  const mutation = () => ({
    isPending: false,
    mutateAsync: vi.fn(),
  });

  return {
    useClinicalDashboard: () =>
      result({
        activeOrders: 0,
        amendedNotes: 0,
        consultRequests: 0,
        dischargePlanning: 0,
        overdueCarePlans: 0,
        unsignedNotes: 0,
      }),
    useClinicalNotes: () => result([]),
    useClinicalOrderQueue: () => result([]),
    useClinicalConsultationQueue: () => result([]),
    useClinicalCarePlans: () => result([]),
    useClinicalDischargeSummaries: () => result([]),
    useCreateClinicalNote: () => mutation(),
    useSignClinicalNote: () => mutation(),
    useCreateClinicalOrder: () => mutation(),
    useClinicalOrderAction: () => mutation(),
    useCreateClinicalCarePlan: () => mutation(),
    useCreateDischargeSummary: () => mutation(),
    useSignDischargeSummary: () => mutation(),
  };
});

vi.mock("@/lib/hooks/use-patients", () => ({
  usePatients: usePatientsMock,
}));

function setUserRole(role: Role) {
  const user: SessionUser = {
    id: `user-${role}`,
    name: role,
    email: `${role}@example.test`,
    role,
    globalRole: role,
    mfaEnabled: false,
  };
  useAuthStore.getState().setUser(user);
}

describe("ClinicalPage patient lookup permissions", () => {
  beforeEach(() => {
    useAuthStore.getState().clear();
    vi.mocked(usePatients).mockReset();
    vi.mocked(usePatients).mockReturnValue(queryResult({ data: [] }) as unknown as ReturnType<typeof usePatients>);
  });

  it("does not fetch patients for limited clinical finance readers", () => {
    setUserRole(ROLES.FINANCE_STAFF);

    render(<ClinicalPage />);

    expect(usePatients).toHaveBeenCalledWith(
      { pageSize: 200, status: "active" },
      { enabled: false },
    );
  });

  it("keeps patient lookup enabled for clinical managers", () => {
    setUserRole(ROLES.DOCTOR);

    render(<ClinicalPage />);

    expect(usePatients).toHaveBeenCalledWith(
      { pageSize: 200, status: "active" },
      { enabled: true },
    );
  });

  it("contains wide clinical tabs in a page-width scroll region", () => {
    setUserRole(ROLES.DOCTOR);

    render(<ClinicalPage />);

    expect(screen.getByTestId("clinical-tabs-scroll")).toHaveClass(
      "max-w-full",
      "overflow-x-auto",
    );
  });
});
