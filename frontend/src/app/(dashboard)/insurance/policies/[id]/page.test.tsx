import { render, screen } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import InsurancePolicyDetailPage from "@/app/(dashboard)/insurance/policies/[id]/page";
import { type SessionUser } from "@/lib/api/auth";
import { ROLES } from "@/lib/constants/roles";
import { useAppointments } from "@/lib/hooks/use-appointments";
import { useVisits } from "@/lib/hooks/use-visits";
import { useAuthStore } from "@/store/auth-store";
import { type InsurancePolicy } from "@/types/insurance";
import { type InsuranceAuthorization } from "@/types/insurance";

const mocks = vi.hoisted(() => ({
  appointments: vi.fn(),
  authorizations: vi.fn(),
  createAuthorization: vi.fn(),
  patients: vi.fn(),
  policy: vi.fn(),
  providers: vi.fn(),
  updatePolicy: vi.fn(),
  verifyEligibility: vi.fn(),
  visits: vi.fn(),
}));

vi.mock("next/navigation", () => ({ useParams: () => ({ id: "policy-1" }) }));
vi.mock("@/i18n", () => ({ useI18n: () => ({ t: (key: string) => key }) }));
vi.mock("@/lib/hooks/use-appointments", () => ({ useAppointments: mocks.appointments }));
vi.mock("@/lib/hooks/use-visits", () => ({ useVisits: mocks.visits }));
vi.mock("@/lib/hooks/use-patients", () => ({ usePatients: mocks.patients }));
vi.mock("@/lib/hooks/use-insurance", () => ({
  useCreateInsuranceAuthorization: mocks.createAuthorization,
  useInsuranceAuthorizations: mocks.authorizations,
  useInsurancePolicy: mocks.policy,
  useInsuranceProviders: mocks.providers,
  useUpdateInsurancePolicy: mocks.updatePolicy,
  useVerifyInsuranceEligibility: mocks.verifyEligibility,
}));

function queryResult<T>(data: T) {
  return { data, error: null, isError: false, isLoading: false, refetch: vi.fn() };
}

const policy: InsurancePolicy = {
  id: "policy-1",
  patientId: "patient-1",
  patientName: "Mina Aliyeva",
  patientMrn: "SYN-PILOT-001",
  providerId: "provider-1",
  providerName: "AzHealth",
  payerId: "AZH",
  planName: "Pilot Plan",
  policyNumber: "POL-1",
  coverageStart: "2026-01-01",
  isPrimary: true,
  status: "active",
  eligibilityStatus: "eligible",
  createdAt: "2026-01-01T00:00:00Z",
  updatedAt: "2026-01-01T00:00:00Z",
};

describe("InsurancePolicyDetailPage lookup authorization", () => {
  beforeEach(() => {
    useAuthStore.getState().clear();
    Object.values(mocks).forEach((mock) => mock.mockReset());
    const user: SessionUser = {
      id: "insurance-user",
      name: "Insurance Officer",
      email: "insurance@example.test",
      role: ROLES.INSURANCE_OFFICER,
      globalRole: ROLES.INSURANCE_OFFICER,
      mfaEnabled: false,
    };
    useAuthStore.getState().setUser(user);
    mocks.policy.mockReturnValue(queryResult(policy));
    mocks.authorizations.mockReturnValue(queryResult({ data: [], page: 1, pageSize: 50, total: 0 }));
    mocks.providers.mockReturnValue(queryResult({ data: [], page: 1, pageSize: 200, total: 0 }));
    mocks.patients.mockReturnValue(queryResult({ data: [], page: 1, pageSize: 200, total: 0 }));
    mocks.appointments.mockReturnValue(queryResult({ data: [], page: 1, pageSize: 100, total: 0 }));
    mocks.visits.mockReturnValue(queryResult({ data: [], page: 1, pageSize: 100, total: 0 }));
    mocks.createAuthorization.mockReturnValue({ isPending: false, mutateAsync: vi.fn() });
    mocks.updatePolicy.mockReturnValue({ isPending: false, mutateAsync: vi.fn() });
    mocks.verifyEligibility.mockReturnValue({ isPending: false, mutateAsync: vi.fn() });
  });

  it("does not enable broad appointment or visit lookups for an insurance officer", () => {
    render(<InsurancePolicyDetailPage />);

    expect(useAppointments).toHaveBeenCalledWith(
      { page: 1, pageSize: 100, patientId: "patient-1" },
      { enabled: false },
    );
    expect(useVisits).toHaveBeenCalledWith(
      { page: 1, pageSize: 100, patientId: "patient-1" },
      { enabled: false },
    );
    expect(screen.getAllByText(/Mina Aliyeva/).length).toBeGreaterThan(0);
  });

  it("shows the human visit reference and never renders the raw visit UUID", () => {
    const visitId = "5ed7c1d1-f3e8-408b-bc7c-545654ab8027";
    const authorization: InsuranceAuthorization = {
      id: "authorization-1",
      policyId: "policy-1",
      patientId: "patient-1",
      patientName: "Mina Aliyeva",
      patientMrn: "SYN-PILOT-001",
      visitId,
      visitReference: "VIS-20260807-SYN-PILOT-001",
      serviceType: "MRI",
      status: "approved",
      createdAt: "2026-08-07T00:00:00Z",
      updatedAt: "2026-08-07T00:00:00Z",
    };
    mocks.authorizations.mockReturnValue(queryResult({ data: [authorization], page: 1, pageSize: 50, total: 1 }));

    render(<InsurancePolicyDetailPage />);

    expect(screen.getByText("VIS-20260807-SYN-PILOT-001")).toBeInTheDocument();
    expect(screen.queryByText(visitId)).not.toBeInTheDocument();
  });
});
