import { getFormattingLocale } from "@/lib/utils/format";

import { dictionaries, en, type TranslationKey } from "./dictionaries";

/**
 * Translate outside React (API mappers filling in display fallbacks such as
 * "Unassigned"). Uses the UI locale I18nProvider last rendered with; values
 * already cached by React Query keep the language they were mapped in until
 * they are refetched.
 */
export function translateStatic(key: TranslationKey): string {
  return dictionaries[getFormattingLocale()][key] ?? en[key];
}
