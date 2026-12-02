import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import { PaymentForm } from "@/components/billing/payment-form";

vi.mock("@/i18n", () => ({
  useI18n: () => ({
    t: (key: string) =>
      ({
        "billing.paymentForm.amount": "Amount",
        "billing.paymentForm.amountRequired": "Amount is required",
        "billing.paymentForm.amountGreaterThanZero": "Amount must be greater than zero",
        "billing.paymentForm.amountExceedsBalance": "Amount cannot exceed the outstanding balance",
        "billing.paymentForm.submit": "Post payment",
      })[key] ?? key,
  }),
}));

function renderForm(onSubmit = vi.fn().mockResolvedValue(undefined)) {
  render(<PaymentForm maxAmount={60} onCancel={vi.fn()} onSubmit={onSubmit} />);
  return onSubmit;
}

function submitWithAmount(amount: string) {
  fireEvent.change(screen.getByLabelText(/Amount/), { target: { value: amount } });
  fireEvent.submit(screen.getByLabelText(/Amount/).closest("form")!);
}

describe("PaymentForm", () => {
  it("blocks an amount above the outstanding balance with a translated message", async () => {
    const onSubmit = renderForm();

    submitWithAmount("60.01");

    expect(await screen.findByText("Amount cannot exceed the outstanding balance")).toBeInTheDocument();
    expect(onSubmit).not.toHaveBeenCalled();
  });

  it("posts the full outstanding balance", async () => {
    const onSubmit = renderForm();

    submitWithAmount("60");

    await waitFor(() => expect(onSubmit).toHaveBeenCalledTimes(1));
    expect(onSubmit).toHaveBeenCalledWith(expect.objectContaining({ amount: 60, paymentMethod: "card" }));
  });
});

describe("PaymentForm remittances", () => {
  it("limits insurer remittances by the insurance share, not the patient balance", async () => {
    const onSubmit = vi.fn().mockResolvedValue(undefined);
    render(<PaymentForm maxAmount={0} maxInsuranceAmount={90} onCancel={vi.fn()} onSubmit={onSubmit} />);

    submitWithAmount("90");
    await waitFor(() => expect(onSubmit).toHaveBeenCalledTimes(1));
    expect(onSubmit).toHaveBeenCalledWith(expect.objectContaining({ amount: 90, paymentMethod: "insurance_remittance" }));

    submitWithAmount("90.01");
    expect(await screen.findByText("billing.paymentForm.amountExceedsInsuranceShare")).toBeInTheDocument();
    expect(onSubmit).toHaveBeenCalledTimes(1);
  });
});
