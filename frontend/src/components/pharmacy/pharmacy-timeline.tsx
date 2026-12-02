"use client";

import {
  Ban,
  BadgeCheck,
  CheckCircle2,
  ClipboardList,
  Clock,
  PackageCheck,
  Syringe,
} from "lucide-react";

import { MedicationOrderStatusBadge } from "@/components/pharmacy/pharmacy-badges";
import { cn } from "@/lib/utils/cn";
import { formatDateTime } from "@/lib/utils/format";
import { type MedicationOrder, type MedicationOrderStatus } from "@/types/pharmacy";

const STEPS: Array<{
  key: MedicationOrderStatus;
  label: string;
  icon: typeof ClipboardList;
}> = [
  { key: "ordered", label: "Ordered", icon: ClipboardList },
  { key: "verified", label: "Verified", icon: BadgeCheck },
  { key: "dispensing", label: "Dispensing", icon: PackageCheck },
  { key: "dispensed", label: "Dispensed", icon: PackageCheck },
  { key: "administered", label: "Administered", icon: Syringe },
];

const STEP_INDEX = new Map<MedicationOrderStatus, number>(
  STEPS.map((step, index) => [step.key, index]),
);

/**
 * Horizontal workflow stepper for a medication order. Matches the laboratory
 * specimen-timeline layout so techs/pharmacists/nurses read the same step
 * language across modules. Terminal states (cancelled / expired) shade the
 * whole strip in destructive/muted to communicate the order is closed.
 */
export function PharmacyTimeline({ order }: { order: MedicationOrder }) {
  const terminal = order.status === "cancelled" || order.status === "expired";
  const activeIndex = STEP_INDEX.get(order.status) ?? 0;

  return (
    <div className="rounded-lg border border-border bg-surface p-4">
      <div className="mb-4 flex flex-col gap-2 sm:flex-row sm:items-start sm:justify-between">
        <div>
          <p className="text-sm font-semibold">Medication workflow</p>
          <p className="text-xs text-muted-foreground">
            <span className="font-mono">{order.orderNumber}</span> · {order.medicationName}
          </p>
        </div>
        <MedicationOrderStatusBadge status={order.status} />
      </div>

      <ol className="grid gap-3 md:grid-cols-5">
        {STEPS.map((step, index) => {
          const complete = !terminal && (index < activeIndex || order.status === "administered");
          const active = !terminal && index === activeIndex;
          const Icon = complete ? CheckCircle2 : step.icon;
          return (
            <li key={step.key}>
              <div
                className={cn(
                  "flex min-h-[82px] flex-col gap-2 rounded-md border px-3 py-2",
                  complete && "border-success/30 bg-success/5 text-success",
                  active && "border-primary/40 bg-primary/5 text-primary ring-1 ring-primary/20",
                  !complete && !active && "border-border bg-surface-sunken text-muted-foreground",
                  terminal && "border-destructive/30 bg-destructive/5 text-destructive",
                )}
              >
                <div className="flex items-center justify-between gap-2">
                  <span className="text-xs font-semibold uppercase tracking-wide">{step.label}</span>
                  <Icon className="h-4 w-4" />
                </div>
                <p className="text-[11px] leading-4 text-muted-foreground">
                  {stepTime(order, step.key)}
                </p>
              </div>
            </li>
          );
        })}
      </ol>

      {terminal ? (
        <div className="mt-3 inline-flex items-center gap-2 rounded-md border border-destructive/40 bg-destructive/5 px-3 py-2 text-xs text-destructive">
          {order.status === "cancelled" ? <Ban className="h-3.5 w-3.5" /> : <Clock className="h-3.5 w-3.5" />}
          <span className="font-medium uppercase tracking-wide">
            {order.status === "cancelled" ? "Cancelled" : "Expired"}
          </span>
          {order.cancelReason ? <span className="text-muted-foreground">— {order.cancelReason}</span> : null}
          {order.cancelledAt ? (
            <span className="ml-auto text-muted-foreground">{formatDateTime(order.cancelledAt)}</span>
          ) : null}
        </div>
      ) : null}
    </div>
  );
}

function stepTime(order: MedicationOrder, step: MedicationOrderStatus): string {
  if (step === "ordered") return formatDateTime(order.orderedAt, "MMM d, h:mm a");
  if (step === "verified" && order.verifiedAt) return formatDateTime(order.verifiedAt, "MMM d, h:mm a");
  if (step === "dispensing" && order.dispensingStartedAt)
    return formatDateTime(order.dispensingStartedAt, "MMM d, h:mm a");
  if (step === "dispensed" && order.dispensedAt) return formatDateTime(order.dispensedAt, "MMM d, h:mm a");
  if (step === "administered" && order.administeredAt)
    return formatDateTime(order.administeredAt, "MMM d, h:mm a");
  return "Pending";
}
