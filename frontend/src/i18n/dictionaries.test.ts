import { describe, expect, it } from "vitest";

import { dictionaries, en, type TranslationKey } from "./dictionaries";

const SCOPED_PREFIXES = [
  "common.",
  "nav.",
  "search.",
  "pages.reception",
  "pages.patients",
  "patientRegistration.",
  "patientChart.",
  "patientBanner.",
  "checkIn.",
  "pages.laboratory",
  "lab.",
  "pages.imaging",
  "imaging.",
  "pages.pharmacy",
  "pharmacy.",
  "pages.billing",
  "billing.",
  "pages.insurance",
  "insurance.",
  "pages.staff",
  "staff.",
  "pages.departments",
  "department.",
  "role.",
  // Rest of the Azerbaijani-first pilot slice (reception, billing, insurance).
  "auth.",
  "app.",
  "shared.",
  "layout.",
  "userMenu.",
  "dashboard.",
  "roleSummary.",
  "notifications.",
  "hospitalAccess.",
  "forbidden.",
  "patientForm.",
  "patientSearch.",
  "patientLifecycle.",
  "pages.appointments",
  "appointment.",
  "pages.visits",
  "visits.",
  "visit.",
  "vitals.",
  "validation.",
  "careSetting.",
  "pages.settings",
  "audit.",
];

const scopedKeys = (Object.keys(en) as TranslationKey[]).filter((key) =>
  SCOPED_PREFIXES.some((prefix) => key.startsWith(prefix)),
);

const LANGUAGE_NEUTRAL_KEYS = new Set<TranslationKey>([
  "common.sexAbbrev.unknown",
  "common.mrn",
  "patientChart.fields.mrn",
  "lab.priority.stat",
  "imaging.priority.stat",
  "pages.pharmacy.mar",
  "pharmacy.priority.stat",
  "pharmacy.nkda",
  "checkIn.tempC",
  "auth.login.emailPlaceholder",
  "app.versionPrefix",
  "vitals.spo2",
  "careSetting.ambulator",
  "careSetting.stasionar",
]);

describe("scoped pilot localization dictionaries", () => {
  it.each(["az", "ru"] as const)("has a non-English value for every scoped %s key", (locale) => {
    const missing = scopedKeys.filter((key) => !dictionaries[locale][key]);
    const englishFallbacks = scopedKeys.filter(
      (key) =>
        !LANGUAGE_NEUTRAL_KEYS.has(key) &&
        dictionaries[locale][key] === dictionaries.en[key],
    );

    expect(missing).toEqual([]);
    expect(englishFallbacks).toEqual([]);
  });

  it("keeps Azerbaijani invoice terminology as Faktura", () => {
    expect(dictionaries.az["common.invoice"]).toBe("Faktura");
    expect(dictionaries.az["common.invoices"]).toBe("Fakturalar");
    expect(dictionaries.az["pages.billing.noInvoices"]).toContain("faktura");
  });

  it("keeps the AI assistant interface fully localized in Azerbaijani", () => {
    const aiKeys = (Object.keys(en) as TranslationKey[]).filter(
      (key) => key === "pages.ai.title" || key === "pages.ai.description" || key.startsWith("ai."),
    );
    const missing = aiKeys.filter((key) => !dictionaries.az[key]);
    const englishFallbacks = aiKeys.filter(
      (key) => dictionaries.az[key] === dictionaries.en[key],
    );
    const untranslatedTerms = aiKeys.filter((key) => /SOAP/.test(dictionaries.az[key] ?? ""));

    expect(missing).toEqual([]);
    expect(englishFallbacks).toEqual([]);
    expect(untranslatedTerms).toEqual([]);
  });

  it.each(["az", "ru"] as const)("localizes the account security screens in %s", (locale) => {
    const keys = (Object.keys(en) as TranslationKey[]).filter(
      (key) =>
        key.startsWith("auth.changePassword.") ||
        key === "userMenu.changePassword" ||
        key.startsWith("workforce.loginFailures.") ||
        key === "workforce.roleNotManageable",
    );
    const missing = keys.filter((key) => !dictionaries[locale][key]);
    const englishFallbacks = keys.filter((key) => dictionaries[locale][key] === dictionaries.en[key]);

    expect(keys.length).toBeGreaterThan(10);
    expect(missing).toEqual([]);
    expect(englishFallbacks).toEqual([]);
  });
});
