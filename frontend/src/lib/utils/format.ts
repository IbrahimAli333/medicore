import { format, formatDistanceToNow, parseISO } from "date-fns";
import { az, enUS, ru } from "date-fns/locale";

import { INITIAL_LOCALE, LOCALE_TAGS, type Locale } from "@/i18n/locales";

const DATE_LOCALES = {
  en: enUS,
  az,
  ru,
} as const;

// The UI locale these helpers use when a call site does not pass one.
// I18nProvider keeps it in sync with the user's chosen language, so month
// names, relative times and number separators follow the UI without threading
// `locale` through every call.
let activeLocale: Locale = INITIAL_LOCALE;

export function setFormattingLocale(locale: Locale) {
  activeLocale = locale;
}

export function getFormattingLocale(): Locale {
  return activeLocale;
}

// Default patterns are numeric (dd.MM.yyyy — the standard written form in
// Azerbaijan) so dates read the same in every UI language. Named patterns
// such as "d MMM yyyy" or "p" are rendered in the active locale.
export function formatDate(
  value: string | Date | null | undefined,
  pattern = "dd.MM.yyyy",
  locale?: Locale,
): string {
  if (!value) return "—";
  const date = typeof value === "string" ? parseISO(value) : value;
  return format(date, pattern, { locale: DATE_LOCALES[locale ?? activeLocale] });
}

export function formatDateTime(
  value: string | Date | null | undefined,
  pattern = "dd.MM.yyyy HH:mm",
  locale?: Locale,
): string {
  return formatDate(value, pattern, locale);
}

export function formatRelative(
  value: string | Date | null | undefined,
  locale?: Locale,
): string {
  if (!value) return "—";
  const date = typeof value === "string" ? parseISO(value) : value;
  return formatDistanceToNow(date, {
    addSuffix: true,
    locale: DATE_LOCALES[locale ?? activeLocale],
  });
}

export function formatPhone(raw: string | null | undefined): string {
  if (!raw) return "—";
  const digits = raw.replace(/\D/g, "");
  // Azerbaijani numbers first: +994 XX XXX XX XX international, 0XX XXX XX XX local.
  if (digits.length === 12 && digits.startsWith("994")) {
    return `+994 ${digits.slice(3, 5)} ${digits.slice(5, 8)} ${digits.slice(8, 10)} ${digits.slice(10)}`;
  }
  if (digits.length === 10 && digits.startsWith("0")) {
    return `${digits.slice(0, 3)} ${digits.slice(3, 6)} ${digits.slice(6, 8)} ${digits.slice(8)}`;
  }
  if (digits.length === 10) {
    return `(${digits.slice(0, 3)}) ${digits.slice(3, 6)}-${digits.slice(6)}`;
  }
  if (digits.length === 11 && digits.startsWith("1")) {
    return `+1 (${digits.slice(1, 4)}) ${digits.slice(4, 7)}-${digits.slice(7)}`;
  }
  return raw;
}

// Azerbaijani separators match Turkish ("1.234,56"). Some Chromium builds ship
// ICU without Azerbaijani data and silently fall back to root formatting
// ("AZN 1,234.56"), so Azerbaijani numbers are built from tr-TR, which every
// browser ships, with the unit placed the Azerbaijani way ("1.234,56 ₼").
const AZ_NUMBER_TAG = "tr-TR";
const CURRENCY_SYMBOLS: Record<string, string> = { AZN: "₼" };

export function formatNumber(
  value: number,
  options?: Intl.NumberFormatOptions,
  locale?: Locale,
): string {
  const active = locale ?? activeLocale;
  if (active !== "az") return new Intl.NumberFormat(LOCALE_TAGS[active], options).format(value);

  const { style, currency, ...rest } = options ?? {};
  if (style === "currency" && currency) {
    const digits = new Intl.NumberFormat("en-US", { style: "currency", currency }).resolvedOptions()
      .maximumFractionDigits;
    const amount = new Intl.NumberFormat(AZ_NUMBER_TAG, {
      minimumFractionDigits: digits,
      maximumFractionDigits: digits,
      ...rest,
    }).format(value);
    return `${amount} ${CURRENCY_SYMBOLS[currency] ?? currency}`;
  }
  if (style === "percent") {
    return `${new Intl.NumberFormat(AZ_NUMBER_TAG, rest).format(value * 100)}%`;
  }
  return new Intl.NumberFormat(AZ_NUMBER_TAG, { ...rest, style }).format(value);
}

// Manat by default: the pilot hospital bills in AZN. Separators follow the UI
// locale ("1.234,56 ₼" in Azerbaijani, "AZN 1,234.56" in English).
export function formatCurrency(
  value: number | null | undefined,
  currency = "AZN",
  locale?: Locale,
): string {
  if (value == null) return "—";
  return formatNumber(value, { style: "currency", currency }, locale);
}

export function initials(name: string): string {
  return name
    .split(/\s+/)
    .filter(Boolean)
    .slice(0, 2)
    .map((s) => s[0]?.toUpperCase() ?? "")
    .join("");
}
