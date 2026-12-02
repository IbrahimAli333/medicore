import { expect, test } from "@playwright/test";

import { addSessionCookies, e2eUsers, mockHospitalApi } from "./fixtures";

test("registers a patient through the stepped intake flow", async ({ context, page }) => {
  await addSessionCookies(context);
  await mockHospitalApi(page, e2eUsers.receptionist);

  await page.goto("/patients/new");

  await page.getByLabel("First name").fill("Jane");
  await page.getByLabel("Last name").fill("Carter");
  await page.getByLabel("Date of birth").fill("1988-04-12");

  for (let step = 0; step < 5; step += 1) {
    await page.getByRole("button", { name: /Continue/ }).click();
  }

  await page.locator('input[name="consentToTreat"]').check();
  await page.getByRole("button", { name: /Register patient/ }).click();

  const main = page.getByRole("main");
  await expect(main.getByText("Patient registered: Jane Carter")).toBeVisible();
  await expect(main.getByText("MRN-E2E-001")).toBeVisible();
});
