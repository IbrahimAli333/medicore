"use client";

import { AlertTriangle } from "lucide-react";
import { useEffect } from "react";

import { Button } from "@/components/ui/button";
import { useI18n } from "@/i18n";

export default function RootError({
  error,
  reset,
}: {
  error: Error & { digest?: string };
  reset: () => void;
}) {
  const { t } = useI18n();

  useEffect(() => {
    // TODO: ship to error reporting (Sentry/Datadog) once wired.
    console.error(error);
  }, [error]);

  return (
    <div className="flex min-h-screen flex-col items-center justify-center gap-4 px-6 text-center">
      <div className="flex h-12 w-12 items-center justify-center rounded-full bg-destructive/10 text-destructive">
        <AlertTriangle className="h-6 w-6" />
      </div>
      <h1 className="text-xl font-semibold tracking-tight">{t("app.error.title")}</h1>
      <p className="max-w-md text-sm text-muted-foreground">{t("app.error.description")}</p>
      {error.digest ? (
        <p className="font-mono text-xs text-muted-foreground">
          {t("app.error.reference", { digest: error.digest })}
        </p>
      ) : null}
      <Button onClick={reset} variant="secondary" className="mt-2">
        {t("common.tryAgain")}
      </Button>
    </div>
  );
}
