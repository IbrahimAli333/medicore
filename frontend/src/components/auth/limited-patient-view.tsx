"use client";

import { EyeOff, Info } from "lucide-react";

import { useI18n } from "@/i18n";
import { cn } from "@/lib/utils/cn";

interface LimitedPatientViewProps {
  /** Optional override copy. Defaults to the scoped-access banner. */
  description?: string;
  className?: string;
}

/**
 * Visual scope marker for surfaces that show a reduced subset of patient data
 * (e.g. a lab tech viewing patient context limited to the chart fields needed
 * to identify a specimen, instead of the full chart).
 *
 * The visual treatment is intentionally low-weight — a single muted band above
 * the content — because it sits on every PHI-bearing pane the user opens and
 * shouldn't compete with operational signal.
 */
export function LimitedPatientView({ description, className }: LimitedPatientViewProps) {
  const { t } = useI18n();

  return (
    <div
      className={cn(
        "flex items-start gap-2 rounded-md border border-border bg-surface-elevated px-3 py-2 text-xs text-muted-foreground",
        className,
      )}
      role="note"
    >
      <EyeOff className="mt-0.5 h-3.5 w-3.5 shrink-0" />
      <div className="flex-1">
        <p className="font-semibold text-foreground">{t("shared.limitedView.title")}</p>
        <p className="mt-0.5">{description ?? t("shared.limitedView.description")}</p>
      </div>
      <Info className="mt-0.5 h-3.5 w-3.5 shrink-0 opacity-60" />
    </div>
  );
}
