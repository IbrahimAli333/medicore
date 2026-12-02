import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { type ReactNode } from "react";
import { describe, expect, it, vi } from "vitest";

import { ClaimForm } from "@/components/insurance/claim-form";
import { type InsurancePolicy } from "@/types/insurance";

vi.mock("@/i18n", () => ({
  useI18n: () => ({
    t: (key: string) =>
      ({
        "insurance.claimForm.patientPolicy": "Patient policy",
        "insurance.claimForm.selectActivePolicy": "Select active policy",
        "insurance.claimForm.policyRequired": "Policy is required",
        "insurance.claimForm.patientRequired": "Patient is required",
        "insurance.claimForm.appointment": "Appointment",
        "insurance.claimForm.optionalAppointment": "Optional appointment",
        "insurance.claimForm.noAppointment": "No appointment",
        "insurance.claimForm.visit": "Visit",
        "insurance.claimForm.optionalVisit": "Optional visit",
        "insurance.claimForm.noVisit": "No visit",
        "insurance.claimForm.serviceDate": "Service date",
        "insurance.claimForm.diagnosisCode": "Diagnosis code",
        "insurance.claimForm.procedureCode": "Procedure code",
        "insurance.claimForm.billedAmount": "Billed amount",
        "insurance.claimForm.billedAmountRequired": "Billed amount is required",
        "insurance.claimForm.billedAmountPositive": "Billed amount must be greater than zero",
        "insurance.claimForm.allowedAmount": "Allowed amount",
        "insurance.claimForm.allowedExceedsBilled": "Allowed amount cannot exceed billed amount",
        "insurance.claimForm.amountNegative": "Amount cannot be negative",
        "insurance.claimForm.deductible": "Deductible",
        "insurance.claimForm.copay": "Copay",
        "insurance.claimForm.coinsurance": "Coinsurance",
        "insurance.claimForm.patientComponentsExceedBilled":
          "Patient responsibility components cannot exceed billed amount",
        "insurance.claimForm.notes": "Notes",
        "insurance.claimForm.creating": "Creating…",
        "insurance.claimForm.create": "Create claim",
        "common.cancel": "Cancel",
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

const policies: InsurancePolicy[] = [
  {
    id: "policy-1",
    patientId: "patient-1",
    patientName: "Aylin Mammadova",
    patientMrn: "MRN-1",
    providerId: "provider-1",
    providerName: "Acme Health",
    planName: "Gold HMO",
    policyNumber: "POL-1",
    coverageStart: "2026-01-01",
    isPrimary: true,
    status: "active",
    eligibilityStatus: "eligible",
    createdAt: "2026-06-08T00:00:00.000Z",
    updatedAt: "2026-06-08T00:00:00.000Z",
  },
];

function renderClaimForm(onSubmit = vi.fn().mockResolvedValue(undefined)) {
  render(
    <ClaimForm
      policies={policies}
      appointments={[]}
      visits={[]}
      onCancel={vi.fn()}
      onSubmit={onSubmit}
    />,
  );
  fireEvent.change(screen.getAllByRole("combobox")[0]!, { target: { value: "policy-1" } });
  return onSubmit;
}

describe("ClaimForm validation", () => {
  it("requires a positive billed amount", async () => {
    const onSubmit = renderClaimForm();

    fireEvent.click(screen.getByRole("button", { name: "Create claim" }));

    expect(await screen.findByText("Billed amount must be greater than zero")).toBeInTheDocument();
    await waitFor(() => expect(onSubmit).not.toHaveBeenCalled());
  });

  it("blocks allowed amounts above the billed amount", async () => {
    const onSubmit = renderClaimForm();

    fireEvent.change(screen.getByLabelText(/Billed amount/), { target: { value: "100" } });
    fireEvent.change(screen.getByLabelText(/Allowed amount/), { target: { value: "100.01" } });
    fireEvent.click(screen.getByRole("button", { name: "Create claim" }));

    expect(await screen.findByText("Allowed amount cannot exceed billed amount")).toBeInTheDocument();
    await waitFor(() => expect(onSubmit).not.toHaveBeenCalled());
  });

  it("blocks patient responsibility components above the billed amount", async () => {
    const onSubmit = renderClaimForm();

    fireEvent.change(screen.getByLabelText(/Billed amount/), { target: { value: "100" } });
    fireEvent.change(screen.getByLabelText(/Deductible/), { target: { value: "80" } });
    fireEvent.change(screen.getByLabelText(/Copay/), { target: { value: "30" } });
    fireEvent.click(screen.getByRole("button", { name: "Create claim" }));

    expect(
      await screen.findAllByText("Patient responsibility components cannot exceed billed amount"),
    ).not.toHaveLength(0);
    await waitFor(() => expect(onSubmit).not.toHaveBeenCalled());
  });
});
