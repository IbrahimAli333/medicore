"use client";

import Link from "next/link";

import { Button } from "@/components/ui/button";
import { routes } from "@/config/routes";
import { useI18n } from "@/i18n";

export default function ForgotPasswordPage() {
  const { t } = useI18n();
  return (
    <div className="space-y-6">
      <header className="space-y-2">
        <h1 className="text-2xl font-semibold tracking-tight">{t("auth.forgotPassword.title")}</h1>
        <p className="text-sm text-muted-foreground">{t("auth.forgotPassword.description")}</p>
      </header>

      <Button asChild className="w-full">
        <Link href={routes.login}>{t("auth.forgotPassword.backToSignIn")}</Link>
      </Button>
    </div>
  );
}
