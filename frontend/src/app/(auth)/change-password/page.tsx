"use client";

import { KeyRound, Loader2 } from "lucide-react";
import Link from "next/link";

import { ChangePasswordForm } from "@/components/auth/change-password-form";
import { LanguageSwitcher } from "@/components/layout/language-switcher";
import { Button } from "@/components/ui/button";
import { routes } from "@/config/routes";
import { useI18n } from "@/i18n";
import { useLogout, useSession } from "@/lib/hooks/use-auth";

export default function ChangePasswordPage() {
  const { t } = useI18n();
  const session = useSession();
  const logout = useLogout();
  const required = Boolean(session.data?.mustChangePassword);

  return (
    <div className="space-y-6">
      <div className="flex justify-end">
        <LanguageSwitcher />
      </div>

      <header className="space-y-2">
        <h1 className="flex items-center gap-2 text-2xl font-semibold tracking-tight">
          <KeyRound className="h-5 w-5 text-primary" aria-hidden="true" />
          {t("auth.changePassword.title")}
        </h1>
        {required ? (
          <p role="status" className="rounded-md border border-warning/40 bg-warning/10 px-3 py-2 text-sm text-warning">
            {t("auth.changePassword.requiredNotice")}
          </p>
        ) : null}
        <p className="text-sm text-muted-foreground">{t("auth.changePassword.description")}</p>
      </header>

      {session.isPending ? (
        <div className="flex items-center gap-2 text-sm text-muted-foreground">
          <Loader2 className="h-4 w-4 animate-spin" />
          {t("app.loadingSession")}
        </div>
      ) : (
        <ChangePasswordForm />
      )}

      <div className="flex items-center justify-between gap-2">
        {required ? (
          <span />
        ) : (
          <Button asChild variant="ghost" size="sm">
            <Link href={routes.dashboard}>{t("auth.changePassword.backToWorkspace")}</Link>
          </Button>
        )}
        <Button type="button" variant="outline" size="sm" onClick={() => logout.mutate()}>
          {t("auth.changePassword.signOut")}
        </Button>
      </div>
    </div>
  );
}
