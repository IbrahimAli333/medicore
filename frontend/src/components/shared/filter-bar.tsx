"use client";

import { Search, X } from "lucide-react";
import * as React from "react";

import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { cn } from "@/lib/utils/cn";
import { useI18n } from "@/i18n";

export interface FilterOption {
  value: string;
  label: string;
}

export interface FilterDef {
  /** Stable id used to read/write the value. */
  id: string;
  /** Label shown on the trigger when no value is selected. */
  label: string;
  options: FilterOption[];
  /** Width hint for the select trigger. */
  width?: string;
}

interface FilterBarProps {
  search?: string;
  onSearchChange?: (value: string) => void;
  searchPlaceholder?: string;
  filters?: FilterDef[];
  values?: Record<string, string>;
  onChange?: (id: string, value: string) => void;
  onReset?: () => void;
  /** Extra slot (e.g. date range button) appended after filters. */
  trailing?: React.ReactNode;
  className?: string;
  /** Stick to the top of the scrolling area. */
  sticky?: boolean;
}

/**
 * Standardized filter row used by every list page. Owns its own DOM layout
 * but is fully controlled — callers manage state (typically via URL search
 * params or a Zustand slice) so deep links survive refreshes.
 */
export function FilterBar({
  search,
  onSearchChange,
  searchPlaceholder = "Search…",
  filters = [],
  values = {},
  onChange,
  onReset,
  trailing,
  className,
  sticky,
}: FilterBarProps) {
  const { t } = useI18n();
  const hasActive =
    (search && search.length > 0) ||
    filters.some((f) => values[f.id] && values[f.id] !== "all");

  return (
    <div
      className={cn(
        "flex flex-col gap-2 rounded-lg border border-border bg-surface px-3 py-2.5 sm:flex-row sm:items-center",
        sticky && "sticky top-14 z-20 backdrop-blur",
        className,
      )}
    >
      {onSearchChange ? (
        <div className="relative flex-1 min-w-0">
          <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-muted-foreground" />
          <Input
            value={search ?? ""}
            onChange={(e) => onSearchChange(e.target.value)}
            placeholder={searchPlaceholder}
            className="pl-9"
            aria-label={searchPlaceholder}
          />
        </div>
      ) : null}

      <div className="flex flex-wrap items-center gap-2">
        {filters.map((f) => (
          <Select
            key={f.id}
            value={values[f.id] ?? "all"}
            onValueChange={(v) => onChange?.(f.id, v)}
          >
            <SelectTrigger
              className={cn("h-9", f.width ?? "w-[160px]")}
              aria-label={f.label}
            >
              <SelectValue placeholder={f.label} />
            </SelectTrigger>
            <SelectContent>
              <SelectItem value="all">{t("common.all")}</SelectItem>
              {f.options.map((opt) => (
                <SelectItem key={opt.value} value={opt.value}>
                  {opt.label}
                </SelectItem>
              ))}
            </SelectContent>
          </Select>
        ))}
        {trailing}
        {hasActive && onReset ? (
          <Button variant="ghost" size="sm" onClick={onReset}>
            <X className="h-3.5 w-3.5" /> {t("common.clear")}
          </Button>
        ) : null}
      </div>
    </div>
  );
}
