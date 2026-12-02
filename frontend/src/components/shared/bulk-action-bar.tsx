"use client";

import { X, type LucideIcon } from "lucide-react";

import { Button } from "@/components/ui/button";
import { useI18n } from "@/i18n";
import { cn } from "@/lib/utils/cn";

export interface BulkAction {
  id: string;
  label: string;
  icon?: LucideIcon;
  destructive?: boolean;
  disabled?: boolean;
  onSelect: () => void;
}

interface BulkActionBarProps {
  selectedCount: number;
  total?: number;
  actions: BulkAction[];
  onClear: () => void;
  className?: string;
  /** Optional label noun shown alongside the count (e.g. "departments"). */
  noun?: string;
}

/**
 * Floating bar that appears at the bottom of a list page when one or more
 * rows are selected. Anchored inside the page's main scroll area, not the
 * viewport, so it survives sidebar / topbar layout shifts.
 */
export function BulkActionBar({
  selectedCount,
  total,
  actions,
  onClear,
  noun,
  className,
}: BulkActionBarProps) {
  const { t } = useI18n();
  if (selectedCount === 0) return null;

  return (
    <div
      role="region"
      aria-label={t("shared.bulk.region")}
      className={cn(
        "sticky bottom-4 z-30 mx-auto flex w-fit max-w-full items-center gap-2 rounded-full border border-border bg-surface-elevated/95 px-3 py-2 shadow-lg backdrop-blur",
        "animate-fade-in",
        className,
      )}
    >
      <button
        type="button"
        onClick={onClear}
        className="flex h-7 w-7 items-center justify-center rounded-full text-muted-foreground hover:bg-muted hover:text-foreground focus:outline-none focus:ring-2 focus:ring-ring"
        aria-label={t("shared.bulk.clear")}
      >
        <X className="h-3.5 w-3.5" />
      </button>
      <p className="text-sm tabular-nums">
        <span className="font-semibold">{selectedCount}</span>
        {total != null ? (
          <span className="text-muted-foreground"> {t("shared.bulk.ofTotal", { total })}</span>
        ) : null}{" "}
        <span className="text-muted-foreground">
          {t("shared.bulk.selected", { noun: noun ?? t("shared.bulk.items") })}
        </span>
      </p>
      <span className="mx-1 h-5 w-px bg-border" aria-hidden />
      <div className="flex items-center gap-1">
        {actions.map((a) => {
          const Icon = a.icon;
          return (
            <Button
              key={a.id}
              size="sm"
              variant={a.destructive ? "ghost" : "secondary"}
              disabled={a.disabled}
              onClick={a.onSelect}
              className={cn(
                a.destructive && "text-destructive hover:text-destructive",
              )}
            >
              {Icon ? <Icon className="h-3.5 w-3.5" /> : null}
              {a.label}
            </Button>
          );
        })}
      </div>
    </div>
  );
}
