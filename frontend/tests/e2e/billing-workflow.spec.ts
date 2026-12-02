import { expect, test } from "@playwright/test";

import { addSessionCookies, e2eBillingInvoice, e2eUsers, mockHospitalApi } from "./fixtures";

test("opens billing invoice and payment workflow from deterministic API data", async ({ context, page }) => {
  await addSessionCookies(context);
  await mockHospitalApi(page, e2eUsers.billing);

  await page.goto("/billing");

  await expect(page.getByRole("heading", { name: "Billing" })).toBeVisible();
  await expect(page.getByText(e2eBillingInvoice.invoice_number).first()).toBeVisible();
  await expect(page.getByText("Jane Carter").first()).toBeVisible();

  await page.goto(`/billing/invoices/${e2eBillingInvoice.id}`);

  const main = page.getByRole("main");
  await expect(page.getByRole("heading", { name: e2eBillingInvoice.invoice_number })).toBeVisible();
  await expect(main.getByText("Payments").first()).toBeVisible();
  await expect(main.getByText("E2E-CARD-001")).toBeVisible();

  await page.getByRole("button", { name: /Record payment/ }).click();

  await expect(page.getByRole("heading", { name: "Record payment" })).toBeVisible();
  await expect(page.getByLabel("Amount")).toHaveValue("125");
  await expect(page.getByRole("button", { name: "Post payment" })).toBeVisible();
});
