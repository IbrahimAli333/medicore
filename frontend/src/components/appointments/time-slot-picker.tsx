"use client";

import { parseISO } from "date-fns";

import { ErrorState } from "@/components/shared/error-state";
import { Skeleton } from "@/components/ui/skeleton";
import { useI18n } from "@/i18n";
import { getApiErrorMessage } from "@/lib/api/errors";
import { cn } from "@/lib/utils/cn";
import { type TimeSlot } from "@/types/appointment";

interface TimeSlotPickerProps {
  slots: TimeSlot[];
  isLoading?: boolean;
  error?: unknown;
  onRetry?: () => void;
  value?: string;
  onChange?: (start: string) => void;
  className?: string;
}

/**
 * Slot grid grouped by morning / afternoon / evening. Each slot is a button
 * sized for thumb-friendly tapping; disabled slots are visually muted.
 */
export function TimeSlotPicker({
  slots,
  isLoading,
  error,
  onRetry,
  value,
  onChange,
  className,
}: TimeSlotPickerProps) {
  const { t, formatDate } = useI18n();
  const grouped = groupByPartOfDay(slots);

  if (isLoading) {
    return (
      <div className={cn("grid grid-cols-4 gap-2 sm:grid-cols-6", className)}>
        {Array.from({ length: 18 }).map((_, i) => (
          <Skeleton key={i} className="h-9 rounded-md" />
        ))}
      </div>
    );
  }

  if (error) {
    return (
      <ErrorState
        title={t("pages.appointments.slotErrorTitle")}
        description={getApiErrorMessage(error)}
        onRetry={onRetry}
        className={className}
      />
    );
  }

  if (slots.length === 0) {
    return (
      <p className={cn("text-sm text-muted-foreground", className)}>
        {t("pages.appointments.noSlots")}
      </p>
    );
  }

  return (
    <div className={cn("space-y-4", className)}>
      {(["morning", "afternoon", "evening"] as const).map((bucket) => {
        const bucketSlots = grouped[bucket];
        if (bucketSlots.length === 0) return null;
        return (
          <div key={bucket}>
            <p className="mb-1.5 text-[10px] font-semibold uppercase tracking-widest text-muted-foreground">
              {t(`pages.appointments.slot.${bucket}` as never)}
            </p>
            <div className="grid grid-cols-4 gap-2 sm:grid-cols-6">
              {bucketSlots.map((slot) => {
                const selected = slot.start === value;
                return (
                  <button
                    key={slot.start}
                    type="button"
                    disabled={!slot.available}
                    onClick={() => onChange?.(slot.start)}
                    className={cn(
                      "rounded-md border px-2 py-2 text-sm font-medium transition-colors",
                      "focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring",
                      slot.available
                        ? "border-border bg-surface-elevated hover:border-primary/40 hover:bg-primary/5"
                        : "cursor-not-allowed border-border/40 bg-surface-sunken text-muted-foreground line-through",
                      selected &&
                        "border-primary bg-primary/15 text-foreground ring-1 ring-primary",
                    )}
                    aria-pressed={selected}
                  >
                    {formatDate(slot.start, { hour: "numeric", minute: "2-digit" })}
                  </button>
                );
              })}
            </div>
          </div>
        );
      })}
    </div>
  );
}

function groupByPartOfDay(slots: TimeSlot[]) {
  const buckets = {
    morning: [] as TimeSlot[],
    afternoon: [] as TimeSlot[],
    evening: [] as TimeSlot[],
  };
  for (const slot of slots) {
    const h = parseISO(slot.start).getHours();
    if (h < 12) buckets.morning.push(slot);
    else if (h < 17) buckets.afternoon.push(slot);
    else buckets.evening.push(slot);
  }
  return buckets;
}
