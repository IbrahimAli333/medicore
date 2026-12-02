import { fireEvent, render, screen } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import InsuranceClaimDetailPage from "@/app/(dashboard)/insurance/claims/[id]/page";
import { type SessionUser } from "@/lib/api/auth";
import { ROLES, type Role } from "@/lib/constants/roles";
import {
  useInsuranceAuditEvents,
  useInsuranceClaim,
  useSubmitInsuranceClaim,
  useUpdateInsuranceClaimStatus,
} from "@/lib/hooks/use-insurance";
import { useAuthStore } from "@/store/auth-store";
import {
  type Claim,
  type ClaimStatus,
  type ClaimStatusPayload,
} from "@/types/insurance";

const UUID_PATTERN = /\b[0-9a-f]{8}-[0-9a-f]{4}-[1-5][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}\b/i;

const useInsuranceClaimMock = vi.hoisted(() => vi.fn());
const useInsuranceAuditEventsMock = vi.hoisted(() => vi.fn());
const useSubmitInsuranceClaimMock = vi.hoisted(() => vi.fn());
const useUpdateInsuranceClaimStatusMock = vi.hoisted(() => vi.fn());

vi.mock("next/navigation", () => ({
  useParams: () => ({ id: "claim-1" }),
}));

vi.mock("@/i18n", () => ({
  useI18n: () => ({
    t: (key: string) => key,
  }),
}));

vi.mock("@/components/insurance/adjudication-dialog", () => ({
  AdjudicationDialog: ({
    open,
    nextStatus,
    onConfirm,
  }: {
    open: boolean;
    nextStatus: ClaimStatus | null;
    onConfirm: (payload: ClaimStatusPayload) => void | Promise<void>;
  }) =>
    open ? (
      <div role="dialog">
        <button
          type="button"
          onClick={() => {
            if (nextStatus) void onConfirm({ status: nextStatus });
          }}
        >
          Confirm adjudication
        </button>
      </div>
    ) : null,
}));

vi.mock("@/components/shared/confirm-dialog", () => ({
  ConfirmDialog: ({
    open,
    confirmLabel,
    onConfirm,
  }: {
    open: boolean;
    confirmLabel?: string;
    onConfirm: () => void | Promise<void>;
  }) =>
    open ? (
      <div role="dialog">
        <button type="button" onClick={() => void onConfirm()}>
          {confirmLabel ?? "Confirm"}
        </button>
      </div>
    ) : null,
}));

vi.mock("@/lib/hooks/use-insurance", () => ({
  useInsuranceAuditEvents: useInsuranceAuditEventsMock,
  useInsuranceClaim: useInsuranceClaimMock,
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
    pageSize: 20,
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

const baseClaim = {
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
  diagnosisCode: "I10",
  procedureCode: "99213",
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

function claimWithStatus(status: ClaimStatus): Claim {
  return { ...baseClaim, status };
}

function renderDetail({
  role,
  claim = baseClaim,
}: {
  role: Role;
  claim?: Claim;
}) {
  setUserRole(role);
  useInsuranceClaimMock.mockReturnValue(queryResult(claim));
  return render(<InsuranceClaimDetailPage />);
}

describe("InsuranceClaimDetailPage claim workflow actions", () => {
  beforeEach(() => {
    useAuthStore.getState().clear();
    vi.mocked(useInsuranceClaim).mockReset();
    vi.mocked(useInsuranceAuditEvents).mockReset();
    vi.mocked(useSubmitInsuranceClaim).mockReset();
    vi.mocked(useUpdateInsuranceClaimStatus).mockReset();

    useInsuranceAuditEventsMock.mockReturnValue(queryResult(paginated([])));
    useSubmitInsuranceClaimMock.mockReturnValue({
      isPending: false,
      mutateAsync: vi.fn(),
    });
    useUpdateInsuranceClaimStatusMock.mockReturnValue({
      isPending: false,
      mutateAsync: vi.fn(),
    });
  });

  it("hides submit actions from insurance managers without CLAIM_SUBMIT", () => {
    renderDetail({ role: ROLES.FINANCE_STAFF, claim: claimWithStatus("pending") });

    expect(screen.queryByRole("button", { name: "pages.insurance.claims.submit" })).not.toBeInTheDocument();
    expect(screen.getAllByText("CLM-1").length).toBeGreaterThan(0);
  });

  it("shows and uses submit for roles with CLAIM_SUBMIT", () => {
    const submit = vi.fn().mockResolvedValue(undefined);
    useSubmitInsuranceClaimMock.mockReturnValue({
      isPending: false,
      mutateAsync: submit,
    });

    renderDetail({ role: ROLES.BILLING_OFFICER, claim: claimWithStatus("pending") });

    fireEvent.click(screen.getByRole("button", { name: "pages.insurance.claims.submit" }));
    fireEvent.click(screen.getByRole("button", { name: "pages.insurance.claims.submitToPayer" }));

    expect(submit).toHaveBeenCalledWith("claim-1");
  });

  it("shows adjudication actions only to roles with CLAIM_SUBMIT", () => {
    renderDetail({ role: ROLES.FINANCE_STAFF, claim: claimWithStatus("submitted") });

    expect(screen.queryByRole("button", { name: "pages.insurance.status.partial" })).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "pages.insurance.claims.approve" })).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "pages.insurance.claims.deny" })).not.toBeInTheDocument();
  });

  it("lets roles with CLAIM_SUBMIT adjudicate submitted claims", () => {
    const updateStatus = vi.fn().mockResolvedValue(undefined);
    useUpdateInsuranceClaimStatusMock.mockReturnValue({
      isPending: false,
      mutateAsync: updateStatus,
    });

    renderDetail({ role: ROLES.INSURANCE_OFFICER, claim: claimWithStatus("submitted") });

    fireEvent.click(screen.getByRole("button", { name: "pages.insurance.claims.approve" }));
    fireEvent.click(screen.getByRole("button", { name: "Confirm adjudication" }));

    expect(updateStatus).toHaveBeenCalledWith({
      id: "claim-1",
      payload: { status: "approved" },
    });
  });

  it("shows human workflow references and audit actors without rendering UUID text", () => {
    useInsuranceAuditEventsMock.mockReturnValue(
      queryResult(
        paginated([
          {
            id: "cdb66840-0dfa-465e-b75c-d07ae75bb212",
            entityType: "claim",
            entityId: "24ea0c25-e01b-4c9c-9ca6-570188c42b11",
            action: "claim.created",
            actorName: "Ethan Patel",
            createdAt: "2026-08-11T09:00:00Z",
          },
        ]),
      ),
    );
    const claim: Claim = {
      ...baseClaim,
      id: "24ea0c25-e01b-4c9c-9ca6-570188c42b11",
      appointmentId: "5ed7c1d1-f3e8-408b-bc7c-545654ab8027",
      appointmentReference: "APT-20260803-SYN-PILOT-001",
      visitId: "93f764e3-9b94-4593-9967-d74ee25a446b",
      visitReference: "VIS-20260803-SYN-PILOT-001",
      authorizationId: "fb9639c4-57f3-463e-a5ea-589e32b60dd3",
      authorizationNumber: "AUTH-20260811-001",
    };

    const { container } = renderDetail({ role: ROLES.INSURANCE_OFFICER, claim });

    expect(screen.getByText("APT-20260803-SYN-PILOT-001")).toBeInTheDocument();
    expect(screen.getByText("VIS-20260803-SYN-PILOT-001")).toBeInTheDocument();
    expect(screen.getByText("AUTH-20260811-001")).toBeInTheDocument();
    expect(screen.getByText(/Ethan Patel/)).toBeInTheDocument();
    expect(container.textContent).not.toMatch(UUID_PATTERN);
  });

  it.each(["approved", "partially_approved", "denied"] as const)(
    "hides status rollback actions for terminal %s claims",
    (status) => {
      renderDetail({ role: ROLES.BILLING_OFFICER, claim: claimWithStatus(status) });

      expect(screen.queryByRole("button", { name: "pages.insurance.claims.submit" })).not.toBeInTheDocument();
      expect(screen.queryByRole("button", { name: "pages.insurance.status.partial" })).not.toBeInTheDocument();
      expect(screen.queryByRole("button", { name: "pages.insurance.claims.approve" })).not.toBeInTheDocument();
      expect(screen.queryByRole("button", { name: "pages.insurance.claims.deny" })).not.toBeInTheDocument();
      expect(screen.queryByRole("button", { name: "Reopen" })).not.toBeInTheDocument();
      expect(screen.queryByRole("button", { name: "Reopen claim" })).not.toBeInTheDocument();
    },
  );
});
