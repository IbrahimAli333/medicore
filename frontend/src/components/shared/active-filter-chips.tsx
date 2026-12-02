"use client";

import { X } from "lucide-react";

import { useI18n } from "@/i18n";
import { cn } from "@/lib/utils/cn";

export interface ActiveFilterChip {
  id: string;
  /** Short label rendered as "<label>: <value>". */
  label: string;
  value: string;
  onClear: () => void;
}

interface ActiveFilterChipsProps {
  chips: (ActiveFilterChip | null | undefined | false)[];
  onClearAll?: () => void;
  className?: string;
}

/**
 * Inline chip strip showing every active filter with a per-chip clear button.
 * Real hospital admin UIs surface this so users see at a glance what's
 * narrowing their result set.
 */
export function ActiveFilterChips({
  chips,
  onClearAll,
  className,
}: ActiveFilterChipsProps) {
  const { t } = useI18n();
  const active = chips.filter(Boolean) as ActiveFilterChip[];
  if (active.length === 0) return null;

  return (
    <div className={cn("flex flex-wrap items-center gap-1.5", className)}>
      {active.map((chip) => (
        <button
          key={chip.id}
          type="button"
          onClick={chip.onClear}
          className="group inline-flex items-center gap-1 rounded-md border border-border bg-surface-elevated px-2 py-0.5 text-[11px] text-foreground transition-colors hover:border-destructive/40 hover:bg-destructive/10 focus:outline-none focus:ring-2 focus:ring-ring"
          aria-label={t("common.clearFilter", { label: chip.label, value: chip.value })}
        >
          <span className="text-muted-foreground">{chip.label}:</span>
          <span className="font-medium">{chip.value}</span>
          <X className="h-3 w-3 text-muted-foreground group-hover:text-destructive" />
        </button>
      ))}
      {onClearAll && active.length > 1 ? (
        <button
          type="button"
          onClick={onClearAll}
          className="text-[11px] text-muted-foreground hover:text-foreground focus:outline-none focus:underline"
        >
          {t("common.clearAll")}
        </button>
      ) : null}
    </div>
  );
}
