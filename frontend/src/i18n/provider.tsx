"use client";

import * as React from "react";

import { formatNumber as formatNumberForLocale, setFormattingLocale } from "@/lib/utils/format";

import { dictionaries, type TranslationKey } from "./dictionaries";
import { FALLBACK_LOCALE, INITIAL_LOCALE, isLocale, LOCALE_TAGS, type Locale, resolveLocale } from "./locales";

export const LOCALE_STORAGE_KEY = "hms_locale";

interface I18nContextValue {
  locale: Locale;
  localeTag: string;
  setLocale: (locale: Locale) => void;
  t: (key: TranslationKey, values?: Record<string, string | number>) => string;
  formatDate: (value: Date | string | number, options?: Intl.DateTimeFormatOptions) => string;
  formatNumber: (value: number, options?: Intl.NumberFormatOptions) => string;
}

const I18nContext = React.createContext<I18nContextValue | null>(null);
const warnedMissingKeys = new Set<string>();

function getTranslationTemplate(locale: Locale, key: TranslationKey): string {
  const dictionary = dictionaries[locale] ?? dictionaries[FALLBACK_LOCALE];
  const localized = dictionary[key];

  if (localized) {
    return localized;
  }

  const fallback = dictionaries[FALLBACK_LOCALE][key];
  if (process.env.NODE_ENV !== "production" && locale !== FALLBACK_LOCALE) {
    const warningKey = `${locale}:${key}`;
    if (!warnedMissingKeys.has(warningKey)) {
      warnedMissingKeys.add(warningKey);
      console.warn(`[i18n] Missing "${locale}" translation for "${key}". Falling back to "${FALLBACK_LOCALE}".`);
    }
  }

  return fallback ?? key;
}

function readStoredLocale(): Locale | null {
  try {
    const stored = window.localStorage.getItem(LOCALE_STORAGE_KEY);
    return isLocale(stored) ? stored : null;
  } catch {
    return null;
  }
}

function storeLocale(locale: Locale) {
  try {
    window.localStorage.setItem(LOCALE_STORAGE_KEY, locale);
  } catch {
    // Private windows or blocked storage: the choice lasts for this page only.
  }
}

export function I18nProvider({ children }: { children: React.ReactNode }) {
  // Server render and first client render both use INITIAL_LOCALE so hydration
  // matches; a locale the user chose earlier is applied right after mount.
  const [locale, setLocaleState] = React.useState<Locale>(INITIAL_LOCALE);

  React.useEffect(() => {
    const stored = readStoredLocale();
    if (stored) setLocaleState(stored);
  }, []);

  React.useEffect(() => {
    document.documentElement.lang = locale;
    document.documentElement.dir = "ltr";
  }, [locale]);

  const setLocale = React.useCallback((nextLocale: Locale) => {
    const resolved = resolveLocale(nextLocale);
    // Only an explicit choice is persisted, so new users keep following
    // INITIAL_LOCALE until they pick a language themselves.
    storeLocale(resolved);
    setLocaleState(resolved);
  }, []);

  const value = React.useMemo<I18nContextValue>(() => {
    const localeTag = LOCALE_TAGS[locale] ?? LOCALE_TAGS[FALLBACK_LOCALE];
    // Shared date/number helpers (lib/utils/format) follow the active locale
    // too. Set during render so children rendered below already see it.
    setFormattingLocale(locale);

    return {
      locale,
      localeTag,
      setLocale,
      t: (key, values) => {
        const template = getTranslationTemplate(locale, key);
        if (!values) return template;
        let message = template;
        for (const [name, replacement] of Object.entries(values)) {
          message = message.replaceAll(`{${name}}`, String(replacement));
        }
        return message;
      },
      formatDate: (value, options) => new Intl.DateTimeFormat(localeTag, options).format(new Date(value)),
      formatNumber: (value, options) => formatNumberForLocale(value, options, locale),
    };
  }, [locale, setLocale]);

  return <I18nContext.Provider value={value}>{children}</I18nContext.Provider>;
}

export function useI18n() {
  const context = React.useContext(I18nContext);
  if (!context) {
    throw new Error("useI18n must be used inside I18nProvider");
  }
  return context;
}
