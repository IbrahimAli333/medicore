"use client";

import { AlertTriangle } from "lucide-react";

import { Button } from "@/components/ui/button";
import { useI18n } from "@/i18n";
import { cn } from "@/lib/utils/cn";

interface ErrorStateProps {
  title?: string;
  description?: string;
  onRetry?: () => void;
  className?: string;
}

/**
 * Standard error block used in list pages when a query fails. Pairs with the
 * `ApiError` shape returned by `lib/api/client.ts` — pass `error.message` as
 * the description.
 */
export function ErrorState({
  title,
  description,
  onRetry,
  className,
}: ErrorStateProps) {
  const { t } = useI18n();
  const resolvedTitle = title ?? t("common.loadErrorTitle");
  const resolvedDescription = description ?? t("common.loadErrorDescription");
  return (
    <div
      role="alert"
      className={cn(
        "flex flex-col items-center justify-center gap-3 rounded-lg border border-dashed border-destructive/40 bg-destructive/5 px-6 py-10 text-center",
        className,
      )}
    >
      <span className="flex h-10 w-10 items-center justify-center rounded-full bg-destructive/10 text-destructive">
        <AlertTriangle className="h-5 w-5" />
      </span>
      <div className="space-y-1">
        <p className="text-sm font-medium">{resolvedTitle}</p>
        <p className="max-w-md text-xs text-muted-foreground">{resolvedDescription}</p>
      </div>
      {onRetry ? (
        <Button onClick={onRetry} variant="secondary" size="sm">
          {t("common.tryAgain")}
        </Button>
      ) : null}
    </div>
  );
}
