import { expect, test } from "@playwright/test";

import { e2eUsers, mockHospitalApi } from "./fixtures";

test("signs in and opens the receptionist workspace", async ({ page }) => {
  await mockHospitalApi(page, e2eUsers.receptionist);

  await page.goto("/login?next=/reception");
  await page.getByLabel("Work email").fill(e2eUsers.receptionist.email);
  await page.getByRole("textbox", { name: /Password/ }).fill("Staff123!");
  await page.getByRole("button", { name: "Sign in" }).click();

  await expect(page).toHaveURL(/\/reception$/);
  await expect(page.getByRole("heading", { name: "Reception desk" })).toBeVisible({
    timeout: 15_000,
  });
  await expect(page.getByText("Jane Carter").first()).toBeVisible();
});
