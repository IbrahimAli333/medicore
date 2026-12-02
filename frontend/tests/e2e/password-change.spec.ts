import { expect, test } from "@playwright/test";

import { e2eUsers, mockHospitalApi } from "./fixtures";

test("a new account must replace its temporary password before using the workspace", async ({ page }) => {
  await mockHospitalApi(page, { ...e2eUsers.receptionist, must_change_password: true });

  await page.goto("/login?next=/reception");
  await page.getByLabel("Work email").fill(e2eUsers.receptionist.email);
  await page.getByRole("textbox", { name: /Password/ }).fill("Fake-Temp-Password-1");
  await page.getByRole("button", { name: "Sign in" }).click();

  await expect(page).toHaveURL(/\/change-password\?next=%2Freception$/);
  await expect(page.getByRole("heading", { name: "Change password" })).toBeVisible();
  await expect(page.getByText("Your password was set by an administrator.", { exact: false })).toBeVisible();

  await page.goto("/reception");
  await expect(page).toHaveURL(/\/change-password\?next=%2Freception$/, { timeout: 15_000 });

  await page.getByLabel(/^Current password/).fill("Fake-Temp-Password-1");
  await page.getByLabel(/^New password/).fill("Fake-New-Password-2");
  await page.getByLabel(/^Confirm new password/).fill("Fake-New-Password-2");
  await page.getByRole("button", { name: "Change password" }).click();

  await expect(page).toHaveURL(/\/reception$/, { timeout: 15_000 });
  await expect(page.getByRole("heading", { name: "Reception desk" })).toBeVisible({ timeout: 15_000 });
});
