"use client";

import { Clock, History } from "lucide-react";
import Link from "next/link";

import {
  LabOrderStatusBadge,
  LabPriorityBadge,
  ResultFlagChip,
} from "@/components/laboratory/lab-badges";
import { EmptyState } from "@/components/shared/empty-state";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { routes } from "@/config/routes";
import { cn } from "@/lib/utils/cn";
import { formatDateTime, formatRelative } from "@/lib/utils/format";
import { type LabOrder, type ResultFlag } from "@/types/laboratory";

interface PatientLabHistoryProps {
  patientId: string;
  /** Order to highlight (typically the one currently being viewed). */
  currentOrderId?: string;
  orders: LabOrder[];
  /** Trim to this many rows. */
  limit?: number;
}

/**
 * Compact strip of recent lab orders for one patient. Designed to live at
 * the bottom of an order detail page and on the patient chart's "Labs" tab.
 *
 * Each row shows order #, panel, priority, status, the most extreme result
 * flag observed in the order, and a relative timestamp.
 */
export function PatientLabHistory({
  patientId,
  currentOrderId,
  orders,
  limit = 6,
}: PatientLabHistoryProps) {
  const sorted = [...orders].sort((a, b) =>
    b.requestedAt.localeCompare(a.requestedAt),
  );
  const rows = sorted.slice(0, limit);

  return (
    <Card>
      <CardHeader className="pb-3">
        <div className="flex items-center justify-between gap-2">
          <CardTitle className="flex items-center gap-2">
            <History className="h-4 w-4 text-muted-foreground" />
            Recent lab orders
          </CardTitle>
          <Link
            href={`${routes.laboratory.orders}?patientId=${patientId}`}
            className="text-xs text-primary hover:underline"
          >
            View all
          </Link>
        </div>
        <CardDescription>
          Recent panels for this patient. Click a row to open the result detail.
        </CardDescription>
      </CardHeader>
      <CardContent>
        {rows.length === 0 ? (
          <EmptyState
            icon={Clock}
            title="No prior lab orders"
            description="This patient has no other lab activity on record."
          />
        ) : (
          <ol className="divide-y divide-border rounded-lg border border-border bg-surface">
            {rows.map((o) => {
              const worstFlag = pickWorstFlag(o);
              const isCurrent = o.id === currentOrderId;
              return (
                <li key={o.id}>
                  <Link
                    href={routes.laboratory.orderDetail(o.id)}
                    className={cn(
                      "flex items-center gap-3 px-3 py-2 text-sm transition-colors hover:bg-accent/40",
                      isCurrent && "bg-primary/5",
                    )}
                  >
                    <span className="flex w-[80px] shrink-0 items-center">
                      <LabPriorityBadge priority={o.priority} />
                    </span>
                    <div className="flex min-w-0 flex-1 flex-col leading-tight">
                      <span className="truncate">
                        <span className="font-mono text-xs text-muted-foreground">
                          {o.orderNumber}
                        </span>
                        <span className="ml-2 font-medium">{o.panelCode}</span>
                        <span className="ml-2 text-xs text-muted-foreground">
                          {o.panelName}
                        </span>
                      </span>
                      <span
                        className="text-[11px] text-muted-foreground"
                        title={formatDateTime(o.requestedAt)}
                      >
                        Ordered {formatRelative(o.requestedAt)} by {o.orderedByName}
                      </span>
                    </div>
                    <div className="flex shrink-0 items-center gap-1.5">
                      {worstFlag ? <ResultFlagChip flag={worstFlag} compact /> : null}
                      <LabOrderStatusBadge status={o.status} />
                    </div>
                  </Link>
                </li>
              );
            })}
          </ol>
        )}
      </CardContent>
    </Card>
  );
}

/* Pick the most "abnormal" flag observed in an order's results. Critical
 * trumps high/low which trumps abnormal which trumps normal. */
function pickWorstFlag(order: LabOrder): ResultFlag | null {
  const flags = order.results.map((r) => r.flag);
  if (flags.length === 0) return null;
  const priority: ResultFlag[] = [
    "critical_high",
    "critical_low",
    "abnormal",
    "high",
    "low",
    "normal",
    "pending",
  ];
  for (const p of priority) if (flags.includes(p)) return p;
  return flags[0] ?? null;
}
