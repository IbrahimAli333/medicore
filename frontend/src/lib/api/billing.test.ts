import { afterEach, describe, expect, it, vi } from "vitest";

import { type BillingInvoicePayload } from "@/types/billing";

import { billingApi, type BillingInvoiceUpdatePayload } from "./billing";
import { apiClient } from "./client";

function patchResponse(data: unknown) {
  return {
    data,
    status: 200,
    statusText: "OK",
    headers: {},
    config: {},
  } as unknown as Awaited<ReturnType<typeof apiClient.patch>>;
}

function invoiceDto(overrides: Record<string, unknown> = {}) {
  return {
    id: "invoice-1",
    invoice_number: "INV-1",
    patient_id: "patient-1",
    patient: {
      id: "patient-1",
      first_name: "Ada",
      middle_name: null,
      last_name: "Lovelace",
      medical_record_number: "MRN-1",
    },
    visit_id: "visit-1",
    visit: null,
    appointment_id: null,
    insurance_claim_id: "claim-1",
    insurance_claim: {
      claim_number: "CLM-1",
      status: "pending",
    },
    status: "draft",
    issue_date: "2030-01-01",
    due_date: "2030-01-15",
    subtotal_amount: "100.00",
    insurance_responsibility_amount: "80.00",
    patient_responsibility_amount: "20.00",
    paid_amount: "0.00",
    refunded_amount: "0.00",
    balance_amount: "100.00",
    notes: "Existing note",
    created_at: "2030-01-01T00:00:00Z",
    updated_at: "2030-01-01T00:00:00Z",
    line_items: [],
    payments: [],
    ...overrides,
  };
}

describe("billingApi.updateInvoice", () => {
  afterEach(() => {
    vi.restoreAllMocks();
  });

  it("does not clear nullable invoice fields during note-only updates", async () => {
    const patchSpy = vi.spyOn(apiClient, "patch").mockResolvedValue(patchResponse(invoiceDto()));

    await billingApi.updateInvoice("invoice-1", { notes: "Follow up with payer" });

    expect(patchSpy).toHaveBeenCalledWith(
      "/billing/invoices/invoice-1",
      { notes: "Follow up with payer" },
      undefined,
    );
  });

  it("drops create-only invoice keys from update payloads", async () => {
    const patchSpy = vi.spyOn(apiClient, "patch").mockResolvedValue(patchResponse(invoiceDto()));

    await billingApi.updateInvoice("invoice-1", {
      status: "issued",
      patientId: "patient-1",
      visitId: "visit-1",
      appointmentId: "appointment-1",
      lineItems: [],
    } as BillingInvoiceUpdatePayload & Pick<
      BillingInvoicePayload,
      "patientId" | "visitId" | "appointmentId" | "lineItems"
    >);

    expect(patchSpy).toHaveBeenCalledWith(
      "/billing/invoices/invoice-1",
      { status: "issued" },
      undefined,
    );
  });

  it("sends explicit null when clearing nullable invoice fields", async () => {
    const patchSpy = vi.spyOn(apiClient, "patch").mockResolvedValue(patchResponse(invoiceDto()));

    await billingApi.updateInvoice("invoice-1", {
      insuranceClaimId: null,
      dueDate: null,
    });

    expect(patchSpy).toHaveBeenCalledWith(
      "/billing/invoices/invoice-1",
      {
        insurance_claim_id: null,
        due_date: null,
      },
      undefined,
    );
  });

  it("maps invoice lines to tariff identifiers without any client-owned price", async () => {
    const postSpy = vi.spyOn(apiClient, "post").mockResolvedValue(patchResponse(invoiceDto()));

    await billingApi.createInvoiceFromVisit("visit-1", {
      lineItems: [
        {
          visitId: "visit-1",
          serviceDate: "2030-01-01",
          serviceCatalogItemId: "catalog-1",
          tariffPlanId: "plan-1",
          quantity: 2,
          insuranceResponsibilityAmount: 40,
          patientResponsibilityAmount: 60,
        },
      ],
    });

    expect(postSpy).toHaveBeenCalledWith(
      "/billing/invoices/from-visit/visit-1",
      {
        insurance_claim_id: null,
        due_date: null,
        notes: undefined,
        line_items: [
          {
            visit_id: "visit-1",
            service_date: "2030-01-01",
            service_catalog_item_id: "catalog-1",
            tariff_plan_id: "plan-1",
            quantity: 2,
            insurance_responsibility_amount: 40,
            patient_responsibility_amount: 60,
          },
        ],
      },
      undefined,
    );
    const requestBody = postSpy.mock.calls[0]![1] as Record<string, unknown>;
    expect(JSON.stringify(requestBody)).not.toContain("unit_price");
    expect(JSON.stringify(requestBody)).not.toContain("unitPrice");
  });
});
