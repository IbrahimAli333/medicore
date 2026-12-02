import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { type ReactNode } from "react";
import { describe, expect, it, vi } from "vitest";

import { PolicyForm } from "@/components/insurance/policy-form";
import { type InsuranceProvider } from "@/types/insurance";
import { type Patient } from "@/types/patient";

vi.mock("@/i18n", () => ({
  useI18n: () => ({
    t: (key: string) =>
      ({
        "common.patient": "Patient",
        "insurance.provider": "Provider",
        "common.priority": "Priority",
        "common.active": "Active",
        "common.inactive": "Inactive",
        "common.expired": "Expired",
        "common.cancel": "Cancel",
        "common.mrn": "MRN",
        "insurance.policyForm.selectPatient": "Select patient",
        "insurance.policyForm.selectPayer": "Select payer",
        "insurance.policyForm.patientRequired": "Patient is required",
        "insurance.policyForm.providerRequired": "Provider is required",
        "insurance.policyForm.planName": "Plan name",
        "insurance.policyForm.planNameRequired": "Plan name is required",
        "insurance.policyForm.policyNumber": "Policy number",
        "insurance.policyForm.policyNumberRequired": "Policy number is required",
        "insurance.policyForm.groupNumber": "Group number",
        "insurance.policyForm.subscriberRelationship": "Subscriber relationship",
        "insurance.policyForm.subscriberName": "Subscriber name",
        "insurance.policyForm.coverageStart": "Coverage start",
        "insurance.policyForm.coverageStartRequired": "Coverage start is required",
        "insurance.policyForm.coverageEnd": "Coverage end",
        "insurance.policyForm.coverageEndBeforeStart":
          "Coverage end cannot be before coverage start",
        "insurance.policyForm.primary": "Primary",
        "insurance.policyForm.secondary": "Secondary",
        "insurance.policyForm.policyStatus": "Policy status",
        "insurance.policyForm.pendingVerification": "Pending verification",
        "insurance.policyForm.saving": "Saving…",
        "insurance.policyForm.save": "Save policy",
      })[key] ?? key,
  }),
}));

vi.mock("@/components/ui/select", () => ({
  Select: ({
    children,
    value,
    onValueChange,
    disabled,
  }: {
    children: ReactNode;
    value?: string;
    onValueChange: (value: string) => void;
    disabled?: boolean;
  }) => (
    <select
      value={value}
      disabled={disabled}
      onChange={(event) => onValueChange(event.target.value)}
    >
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

const patients: Patient[] = [
  {
    id: "patient-1",
    mrn: "MRN-1",
    firstName: "Aylin",
    lastName: "Mammadova",
    dateOfBirth: "1990-01-01",
    sex: "female",
    status: "active",
    registeredAt: "2026-06-08T00:00:00.000Z",
  },
];

const providers: InsuranceProvider[] = [
  {
    id: "provider-1",
    name: "Acme Health",
    payerId: "ACME",
    isActive: true,
    createdAt: "2026-06-08T00:00:00.000Z",
    updatedAt: "2026-06-08T00:00:00.000Z",
  },
];

describe("PolicyForm validation", () => {
  it("blocks coverage end dates before coverage start", async () => {
    const onSubmit = vi.fn().mockResolvedValue(undefined);

    render(
      <PolicyForm
        patients={patients}
        providers={providers}
        onCancel={vi.fn()}
        onSubmit={onSubmit}
      />,
    );

    const selects = screen.getAllByRole("combobox");
    fireEvent.change(selects[0]!, { target: { value: "patient-1" } });
    fireEvent.change(selects[1]!, { target: { value: "provider-1" } });
    fireEvent.change(screen.getByLabelText(/Plan name/), { target: { value: "Gold HMO" } });
    fireEvent.change(screen.getByLabelText(/Policy number/), { target: { value: "POL-1" } });
    fireEvent.change(screen.getByLabelText(/Coverage start/), { target: { value: "2026-06-08" } });
    fireEvent.change(screen.getByLabelText(/Coverage end/), { target: { value: "2026-06-07" } });
    fireEvent.click(screen.getByRole("button", { name: "Save policy" }));

    expect(await screen.findByText("Coverage end cannot be before coverage start")).toBeInTheDocument();
    await waitFor(() => expect(onSubmit).not.toHaveBeenCalled());
  });
});
