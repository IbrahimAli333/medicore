import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { type ComponentProps, type ReactNode } from "react";
import { describe, expect, it, vi } from "vitest";

import { InvoiceForm } from "@/components/billing/invoice-form";
import { type BillingPriceOption } from "@/types/billing";
import { type Visit } from "@/types/visit";

vi.mock("@/i18n", () => ({
  useI18n: () => ({
    t: (key: string) =>
      ({
        "pages.billing.createInvoice": "Create invoice",
        "billing.invoiceForm.issueDate": "Issue date",
        "billing.invoiceForm.dueDate": "Due date",
        "billing.invoiceForm.unitPrice": "Unit price",
        "billing.invoiceForm.catalogTariff": "Service and tariff",
        "billing.invoiceForm.catalogTariffRequired": "Select a service and tariff",
        "billing.invoiceForm.loadingTariffs": "Loading available tariffs…",
        "billing.invoiceForm.emptyTariffs": "No published tariff is available",
        "billing.invoiceForm.tariffLoadFailed": "Tariffs could not be loaded",
        "billing.invoiceForm.responsibilityExceeds": "Responsibility split cannot exceed line total",
        "billing.invoiceForm.dueBeforeIssue": "Due date cannot be before issue date",
      })[key] ?? key,
  }),
}));

vi.mock("@/components/ui/select", () => ({
  Select: ({
    children,
    value,
    onValueChange,
  }: {
    children: ReactNode;
    value?: string;
    onValueChange: (value: string) => void;
  }) => (
    <select value={value} onChange={(event) => onValueChange(event.target.value)}>
      <option value="" />
      {children}
    </select>
  ),
  SelectContent: ({ children }: { children: ReactNode }) => <>{children}</>,
  SelectItem: ({ children, value }: { children: ReactNode; value: string }) => (
    <option value={value}>{children}</option>
  ),
  SelectTrigger: ({ children }: { children: ReactNode }) => <>{children}</>,
  SelectValue: () => null,
}));

const visits: Visit[] = [
  {
    id: "visit-1",
    encounterNumber: "ENC-1",
    patientId: "patient-1",
    patientName: "Aylin Mammadova",
    patientMrn: "MRN-1",
    type: "outpatient",
    status: "checked_in",
    departmentId: "dept-1",
    departmentName: "Cardiology",
  },
];

const priceOptions: BillingPriceOption[] = [
  {
    catalogItemId: "catalog-1",
    tariffPlanId: "plan-1",
    tariffRateId: "rate-1",
    catalogCode: "CONSULT",
    catalogName: "Consultation",
    revenueCategory: "consultation",
    tariffCode: "SELF-PAY",
    tariffName: "Self pay",
    tariffVersion: 1,
    tariffEffectiveFrom: "2026-01-01T00:00:00Z",
    currency: "AZN",
    unitPrice: 120,
  },
];

function renderInvoiceForm(
  overrides: Partial<ComponentProps<typeof InvoiceForm>> = {},
) {
  const onSubmit = vi.fn().mockResolvedValue(undefined);
  render(
    <InvoiceForm
      visits={visits}
      claims={[]}
      priceOptions={priceOptions}
      onCancel={vi.fn()}
      onSubmit={onSubmit}
      {...overrides}
    />,
  );
  return onSubmit;
}

function selectVisitAndTariff() {
  fireEvent.change(screen.getByRole("option", { name: /ENC-1/ }).parentElement!, {
    target: { value: "visit-1" },
  });
  fireEvent.change(screen.getByRole("option", { name: /CONSULT/ }).parentElement!, {
    target: { value: "catalog-1::plan-1" },
  });
}

describe("InvoiceForm tariff-controlled pricing", () => {
  it("shows only a read-only server-resolved price", async () => {
    renderInvoiceForm();
    selectVisitAndTariff();

    const price = screen.getByLabelText("Unit price") as HTMLInputElement;
    expect(price).toHaveAttribute("readonly");
    await waitFor(() => expect(price.value).toContain("120"));
    expect(screen.getAllByRole("spinbutton")).toHaveLength(3);
  });

  it("submits catalog and tariff identifiers and never submits unitPrice", async () => {
    const onSubmit = renderInvoiceForm();
    selectVisitAndTariff();

    await waitFor(() => expect((screen.getByLabelText("Unit price") as HTMLInputElement).value).toContain("120"));

    fireEvent.click(screen.getByRole("button", { name: "Create invoice" }));

    await waitFor(() => expect(onSubmit).toHaveBeenCalledTimes(1));
    const payload = onSubmit.mock.calls[0]![1];
    expect(payload.lineItems[0]).toMatchObject({
      visitId: "visit-1",
      serviceCatalogItemId: "catalog-1",
      tariffPlanId: "plan-1",
      quantity: 1,
    });
    expect(payload.lineItems[0]).not.toHaveProperty("unitPrice");
    expect(payload.lineItems[0]).not.toHaveProperty("serviceCode");
    expect(payload.lineItems[0]).not.toHaveProperty("description");
  });

  it("reloads and clears the server price when the service date changes", async () => {
    const today = localDateInputValue();
    const futureOption = { ...priceOptions[0]!, tariffRateId: "rate-2", unitPrice: 150 };
    const onLoadPriceOptions = vi.fn().mockResolvedValue([futureOption]);
    renderInvoiceForm({ priceOptionsServiceDate: today, onLoadPriceOptions });
    selectVisitAndTariff();

    expect((screen.getByLabelText("Unit price") as HTMLInputElement).value).toContain("120");
    fireEvent.change(screen.getAllByDisplayValue(today)[1]!, { target: { value: "2030-01-01" } });

    expect(onLoadPriceOptions).toHaveBeenCalledWith("2030-01-01");
    await waitFor(() => expect(screen.getByRole("option", { name: /CONSULT/ })).toBeInTheDocument());
    expect((screen.getByLabelText("Unit price") as HTMLInputElement).value).toBe("—");

    fireEvent.change(screen.getByRole("option", { name: /CONSULT/ }).parentElement!, {
      target: { value: "catalog-1::plan-1" },
    });
    await waitFor(() => expect((screen.getByLabelText("Unit price") as HTMLInputElement).value).toContain("150"));
  });

  it("handles loading, empty, and tariff-resolution error states", () => {
    const { rerender } = render(
      <InvoiceForm
        visits={visits}
        claims={[]}
        priceOptions={[]}
        pricesLoading
        onCancel={vi.fn()}
        onSubmit={vi.fn()}
      />,
    );
    expect(screen.getByText("Loading available tariffs…")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Create invoice" })).toBeDisabled();

    rerender(
      <InvoiceForm
        visits={visits}
        claims={[]}
        priceOptions={[]}
        onCancel={vi.fn()}
        onSubmit={vi.fn()}
      />,
    );
    expect(screen.getByText("No published tariff is available")).toBeInTheDocument();

    rerender(
      <InvoiceForm
        visits={visits}
        claims={[]}
        priceOptions={[]}
        pricesError="Rate expired"
        onCancel={vi.fn()}
        onSubmit={vi.fn()}
      />,
    );
    expect(screen.getByRole("alert")).toHaveTextContent("Tariffs could not be loaded: Rate expired");
  });
});

function localDateInputValue(): string {
  const today = new Date();
  today.setMinutes(today.getMinutes() - today.getTimezoneOffset());
  return today.toISOString().slice(0, 10);
}
