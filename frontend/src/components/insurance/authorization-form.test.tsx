import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { type ReactNode } from "react";
import { describe, expect, it, vi } from "vitest";

import { AuthorizationForm } from "@/components/insurance/authorization-form";
import { type InsurancePolicy } from "@/types/insurance";

vi.mock("@/i18n", () => ({
  useI18n: () => ({
    t: (key: string) =>
      ({
        "common.status": "Status",
        "common.expired": "Expired",
        "common.cancelled": "Cancelled",
        "common.cancel": "Cancel",
        "common.mrn": "MRN",
        "insurance.authorizationForm.serviceType": "Service type",
        "insurance.authorizationForm.serviceTypeRequired": "Service type is required",
        "insurance.authorizationForm.authorizationNumber": "Authorization number",
        "insurance.authorizationForm.statusPending": "Pending",
        "insurance.authorizationForm.statusApproved": "Approved",
        "insurance.authorizationForm.statusDenied": "Denied",
        "insurance.authorizationForm.requestedAt": "Requested at",
        "insurance.authorizationForm.approvedAt": "Approved at",
        "insurance.authorizationForm.expiresAt": "Expires at",
        "insurance.authorizationForm.approvedBeforeRequested":
          "Approved at cannot be before requested at",
        "insurance.authorizationForm.expiresBeforeApproved":
          "Expires at cannot be before approved at",
        "insurance.authorizationForm.expiresBeforeRequested":
          "Expires at cannot be before requested at",
        "insurance.authorizationForm.save": "Save pre-auth",
        "insurance.claimForm.appointment": "Appointment",
        "insurance.claimForm.optionalAppointment": "Optional appointment",
        "insurance.claimForm.noAppointment": "No appointment",
        "insurance.claimForm.visit": "Visit",
        "insurance.claimForm.optionalVisit": "Optional visit",
        "insurance.claimForm.noVisit": "No visit",
        "insurance.claimForm.notes": "Notes",
        "insurance.policyForm.saving": "Saving…",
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

const policy: InsurancePolicy = {
  id: "policy-1",
  patientId: "patient-1",
  patientName: "Aylin Mammadova",
  patientMrn: "MRN-1",
  providerId: "provider-1",
  providerName: "Acme Health",
  planName: "Gold",
  policyNumber: "POL-1",
  coverageStart: "2030-01-01",
  coverageEnd: "2030-12-31",
  isPrimary: true,
  status: "active",
  eligibilityStatus: "eligible",
  createdAt: "2030-01-01T00:00:00Z",
  updatedAt: "2030-01-01T00:00:00Z",
};

function renderAuthorizationForm(onSubmit = vi.fn().mockResolvedValue(undefined)) {
  render(
    <AuthorizationForm
      policy={policy}
      appointments={[]}
      visits={[]}
      onCancel={vi.fn()}
      onSubmit={onSubmit}
    />,
  );
  fireEvent.change(screen.getByLabelText(/Service type/), { target: { value: "MRI" } });
  return onSubmit;
}

describe("AuthorizationForm validation", () => {
  it("blocks approved timestamps before requested timestamps", async () => {
    const onSubmit = renderAuthorizationForm();

    fireEvent.change(screen.getByLabelText("Requested at"), {
      target: { value: "2030-01-02T10:00" },
    });
    fireEvent.change(screen.getByLabelText("Approved at"), {
      target: { value: "2030-01-02T09:59" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Save pre-auth" }));

    expect(await screen.findByText("Approved at cannot be before requested at")).toBeInTheDocument();
    await waitFor(() => expect(onSubmit).not.toHaveBeenCalled());
  });

  it("blocks expiration timestamps before approved timestamps", async () => {
    const onSubmit = renderAuthorizationForm();

    fireEvent.change(screen.getByLabelText("Requested at"), {
      target: { value: "2030-01-02T09:00" },
    });
    fireEvent.change(screen.getByLabelText("Approved at"), {
      target: { value: "2030-01-02T10:00" },
    });
    fireEvent.change(screen.getByLabelText("Expires at"), {
      target: { value: "2030-01-02T09:59" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Save pre-auth" }));

    expect(await screen.findByText("Expires at cannot be before approved at")).toBeInTheDocument();
    await waitFor(() => expect(onSubmit).not.toHaveBeenCalled());
  });

  it("blocks expiration timestamps before requested timestamps", async () => {
    const onSubmit = renderAuthorizationForm();

    fireEvent.change(screen.getByLabelText("Requested at"), {
      target: { value: "2030-01-02T10:00" },
    });
    fireEvent.change(screen.getByLabelText("Expires at"), {
      target: { value: "2030-01-02T09:59" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Save pre-auth" }));

    expect(await screen.findByText("Expires at cannot be before requested at")).toBeInTheDocument();
    await waitFor(() => expect(onSubmit).not.toHaveBeenCalled());
  });
});
