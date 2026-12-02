"use client";

import {
  Archive,
  CheckCircle2,
  Clock3,
  Microscope,
  PackageCheck,
  TestTube2,
  Truck,
} from "lucide-react";

import { SpecimenStatusBadge } from "@/components/laboratory/lab-status-badge";
import { cn } from "@/lib/utils/cn";
import { formatDateTime } from "@/lib/utils/format";
import { type LabOrder, type SpecimenStatus } from "@/types/laboratory";

const STEPS: Array<{
  key: SpecimenStatus;
  label: string;
  icon: typeof Clock3;
}> = [
  { key: "ordered", label: "Ordered", icon: Clock3 },
  { key: "collected", label: "Collected", icon: TestTube2 },
  { key: "in_transit", label: "Transit", icon: Truck },
  { key: "received", label: "Received", icon: PackageCheck },
  { key: "processing", label: "Processing", icon: Microscope },
  { key: "stored", label: "Stored", icon: Archive },
];

const STEP_INDEX = new Map(STEPS.map((step, index) => [step.key, index]));

export function SpecimenTimeline({ order }: { order: LabOrder }) {
  const specimen = order.specimen;
  const status = specimen?.status ?? "ordered";
  const activeIndex = STEP_INDEX.get(status) ?? 0;

  return (
    <div className="rounded-lg border border-border bg-surface p-4">
      <div className="mb-4 flex flex-col gap-2 sm:flex-row sm:items-start sm:justify-between">
        <div>
          <p className="text-sm font-semibold">Specimen chain of custody</p>
          <p className="text-xs text-muted-foreground">
            {specimen?.accessionNumber ?? "No accession assigned"} - {order.panelName}
          </p>
        </div>
        <SpecimenStatusBadge status={status} />
      </div>

      <ol className="grid gap-3 md:grid-cols-6">
        {STEPS.map((step, index) => {
          const complete = index < activeIndex || status === "stored";
          const active = index === activeIndex && status !== "stored";
          const Icon = complete ? CheckCircle2 : step.icon;
          return (
            <li key={step.key} className="relative">
              <div
                className={cn(
                  "flex min-h-[86px] flex-col gap-2 rounded-md border px-3 py-2",
                  complete && "border-success/30 bg-success/5 text-success",
                  active && "border-primary/40 bg-primary/5 text-primary ring-1 ring-primary/20",
                  !complete && !active && "border-border bg-surface-sunken text-muted-foreground",
                )}
              >
                <div className="flex items-center justify-between gap-2">
                  <span className="text-xs font-semibold uppercase tracking-wide">
                    {step.label}
                  </span>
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

      {specimen?.conditions?.length ? (
        <div className="mt-3 rounded-md border border-warning/30 bg-warning/5 px-3 py-2 text-xs text-warning">
          Specimen notes: {specimen.conditions.join(", ")}
        </div>
      ) : null}
    </div>
  );
}

function stepTime(order: LabOrder, step: SpecimenStatus): string {
  const specimen = order.specimen;
  if (step === "ordered") return formatDateTime(order.requestedAt, "MMM d, h:mm a");
  if (step === "collected") return formatDateTime(specimen?.collectedAt ?? order.collectedAt, "MMM d, h:mm a");
  if (step === "received") return formatDateTime(specimen?.receivedAt, "MMM d, h:mm a");
  if (step === "processing" && order.status === "processing") return "Analyzer run active";
  if (step === "stored" && order.reportedAt) return formatDateTime(order.reportedAt, "MMM d, h:mm a");
  return "Pending";
}
