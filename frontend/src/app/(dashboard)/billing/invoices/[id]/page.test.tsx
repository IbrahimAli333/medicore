import { render, screen } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import BillingInvoiceDetailPage from "@/app/(dashboard)/billing/invoices/[id]/page";
import {
  useBillingAuditEvents,
  useBillingInvoice,
  useIssueBillingInvoice,
  useRecordBillingPayment,
  useRefundBillingPayment,
  useVoidBillingInvoice,
  useVoidBillingPayment,
} from "@/lib/hooks/use-billing";

const UUID_PATTERN = /\b[0-9a-f]{8}-[0-9a-f]{4}-[1-5][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}\b/i;
const useBillingInvoiceMock = vi.hoisted(() => vi.fn());
const useBillingAuditEventsMock = vi.hoisted(() => vi.fn());

vi.mock("next/navigation", () => ({
  useParams: () => ({ id: "5435aa5e-ed03-49bd-8e7d-e9038dbe070c" }),
}));

vi.mock("@/i18n", () => ({
  useI18n: () => ({ t: (key: string) => key }),
}));

vi.mock("@/lib/hooks/use-billing", () => ({
  useBillingAuditEvents: useBillingAuditEventsMock,
  useBillingInvoice: useBillingInvoiceMock,
  useIssueBillingInvoice: vi.fn(),
  useRecordBillingPayment: vi.fn(),
  useRefundBillingPayment: vi.fn(),
  useVoidBillingInvoice: vi.fn(),
  useVoidBillingPayment: vi.fn(),
}));

function queryResult<T>(data: T) {
  return { data, error: null, isError: false, isLoading: false, refetch: vi.fn() };
}

describe("BillingInvoiceDetailPage identifiers", () => {
  beforeEach(() => {
    vi.mocked(useBillingInvoice).mockReset();
    vi.mocked(useBillingAuditEvents).mockReset();
    for (const hook of [
      useIssueBillingInvoice,
      useRecordBillingPayment,
      useRefundBillingPayment,
      useVoidBillingInvoice,
      useVoidBillingPayment,
    ]) {
      vi.mocked(hook).mockReturnValue({ isPending: false, mutateAsync: vi.fn() } as never);
    }
  });

  it("shows business references and audit actors without rendering UUID text", () => {
    useBillingInvoiceMock.mockReturnValue(
      queryResult({
        id: "5435aa5e-ed03-49bd-8e7d-e9038dbe070c",
        invoiceNumber: "INV-20260811-A1B2C3",
        patientId: "f6caef47-2cc8-44de-8506-24315af72832",
        patientName: "Aysel Aliyeva",
        patientMrn: "SYN-PILOT-001",
        visitId: "93f764e3-9b94-4593-9967-d74ee25a446b",
        visitReference: "VIS-20260803-SYN-PILOT-001",
        visitType: "outpatient",
        claimNumber: "CLM-20260811-9AB054",
        claimStatus: "approved",
        status: "issued",
        issueDate: "2026-08-11",
        subtotalAmount: 100,
        insuranceResponsibilityAmount: 80,
        patientResponsibilityAmount: 20,
        paidAmount: 0,
        refundedAmount: 0,
        balanceAmount: 100,
        createdAt: "2026-08-11T09:00:00Z",
        updatedAt: "2026-08-11T09:00:00Z",
        lineItems: [],
        payments: [],
      }),
    );
    useBillingAuditEventsMock.mockReturnValue(
      queryResult({
        data: [
          {
            id: "694a3b7b-6262-4b3f-9de1-2ddff27ed3f3",
            entityType: "invoice",
            entityId: "5435aa5e-ed03-49bd-8e7d-e9038dbe070c",
            action: "invoice.created",
            actorName: "Amara Johnson",
            createdAt: "2026-08-11T09:00:00Z",
          },
        ],
        page: 1,
        pageSize: 25,
        total: 1,
      }),
    );

    const { container } = render(<BillingInvoiceDetailPage />);

    expect(screen.getAllByText("INV-20260811-A1B2C3").length).toBeGreaterThan(0);
    expect(screen.getByText("VIS-20260803-SYN-PILOT-001")).toBeInTheDocument();
    expect(screen.getByText("CLM-20260811-9AB054")).toBeInTheDocument();
    expect(screen.getByText(/Amara Johnson/)).toBeInTheDocument();
    expect(container.textContent).not.toMatch(UUID_PATTERN);
  });
});
