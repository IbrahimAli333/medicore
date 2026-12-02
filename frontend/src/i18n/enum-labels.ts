import { en, type TranslationKey } from "./dictionaries";

export function isTranslationKey(key: string): key is TranslationKey {
  return Object.prototype.hasOwnProperty.call(en, key);
}

/** "invoice_issued" / "billing.invoice" → "invoice issued" for codes with no dictionary entry. */
export function humanizeCode(value: string): string {
  return value.replace(/[_.]+/g, " ").trim();
}

/**
 * Label for an enum-like code the API returns (status, type, audit action...).
 * Looks up `${prefix}.${value}`; codes the dictionary does not know yet are
 * shown humanized rather than as raw snake_case.
 */
export function enumLabel(
  t: (key: TranslationKey) => string,
  prefix: string,
  value: string | null | undefined,
  empty = "—",
): string {
  if (!value) return empty;
  const key = `${prefix}.${value}`;
  return isTranslationKey(key) ? t(key) : humanizeCode(value);
}
