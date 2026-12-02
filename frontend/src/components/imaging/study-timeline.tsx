"use client";

import {
  CalendarClock,
  CheckCircle2,
  ClipboardCheck,
  ScanLine,
  UserCheck,
} from "lucide-react";

import { ImagingOrderStatusBadge } from "@/components/imaging/imaging-badges";
import { cn } from "@/lib/utils/cn";
import { formatDateTime } from "@/lib/utils/format";
import { type ImagingOrder, type ImagingOrderStatus } from "@/types/imaging";

const STEPS: Array<{ key: ImagingOrderStatus; label: string; icon: typeof CalendarClock }> = [
  { key: "ordered", label: "Ordered", icon: ClipboardCheck },
  { key: "scheduled", label: "Scheduled", icon: CalendarClock },
  { key: "checked_in", label: "Checked in", icon: UserCheck },
  { key: "in_progress", label: "In progress", icon: ScanLine },
  { key: "completed", label: "Completed", icon: CheckCircle2 },
];

const STEP_INDEX = new Map<ImagingOrderStatus, number>(STEPS.map((step, index) => [step.key, index]));

export function StudyTimeline({ order }: { order: ImagingOrder }) {
  const isCancelled = order.status === "cancelled";
  const activeIndex = STEP_INDEX.get(order.status) ?? 0;

  return (
    <div className="rounded-lg border border-border bg-surface p-4">
      <div className="mb-4 flex flex-col gap-2 sm:flex-row sm:items-start sm:justify-between">
        <div>
          <p className="text-sm font-semibold">Imaging workflow</p>
          <p className="text-xs text-muted-foreground">
            {order.modalityName} · {order.studyDescription}
          </p>
        </div>
        <ImagingOrderStatusBadge status={order.status} />
      </div>

      <ol className="grid gap-3 md:grid-cols-5">
        {STEPS.map((step, index) => {
          const complete = !isCancelled && (index < activeIndex || order.status === "completed");
          const active = !isCancelled && index === activeIndex && order.status !== "completed";
          const Icon = complete ? CheckCircle2 : step.icon;
          return (
            <li key={step.key}>
              <div
                className={cn(
                  "flex min-h-[82px] flex-col gap-2 rounded-md border px-3 py-2",
                  complete && "border-success/30 bg-success/5 text-success",
                  active && "border-primary/40 bg-primary/5 text-primary ring-1 ring-primary/20",
                  !complete && !active && "border-border bg-surface-sunken text-muted-foreground",
                  isCancelled && "border-destructive/30 bg-destructive/5 text-destructive",
                )}
              >
                <div className="flex items-center justify-between gap-2">
                  <span className="text-xs font-semibold uppercase tracking-wide">{step.label}</span>
                  <Icon className="h-4 w-4" />
                </div>
                <p className="text-[11px] leading-4 text-muted-foreground">{stepTime(order, step.key)}</p>
              </div>
            </li>
          );
        })}
      </ol>
    </div>
  );
}

function stepTime(order: ImagingOrder, step: ImagingOrderStatus): string {
  if (step === "ordered") return formatDateTime(order.orderedAt, "MMM d, h:mm a");
  if (step === "scheduled" && order.scheduledStartAt) return formatDateTime(order.scheduledStartAt, "MMM d, h:mm a");
  if (step === "checked_in" && order.checkedInAt) return formatDateTime(order.checkedInAt, "MMM d, h:mm a");
  if (step === "in_progress" && order.startedAt) return formatDateTime(order.startedAt, "MMM d, h:mm a");
  if (step === "completed" && order.completedAt) return formatDateTime(order.completedAt, "MMM d, h:mm a");
  return "Pending";
}
