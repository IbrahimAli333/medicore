"use client";

import { Rows2, Rows3 } from "lucide-react";

import { Button } from "@/components/ui/button";
import { useI18n } from "@/i18n";
import { cn } from "@/lib/utils/cn";

export type TableDensity = "comfortable" | "compact";

interface DensityToggleProps {
  value: TableDensity;
  onChange: (value: TableDensity) => void;
  className?: string;
}

/**
 * Two-button segmented control for switching table row density. The current
 * mode persists per-page via `useLocalStorage` at the call site.
 */
export function DensityToggle({
  value,
  onChange,
  className,
}: DensityToggleProps) {
  const { t } = useI18n();
  return (
    <div
      role="radiogroup"
      aria-label={t("common.tableDensity")}
      className={cn(
        "inline-flex items-center rounded-md border border-border bg-surface p-0.5",
        className,
      )}
    >
      <Button
        type="button"
        variant="ghost"
        size="sm"
        role="radio"
        aria-checked={value === "comfortable"}
        onClick={() => onChange("comfortable")}
        className={cn(
          "h-7 px-2",
          value === "comfortable" && "bg-surface-elevated text-foreground shadow-sm",
        )}
      >
        <Rows2 className="h-3.5 w-3.5" />
        <span className="sr-only">{t("common.comfortable")}</span>
      </Button>
      <Button
        type="button"
        variant="ghost"
        size="sm"
        role="radio"
        aria-checked={value === "compact"}
        onClick={() => onChange("compact")}
        className={cn(
          "h-7 px-2",
          value === "compact" && "bg-surface-elevated text-foreground shadow-sm",
        )}
      >
        <Rows3 className="h-3.5 w-3.5" />
        <span className="sr-only">{t("common.compact")}</span>
      </Button>
    </div>
  );
}
