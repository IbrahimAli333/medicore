import { expect, test } from "@playwright/test";

import { addSessionCookies, e2eUsers, mockHospitalApi } from "./fixtures";

test("shows the receptionist waiting-room workflow from deterministic API data", async ({ context, page }) => {
  await addSessionCookies(context);
  await mockHospitalApi(page, e2eUsers.receptionist);

  await page.goto("/reception");

  await expect(page.getByRole("heading", { name: "Reception desk" })).toBeVisible();
  await expect(page.getByText("Waiting room").first()).toBeVisible();
  await expect(page.getByText("Jane Carter").first()).toBeVisible();
  await expect(page.getByText("MRN MRN-E2E-001").first()).toBeVisible();
});
