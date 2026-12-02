import { afterEach, describe, expect, it, vi } from "vitest";

import { apiClient } from "./client";
import { receptionSearchApi } from "./reception-search";

function getResponse(data: unknown) {
  return {
    data,
    status: 200,
    statusText: "OK",
    headers: {},
    config: {},
  } as unknown as Awaited<ReturnType<typeof apiClient.get>>;
}

describe("receptionSearchApi.search", () => {
  afterEach(() => {
    vi.restoreAllMocks();
  });

  it("serializes target search filters and maps safe summary fields", async () => {
    const getSpy = vi.spyOn(apiClient, "get").mockResolvedValue(
      getResponse({
        items: [
          {
            patient_id: "patient-1",
            patient_mrn: "MRN-1",
            patient_display_name: "Ada Lovelace",
            patient_gender: "female",
            patient_dob: "1980-01-01",
            record_kind: "invoice",
            record_id: "invoice-1",
            record_number: "INV-1",
            entry_date: "2030-01-01T10:00:00Z",
            department_id: "department-1",
            department_name: "Reception",
            doctor_id: "doctor-1",
            doctor_name: "Dr Search",
            care_setting: "ambulator",
            visit_type: "outpatient",
            status: "issued",
            visit_id: "visit-1",
            admission_id: null,
            invoice_id: "invoice-1",
            claim_id: "claim-1",
            claim_number: "CLM-1",
            billing_summary: {
              invoice_id: "invoice-1",
              invoice_number: "INV-1",
              invoice_status: "issued",
              subtotal_amount: "250.00",
              paid_amount: "100.00",
              refunded_amount: "0.00",
              balance_amount: "150.00",
              has_balance: true,
            },
            insurance_summary: {
              provider_name: "Target Payer",
              policy_id: "policy-1",
              policy_number: "POL-1",
              policy_status: "active",
              eligibility_status: "eligible",
              authorization_id: "authorization-1",
              authorization_number: "AUTH-1",
              authorization_status: "approved",
              claim_id: "claim-1",
              claim_number: "CLM-1",
              claim_status: "approved",
            },
          },
        ],
        total: 1,
        page: 2,
        page_size: 10,
        has_next: false,
      }),
    );

    const result = await receptionSearchApi.search({
      page: 2,
      pageSize: 10,
      search: "Ada",
      dateFrom: "2030-01-01",
      dateTo: "2030-01-31",
      departmentId: "department-1",
      doctorId: "doctor-1",
      careSetting: "ambulator",
      visitType: "outpatient",
      visitStatus: "checked_in",
      admissionStatus: "admitted",
      invoiceStatus: "issued",
      hasBalance: true,
      insured: false,
    });

    expect(getSpy).toHaveBeenCalledWith("/reception/search", {
      params: {
        page: 2,
        page_size: 10,
        q: "Ada",
        date_from: "2030-01-01",
        date_to: "2030-01-31",
        patient_id: undefined,
        department_id: "department-1",
        doctor_id: "doctor-1",
        care_setting: "ambulator",
        visit_type: "outpatient",
        visit_status: "checked_in",
        admission_status: "admitted",
        invoice_status: "issued",
        has_balance: true,
        insured: false,
      },
    });
    expect(result).toMatchObject({
      page: 2,
      pageSize: 10,
      total: 1,
      hasNext: false,
      data: [
        {
          patientId: "patient-1",
          patientMrn: "MRN-1",
          recordKind: "invoice",
          recordNumber: "INV-1",
          billingSummary: {
            balanceAmount: 150,
            hasBalance: true,
          },
          insuranceSummary: {
            providerName: "Target Payer",
            claimNumber: "CLM-1",
          },
        },
      ],
    });
  });
});
