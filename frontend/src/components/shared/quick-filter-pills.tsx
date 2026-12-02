"use client";

import { cn } from "@/lib/utils/cn";

export interface QuickFilter {
  id: string;
  label: string;
  /** Optional count rendered as a subtle suffix chip. */
  count?: number;
}

interface QuickFilterPillsProps {
  filters: QuickFilter[];
  active: string;
  onChange: (id: string) => void;
  className?: string;
  ariaLabel?: string;
}

/**
 * Tab-like row of pre-set filter pills. Use for the top-of-list "saved views"
 * a clinical-ops user reaches for first: "All", "On duty", "On leave", etc.
 * Cheaper than a full saved-views feature and immediately useful.
 */
export function QuickFilterPills({
  filters,
  active,
  onChange,
  className,
  ariaLabel = "Quick filters",
}: QuickFilterPillsProps) {
  return (
    <div
      role="tablist"
      aria-label={ariaLabel}
      className={cn("flex flex-wrap items-center gap-1.5", className)}
    >
      {filters.map((f) => {
        const isActive = f.id === active;
        return (
          <button
            key={f.id}
            role="tab"
            type="button"
            aria-selected={isActive}
            onClick={() => onChange(f.id)}
            className={cn(
              "inline-flex h-7 items-center gap-1.5 rounded-full border px-2.5 text-xs font-medium transition-colors",
              "focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring",
              isActive
                ? "border-primary/60 bg-primary/15 text-primary"
                : "border-border bg-surface text-muted-foreground hover:border-border hover:bg-surface-elevated hover:text-foreground",
            )}
          >
            {f.label}
            {typeof f.count === "number" ? (
              <span
                className={cn(
                  "rounded-full px-1.5 text-[10px] tabular-nums",
                  isActive ? "bg-primary/20" : "bg-muted",
                )}
              >
                {f.count}
              </span>
            ) : null}
          </button>
        );
      })}
    </div>
  );
}
