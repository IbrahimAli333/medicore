"use client";

import { LoginForm } from "@/components/auth/login-form";
import { LanguageSwitcher } from "@/components/layout/language-switcher";
import { useI18n } from "@/i18n";

export default function LoginPage() {
  const { t } = useI18n();

  return (
    <div className="space-y-6">
      <div className="flex justify-end">
        <LanguageSwitcher />
      </div>

      <header className="space-y-2">
        <h1 className="text-2xl font-semibold tracking-tight">{t("auth.login.title")}</h1>
        <p className="text-sm text-muted-foreground">{t("auth.login.description")}</p>
      </header>

      <LoginForm />
    </div>
  );
}
