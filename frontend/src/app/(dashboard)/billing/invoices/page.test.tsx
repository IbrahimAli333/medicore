import { fireEvent, render, screen } from "@testing-library/react";
import { type ReactNode } from "react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import BillingInvoicesPage from "@/app/(dashboard)/billing/invoices/page";
import { type SessionUser } from "@/lib/api/auth";
import { ROLES, type Role } from "@/lib/constants/roles";
import { useBillingInvoices, useBillingPriceOptions, useCreateInvoiceFromVisit } from "@/lib/hooks/use-billing";
import { useInsuranceClaims } from "@/lib/hooks/use-insurance";
import { useVisits } from "@/lib/hooks/use-visits";
import { useAuthStore } from "@/store/auth-store";

const replaceMock = vi.hoisted(() => vi.fn());
const useBillingInvoicesMock = vi.hoisted(() => vi.fn());
const useCreateInvoiceFromVisitMock = vi.hoisted(() => vi.fn());
const useBillingPriceOptionsMock = vi.hoisted(() => vi.fn());
const useInsuranceClaimsMock = vi.hoisted(() => vi.fn());
const useVisitsMock = vi.hoisted(() => vi.fn());

vi.mock("next/navigation", () => ({
  usePathname: () => "/billing/invoices",
  useRouter: () => ({
    replace: replaceMock,
  }),
  useSearchParams: () => new URLSearchParams(),
}));

vi.mock("@/i18n", () => ({
  useI18n: () => ({
    t: (key: string) =>
      ({
        "pages.billing.createInvoice": "Create invoice",
        "pages.billing.invoices.visitLookupUnavailable": "Visit lookup unavailable",
      })[key] ?? key,
  }),
}));

vi.mock("@/components/billing/invoice-form", () => ({
  InvoiceForm: () => <div>Invoice form</div>,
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

vi.mock("@/lib/hooks/use-billing", () => ({
  useBillingInvoices: useBillingInvoicesMock,
  useCreateInvoiceFromVisit: useCreateInvoiceFromVisitMock,
  useBillingPriceOptions: useBillingPriceOptionsMock,
}));

vi.mock("@/lib/hooks/use-insurance", () => ({
  useInsuranceClaims: useInsuranceClaimsMock,
}));

vi.mock("@/lib/hooks/use-visits", () => ({
  useVisits: useVisitsMock,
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

describe("BillingInvoicesPage lookup gates", () => {
  beforeEach(() => {
    replaceMock.mockReset();
    useAuthStore.getState().clear();
    vi.mocked(useBillingInvoices).mockReset();
    vi.mocked(useCreateInvoiceFromVisit).mockReset();
    vi.mocked(useBillingPriceOptions).mockReset();
    vi.mocked(useInsuranceClaims).mockReset();
    vi.mocked(useVisits).mockReset();

    useBillingInvoicesMock.mockReturnValue(queryResult(paginated([])));
    useInsuranceClaimsMock.mockReturnValue(queryResult(paginated([])));
    useVisitsMock.mockReturnValue(queryResult(paginated([])));
    useCreateInvoiceFromVisitMock.mockReturnValue({
      isPending: false,
      mutateAsync: vi.fn(),
    });
    useBillingPriceOptionsMock.mockReturnValue(queryResult([]));
  });

  it("does not enable visit lookup for billing users without visit permissions", () => {
    setUserRole(ROLES.FINANCE_STAFF);

    render(<BillingInvoicesPage />);

    expect(useVisits).toHaveBeenCalledWith(
      { page: 1, pageSize: 200 },
      { enabled: false },
    );

    fireEvent.click(screen.getByRole("button", { name: "Create invoice" }));

    expect(screen.getByText("Visit lookup unavailable")).toBeInTheDocument();
  });
});
