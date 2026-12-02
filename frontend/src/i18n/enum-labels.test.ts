import { describe, expect, it } from "vitest";

import { paymentMethodLabel } from "@/components/billing/billing-status-badge";
import { moduleLabel } from "@/components/notifications/notification-utils";

import { dictionaries, type TranslationKey } from "./dictionaries";
import { enumLabel } from "./enum-labels";

const az = (key: TranslationKey) => dictionaries.az[key] ?? key;

describe("enum labels", () => {
  it("translates known codes and humanizes unknown ones", () => {
    expect(enumLabel(az, "visit.type", "outpatient")).toBe("Ambulator");
    expect(enumLabel(az, "audit.action", "issue_billing_invoice")).toBe("Faktura təqdim edildi");
    expect(enumLabel(az, "audit.action", "invoice.some_new_event")).toBe("invoice some new event");
    expect(enumLabel(az, "visit.type", undefined)).toBe("—");
  });

  it("shows payment methods and notification modules in Azerbaijani", () => {
    expect(paymentMethodLabel("card", az)).toBe("Kart");
    expect(paymentMethodLabel("bank_transfer", az)).toBe("Bank köçürməsi");
    expect(paymentMethodLabel("crypto_wallet", az)).toBe("crypto wallet");
    expect(moduleLabel("imaging", az)).toBe("Radiologiya");
    expect(moduleLabel(undefined, az)).toBe("Sistem");
  });
});
