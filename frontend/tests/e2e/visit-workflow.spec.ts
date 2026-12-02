import { expect, test } from "@playwright/test";

import { addSessionCookies, e2ePatient, e2eUsers, mockHospitalApi } from "./fixtures";

test("walk-in check-in assigns a provider and the doctor takes the visit", async ({ browser, context, page }) => {
  await addSessionCookies(context);
  const api = await mockHospitalApi(page, e2eUsers.receptionist, { visits: [] });

  await page.goto(`/reception/check-in?patientId=${e2ePatient.id}`);

  await page.getByLabel("Date of birth (per the patient)").fill(e2ePatient.date_of_birth);
  await page.getByLabel(/I have visually identified/).check();
  await page.getByRole("button", { name: /Continue/ }).click();

  await page.getByRole("button", { name: /Continue/ }).click();

  await page.getByLabel("Receiving department").click();
  await page.getByRole("option", { name: /Family Medicine/ }).click();
  await page.getByLabel("Clinician").click();
  await page.getByRole("option", { name: /Dana Carter/ }).click();
  await page.getByLabel("Chief complaint").fill("Walk-in cough and fever");
  await page.getByLabel("Acuity (ESI)").click();
  await page.getByRole("option", { name: /ESI 3/ }).click();
  await page.getByLabel("Temp (C)").fill("38.2");
  await page.getByLabel("HR (bpm)").fill("104");
  await page.getByLabel("SpO2 (%)").fill("97");
  await page.getByRole("button", { name: /Continue/ }).click();

  await page.getByRole("button", { name: /Complete check-in/ }).click();

  await expect(page).toHaveURL(/\/visits\/00000000-0000-4000-8000-000000000303$/);
  await expect(page.getByText("Walk-in cough and fever")).toBeVisible();
  await expect(page.getByText("ESI 3")).toBeVisible();
  await expect(page.getByText("38.2 °C")).toBeVisible();

  await page.getByRole("button", { name: /Reassign/ }).click();
  const dialog = page.getByRole("dialog");
  await dialog.getByLabel("Clinician").click();
  await page.getByRole("option", { name: /Dana Carter/ }).click();
  await dialog.getByRole("button", { name: "Assign" }).click();
  await expect(page.getByText("Dr. Dana Carter").first()).toBeVisible();

  const doctorContext = await browser.newContext();
  await addSessionCookies(doctorContext);
  const doctorPage = await doctorContext.newPage();
  const doctorApi = await mockHospitalApi(doctorPage, e2eUsers.doctor, { visits: api.visits });

  await doctorPage.goto("/visits");
  await expect(doctorPage.getByText("Walk-in cough and fever")).toBeVisible();
  await doctorPage.getByRole("button", { name: /Take/ }).click();
  await doctorPage.getByRole("tab", { name: /Active/ }).click();
  await expect(doctorPage.getByText("Walk-in cough and fever")).toBeVisible();

  expect(doctorApi.visits[0]?.status).toBe("with_provider");
  await doctorContext.close();
});
