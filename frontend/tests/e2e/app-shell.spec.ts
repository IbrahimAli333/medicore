import { expect, test } from "@playwright/test";

test("redirects protected dashboard routes to login without a session cookie", async ({ page }) => {
  await page.goto("/dashboard");

  await expect(page).toHaveURL(/\/login\?next=/);
});

test("starts a browser with no saved language in Azerbaijani", async ({ page }) => {
  await page.goto("/login");

  await expect(page.locator("html")).toHaveAttribute("lang", "az");
  await expect(page.getByRole("button", { name: "Daxil ol" })).toBeVisible();
});
