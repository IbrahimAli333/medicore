"use client";

import { ShieldAlert } from "lucide-react";

import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import { type TranslationKey, useI18n } from "@/i18n";
import { useUserLoginFailures } from "@/lib/hooks/use-users";
import { formatDateTime, formatRelative } from "@/lib/utils/format";

const REASON_KEYS: Record<string, TranslationKey> = {
  invalid_password: "workforce.loginFailures.reason.invalid_password",
  inactive_account: "workforce.loginFailures.reason.inactive_account",
  rate_limited: "workforce.loginFailures.reason.rate_limited",
  unknown_account: "workforce.loginFailures.reason.unknown_account",
};

/** Admin-only review of an account's failed sign-ins (GET /users/{id}/login-failures). */
export function LoginFailuresCard({ userId }: { userId: string }) {
  const { t, locale } = useI18n();
  const failures = useUserLoginFailures(userId);

  function reasonLabel(reason: string): string {
    const key = REASON_KEYS[reason];
    return key ? t(key) : reason;
  }

  return (
    <Card>
      <CardHeader className="pb-3">
        <CardTitle className="flex items-center gap-2 text-base">
          <ShieldAlert className="h-4 w-4 text-muted-foreground" />
          {t("workforce.loginFailures.title")}
        </CardTitle>
        <CardDescription>{t("workforce.loginFailures.description")}</CardDescription>
      </CardHeader>
      <CardContent className="text-sm">
        {failures.isLoading ? (
          <Skeleton className="h-16" />
        ) : failures.isError ? (
          <p role="alert" className="text-xs text-destructive">
            {t("workforce.loginFailures.loadError")}
          </p>
        ) : !failures.data?.length ? (
          <p className="text-xs text-muted-foreground">{t("workforce.loginFailures.empty")}</p>
        ) : (
          <ul className="divide-y divide-border/50">
            {failures.data.map((failure) => (
              <li key={failure.id} className="flex flex-col gap-0.5 py-1.5">
                <span className="font-medium">{reasonLabel(failure.reason)}</span>
                <span
                  className="text-xs text-muted-foreground"
                  title={formatDateTime(failure.occurredAt, undefined, locale)}
                >
                  {formatRelative(failure.occurredAt, locale)}
                  {failure.ipAddress ? ` · ${t("workforce.loginFailures.from", { ip: failure.ipAddress })}` : null}
                </span>
              </li>
            ))}
          </ul>
        )}
      </CardContent>
    </Card>
  );
}
