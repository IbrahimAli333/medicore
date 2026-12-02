"use client";

import { Languages } from "lucide-react";

import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { LOCALES, type Locale, type TranslationKey, useI18n } from "@/i18n";

const LANGUAGE_KEYS: Record<Locale, TranslationKey> = {
  en: "language.en",
  az: "language.az",
  ru: "language.ru",
};

export function LanguageSwitcher() {
  const { locale, setLocale, t } = useI18n();

  return (
    <div className="flex items-center gap-2">
      <Languages className="hidden h-4 w-4 text-muted-foreground sm:block" aria-hidden="true" />
      <Select value={locale} onValueChange={(value) => setLocale(value as Locale)}>
        <SelectTrigger className="h-8 w-[112px]" aria-label={t("language.label")}>
          <SelectValue />
        </SelectTrigger>
        <SelectContent align="end">
          {LOCALES.map((option) => (
            <SelectItem key={option} value={option}>
              {t(LANGUAGE_KEYS[option])}
            </SelectItem>
          ))}
        </SelectContent>
      </Select>
    </div>
  );
}
