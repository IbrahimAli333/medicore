"use client";

import {
  addDays,
  isSameDay,
  parseISO,
  startOfWeek,
} from "date-fns";
import { useRouter } from "next/navigation";
import { useMemo } from "react";

import { cn } from "@/lib/utils/cn";
import { formatDate } from "@/lib/utils/format";
import { routes } from "@/config/routes";
import { type Appointment } from "@/types/appointment";

interface WeekViewProps {
  /** Anchor date — the week containing it is rendered. */
  anchor: Date;
  appointments: Appointment[];
  /** Hour at which the column starts. Default 7. */
  startHour?: number;
  /** Hour at which the column ends. Default 20 (8pm). */
  endHour?: number;
  className?: string;
}

/**
 * Calendar-ready week view skeleton. Renders a 7-day grid with hourly rows.
 * Each appointment is positioned absolutely by its start time + duration.
 *
 * Designed to be replaced with FullCalendar / @schedule-x / Tremor calendar
 * once the product needs drag-rescheduling, but the data contract
 * (`Appointment`) stays the same.
 */
export function WeekView({
  anchor,
  appointments,
  startHour = 7,
  endHour = 20,
  className,
}: WeekViewProps) {
  const router = useRouter();
  const days = useMemo(() => {
    const monday = startOfWeek(anchor, { weekStartsOn: 1 });
    return Array.from({ length: 7 }, (_, i) => addDays(monday, i));
  }, [anchor]);

  const hours = useMemo(
    () => Array.from({ length: endHour - startHour }, (_, i) => startHour + i),
    [startHour, endHour],
  );

  return (
    <div
      className={cn(
        "overflow-hidden rounded-lg border border-border bg-surface",
        className,
      )}
    >
      {/* day header */}
      <div className="grid grid-cols-[64px_repeat(7,minmax(0,1fr))] border-b border-border bg-surface-elevated">
        <div />
        {days.map((d) => (
          <div
            key={d.toISOString()}
            className={cn(
              "px-2 py-2 text-center",
              isSameDay(d, new Date()) && "bg-primary/5",
            )}
          >
            <p className="text-[10px] uppercase tracking-widest text-muted-foreground">
              {formatDate(d, "EEE")}
            </p>
            <p
              className={cn(
                "text-sm font-medium",
                isSameDay(d, new Date()) && "text-primary",
              )}
            >
              {formatDate(d, "d")}
            </p>
          </div>
        ))}
      </div>

      {/* hour grid */}
      <div className="relative grid grid-cols-[64px_repeat(7,minmax(0,1fr))]">
        {/* hour labels column */}
        <div>
          {hours.map((h) => (
            <div
              key={h}
              className="h-14 border-b border-border/60 px-2 text-right text-[10px] text-muted-foreground"
            >
              {formatDate(new Date(new Date().setHours(h, 0, 0, 0)), "HH:mm")}
            </div>
          ))}
        </div>

        {/* day columns with appointments */}
        {days.map((d) => {
          const dayAppointments = appointments.filter((a) =>
            isSameDay(parseISO(a.startAt), d),
          );
          return (
            <div key={d.toISOString()} className="relative border-l border-border">
              {hours.map((h) => (
                <div
                  key={h}
                  className="h-14 border-b border-border/60"
                  aria-hidden
                />
              ))}
              {dayAppointments.map((a) => {
                const start = parseISO(a.startAt);
                const minutesFromTop =
                  (start.getHours() - startHour) * 60 + start.getMinutes();
                const top = (minutesFromTop / 60) * 56; // 56px per hour (h-14)
                const height = Math.max(24, (a.durationMinutes / 60) * 56);
                if (start.getHours() < startHour || start.getHours() >= endHour) {
                  return null;
                }
                return (
                  <button
                    key={a.id}
                    type="button"
                    onClick={() =>
                      router.push(routes.appointments.detail(a.id))
                    }
                    className={cn(
                      "absolute inset-x-1 overflow-hidden rounded-md border px-2 py-1 text-left text-[11px] leading-tight transition-colors",
                      "focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring",
                      tonesByStatus(a.status),
                    )}
                    style={{ top, height }}
                  >
                    <p className="truncate font-medium">{a.patientName}</p>
                    <p className="truncate opacity-80">
                      {a.doctorName.replace(/^Dr\.\s*/, "")} · {a.departmentName}
                    </p>
                  </button>
                );
              })}
            </div>
          );
        })}
      </div>
    </div>
  );
}

function tonesByStatus(status: Appointment["status"]): string {
  switch (status) {
    case "checked_in":
    case "in_progress":
      return "border-warning/40 bg-warning/15 text-warning";
    case "completed":
      return "border-success/40 bg-success/10 text-success";
    case "cancelled":
    case "no_show":
      return "border-destructive/40 bg-destructive/10 text-destructive";
    case "confirmed":
      return "border-primary/40 bg-primary/15 text-primary";
    case "scheduled":
    default:
      return "border-border bg-surface-elevated text-foreground";
  }
}
