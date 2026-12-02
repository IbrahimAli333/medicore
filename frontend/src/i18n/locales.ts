export const LOCALES = ["en", "az", "ru"] as const;

export type Locale = (typeof LOCALES)[number];

/**
 * Locale a new user sees before choosing one. The pilot hospital's front desk,
 * billing and insurance staff work in Azerbaijani, so the UI starts there.
 * A locale the user picked (persisted in localStorage) always wins.
 */
export const INITIAL_LOCALE: Locale = "az";

/**
 * Dictionary consulted when the active locale has no entry for a key. English
 * is the source language, so every key is guaranteed to exist there.
 */
export const FALLBACK_LOCALE: Locale = "en";

export const LOCALE_LABELS: Record<Locale, string> = {
  en: "English",
  az: "Azərbaycanca",
  ru: "Русский",
};

export const LOCALE_TAGS: Record<Locale, string> = {
  en: "en-US",
  az: "az-Latn-AZ",
  ru: "ru-RU",
};

export function isLocale(value: string | null | undefined): value is Locale {
  return Boolean(value && (LOCALES as readonly string[]).includes(value));
}

export function resolveLocale(value: string | null | undefined): Locale {
  return isLocale(value) ? value : INITIAL_LOCALE;
}
