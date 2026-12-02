import { expect, test } from "@playwright/test";

import { addSessionCookies, e2ePatient, e2eUsers, mockHospitalApi } from "./fixtures";

test("opens a doctor patient chart from deterministic API data", async ({ context, page }) => {
  await addSessionCookies(context);
  await mockHospitalApi(page, e2eUsers.doctor);

  await page.goto(`/patients/${e2ePatient.id}?tab=summary`);

  await expect(page.getByText("Jane Carter").first()).toBeVisible();
  await expect(page.getByText("MRN-E2E-001").first()).toBeVisible();
  await expect(page.getByRole("tab", { name: /Clinical/ })).toBeVisible();
});
