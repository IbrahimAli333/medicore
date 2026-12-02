import { fireEvent, render, screen } from "@testing-library/react";
import { type ReactNode } from "react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import ClaimsPage from "@/app/(dashboard)/insurance/claims/page";
import { type SessionUser } from "@/lib/api/auth";
import { ROLES, type Role } from "@/lib/constants/roles";
import { useAppointments } from "@/lib/hooks/use-appointments";
import {
  useCreateInsuranceClaim,
  useInsuranceClaims,
  useInsurancePolicies,
  useInsuranceProviders,
  useSubmitInsuranceClaim,
  useUpdateInsuranceClaimStatus,
} from "@/lib/hooks/use-insurance";
import { useVisits } from "@/lib/hooks/use-visits";
import { useAuthStore } from "@/store/auth-store";
import { type Claim, type ClaimStatus } from "@/types/insurance";

const pushMock = vi.hoisted(() => vi.fn());
const replaceMock = vi.hoisted(() => vi.fn());
const useAppointmentsMock = vi.hoisted(() => vi.fn());
const useVisitsMock = vi.hoisted(() => vi.fn());
const useInsuranceClaimsMock = vi.hoisted(() => vi.fn());
const useInsurancePoliciesMock = vi.hoisted(() => vi.fn());
const useInsuranceProvidersMock = vi.hoisted(() => vi.fn());
const useCreateInsuranceClaimMock = vi.hoisted(() => vi.fn());
const useSubmitInsuranceClaimMock = vi.hoisted(() => vi.fn());
const useUpdateInsuranceClaimStatusMock = vi.hoisted(() => vi.fn());

vi.mock("next/navigation", () => ({
  usePathname: () => "/insurance/claims",
  useRouter: () => ({
    push: pushMock,
    replace: replaceMock,
  }),
  useSearchParams: () => new URLSearchParams(),
}));

vi.mock("@/i18n", () => ({
  useI18n: () => ({
    t: (key: string) => key,
  }),
}));

vi.mock("@/components/insurance/claim-form", () => ({
  ClaimForm: () => <div>Claim form</div>,
}));

vi.mock("@/components/shared/data-table", () => ({
  DataTable: ({
    columns,
    rows,
    emptyAction,
  }: {
    columns: Array<{ key: string; cell: (row: Claim) => ReactNode }>;
    rows: Claim[];
    emptyAction?: ReactNode;
  }) => (
    <div>
      {rows.length === 0 ? emptyAction : null}
      {rows.map((row) => (
        <div key={row.id}>
          {columns.map((column) => (
            <div key={column.key}>{column.cell(row)}</div>
          ))}
        </div>
      ))}
    </div>
  ),
}));

vi.mock("@/components/shared/row-actions", () => ({
  RowActions: ({
    actions,
  }: {
    actions: Array<"separator" | { id: string; label: string }>;
  }) => (
    <div>
      {actions.map((action, index) =>
        action === "separator" ? null : (
          <button key={`${action.id}-${index}`} type="button">
            {action.label}
          </button>
        ),
      )}
    </div>
  ),
}));

vi.mock("@/components/ui/sheet", () => ({
  Sheet: ({ open, children }: { open: boolean; children: ReactNode }) =>
    open ? <div>{children}</div> : null,
  SheetBody: ({ children }: { children: ReactNode }) => <div>{children}</div>,
  SheetContent: ({ children }: { children: ReactNode }) => <div>{children}</div>,
  SheetDescription: ({ children }: { children: ReactNode }) => <p>{children}</p>,
  SheetHeader: ({ children }: { children: ReactNode }) => <div>{children}</div>,
  SheetTitle: ({ children }: { children: ReactNode }) => <h2>{children}</h2>,
}));

vi.mock("@/lib/hooks/use-appointments", () => ({
  useAppointments: useAppointmentsMock,
}));

vi.mock("@/lib/hooks/use-visits", () => ({
  useVisits: useVisitsMock,
}));

vi.mock("@/lib/hooks/use-insurance", () => ({
  useInsuranceClaims: useInsuranceClaimsMock,
  useInsurancePolicies: useInsurancePoliciesMock,
  useInsuranceProviders: useInsuranceProvidersMock,
  useCreateInsuranceClaim: useCreateInsuranceClaimMock,
  useSubmitInsuranceClaim: useSubmitInsuranceClaimMock,
  useUpdateInsuranceClaimStatus: useUpdateInsuranceClaimStatusMock,
}));

function queryResult<T>(data: T) {
  return {
    data,
    error: null,
    isError: false,
    isLoading: false,
    refetch: vi.fn(),
  };
}

function paginated<T>(data: T[]) {
  return {
    data,
    page: 1,
    pageSize: 25,
    total: data.length,
  };
}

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

const pendingClaim = {
  id: "claim-1",
  claimNumber: "CLM-1",
  patientId: "patient-1",
  patientName: "Mina Aliyeva",
  patientMrn: "MRN-1",
  policyId: "policy-1",
  providerId: "provider-1",
  providerName: "AzHealth",
  payerId: "PAYER-1",
  status: "pending",
  serviceDate: "2026-06-07",
  billedAmount: 100,
  allowedAmount: 80,
  payerPaidAmount: 0,
  patientResponsibilityAmount: 0,
  deductibleAmount: 0,
  copayAmount: 0,
  coinsuranceAmount: 0,
  createdAt: "2026-06-07T00:00:00.000Z",
  updatedAt: "2026-06-07T00:00:00.000Z",
} as Claim;

function claimWithStatus(status: ClaimStatus, index: number): Claim {
  return {
    ...pendingClaim,
    id: `claim-${index}`,
    claimNumber: `CLM-${index}`,
    status,
  };
}

describe("ClaimsPage role and lookup gates", () => {
  beforeEach(() => {
    pushMock.mockReset();
    replaceMock.mockReset();
    useAuthStore.getState().clear();
    vi.mocked(useAppointments).mockReset();
    vi.mocked(useVisits).mockReset();
    vi.mocked(useInsuranceClaims).mockReset();
    vi.mocked(useInsurancePolicies).mockReset();
    vi.mocked(useInsuranceProviders).mockReset();
    vi.mocked(useCreateInsuranceClaim).mockReset();
    vi.mocked(useSubmitInsuranceClaim).mockReset();
    vi.mocked(useUpdateInsuranceClaimStatus).mockReset();

    useAppointmentsMock.mockReturnValue(queryResult(paginated([])));
    useVisitsMock.mockReturnValue(queryResult(paginated([])));
    useInsuranceClaimsMock.mockReturnValue(queryResult(paginated([pendingClaim])));
    useInsurancePoliciesMock.mockReturnValue(queryResult(paginated([])));
    useInsuranceProvidersMock.mockReturnValue(queryResult(paginated([])));
    useCreateInsuranceClaimMock.mockReturnValue({ isPending: false, mutateAsync: vi.fn() });
    useSubmitInsuranceClaimMock.mockReturnValue({ isPending: false, mutateAsync: vi.fn() });
    useUpdateInsuranceClaimStatusMock.mockReturnValue({ isPending: false, mutateAsync: vi.fn() });
  });

  it("does not enable appointment or visit lookups for insurance managers without those permissions", () => {
    setUserRole(ROLES.FINANCE_STAFF);

    render(<ClaimsPage />);

    expect(useAppointments).toHaveBeenCalledWith(
      { page: 1, pageSize: 200 },
      { enabled: false },
    );
    expect(useVisits).toHaveBeenCalledWith(
      { page: 1, pageSize: 200 },
      { enabled: false },
    );
    expect(screen.queryByText("pages.insurance.claims.submitToPayer")).not.toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: "pages.insurance.newClaim" }));

    expect(screen.getByText("pages.insurance.claims.appointmentLookupUnavailable")).toBeInTheDocument();
    expect(screen.getByText("pages.insurance.claims.visitLookupUnavailable")).toBeInTheDocument();
  });

  it("shows submit actions for roles with CLAIM_SUBMIT even without broad insurance manage", () => {
    setUserRole(ROLES.BILLING_OFFICER);

    render(<ClaimsPage />);

    expect(screen.queryByRole("button", { name: "pages.insurance.newClaim" })).not.toBeInTheDocument();
    expect(screen.getByText("pages.insurance.claims.submitToPayer")).toBeInTheDocument();
  });

  it("keeps row workflow actions aligned with backend claim transitions", () => {
    useInsuranceClaimsMock.mockReturnValue(
      queryResult(
        paginated([
          claimWithStatus("pending", 1),
          claimWithStatus("submitted", 2),
          claimWithStatus("approved", 3),
          claimWithStatus("partially_approved", 4),
          claimWithStatus("denied", 5),
        ]),
      ),
    );
    setUserRole(ROLES.BILLING_OFFICER);

    render(<ClaimsPage />);

    expect(screen.getByRole("button", { name: "pages.insurance.claims.submitToPayer" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "pages.insurance.claims.approveEllipsis" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "pages.insurance.claims.partiallyApproveEllipsis" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "pages.insurance.claims.denyEllipsis" })).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Reopen / void posting" })).not.toBeInTheDocument();
  });
});
