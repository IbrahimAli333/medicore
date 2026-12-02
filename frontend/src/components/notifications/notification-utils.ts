import { type Locale, type TranslationKey } from "@/i18n";
import { enumLabel } from "@/i18n/enum-labels";
import { type LocalizedText } from "@/types/notifications";
import { routes } from "@/config/routes";

const RAW_UUID_PATTERN = /\b[0-9a-f]{8}-[0-9a-f]{4}-[1-5][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}\b/gi;

export function localized(value: LocalizedText | undefined, fallback: string, locale: Locale): string {
  return value?.[locale] || value?.en || fallback;
}

export function moduleLabel(moduleKey: string | undefined, t: (key: TranslationKey) => string): string {
  const key = !moduleKey ? "system" : moduleKey === "imaging" ? "radiology" : moduleKey;
  return enumLabel(t, "notifications.moduleName", key);
}

export function withoutRawEntityId(text: string, sourceEntityType?: string): string {
  if (sourceEntityType !== "visit") return text;
  return text
    .replace(RAW_UUID_PATTERN, "")
    .replace(/\s+([.,;:!?])/g, "$1")
    .replace(/\s{2,}/g, " ")
    .trim();
}

export function notificationEntityHref(
  sourceEntityType?: string,
  sourceEntityId?: string,
): string | null {
  if (sourceEntityType === "visit" && sourceEntityId) {
    return routes.visits.detail(sourceEntityId);
  }
  return null;
}
