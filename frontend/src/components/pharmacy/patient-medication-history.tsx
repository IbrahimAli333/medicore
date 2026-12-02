"use client";

import { Clock, History } from "lucide-react";
import Link from "next/link";

import {
  ControlledSubstanceBadge,
  HighAlertMedicationBadge,
  MedicationOrderStatusBadge,
  MedicationPriorityBadge,
} from "@/components/pharmacy/pharmacy-badges";
import { EmptyState } from "@/components/shared/empty-state";
import { ErrorState } from "@/components/shared/error-state";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import { routes } from "@/config/routes";
import { getApiErrorMessage } from "@/lib/api/errors";
import { usePatientMedicationHistory } from "@/lib/hooks/use-pharmacy";
import { cn } from "@/lib/utils/cn";
import { formatDateTime, formatRelative } from "@/lib/utils/format";

interface PatientMedicationHistoryProps {
  patientId?: string;
  currentOrderId?: string;
  limit?: number;
}

/**
 * Compact strip of recent medication orders for one patient. Mirrors the
 * laboratory patient-lab-history pattern: dense rows, every chip carries
 * icon + label, current order highlighted for quick "what else are they on?"
 * scans during dispensing or administration.
 */
export function PatientMedicationHistory({
  patientId,
  currentOrderId,
  limit = 8,
}: PatientMedicationHistoryProps) {
  const historyQuery = usePatientMedicationHistory(patientId);
  const orders = historyQuery.data ?? [];
  const rows = [...orders]
    .sort((a, b) => b.orderedAt.localeCompare(a.orderedAt))
    .slice(0, limit);

  return (
    <Card>
      <CardHeader className="pb-3">
        <div className="flex items-center justify-between gap-2">
          <CardTitle className="flex items-center gap-2">
            <History className="h-4 w-4 text-muted-foreground" />
            Active & recent medications
          </CardTitle>
          {patientId ? (
            <Link
              href={`${routes.pharmacy.orders}?patientId=${patientId}`}
              className="text-xs text-primary hover:underline"
            >
              View all
            </Link>
          ) : null}
        </div>
        <CardDescription>
          Patient&apos;s prescription history. Click a row to open the order for verification or refill context.
        </CardDescription>
      </CardHeader>
      <CardContent>
        {historyQuery.isLoading ? (
          <div className="space-y-2">
            {Array.from({ length: 3 }).map((_, index) => (
              <Skeleton key={index} className="h-12" />
            ))}
          </div>
        ) : historyQuery.isError ? (
          <ErrorState
            title="Couldn't load medication history"
            description={getApiErrorMessage(historyQuery.error)}
            onRetry={() => historyQuery.refetch()}
          />
        ) : rows.length === 0 ? (
          <EmptyState
            icon={Clock}
            title="No medication history"
            description="Prior medication orders will appear here once they are entered."
          />
        ) : (
          <ol className="divide-y divide-border rounded-lg border border-border bg-surface">
            {rows.map((order) => {
              const isCurrent = order.id === currentOrderId;
              return (
                <li key={order.id}>
                  <Link
                    href={routes.pharmacy.orderDetail(order.id)}
                    className={cn(
                      "flex items-center gap-3 px-3 py-2 text-sm transition-colors hover:bg-accent/40",
                      isCurrent && "bg-primary/5",
                    )}
                  >
                    <div className="flex min-w-0 flex-1 flex-col leading-tight">
                      <span className="truncate">
                        <span className="font-mono text-xs text-muted-foreground">
                          {order.orderNumber}
                        </span>
                        <span className="ml-2 font-medium">{order.medicationName}</span>
                        <span className="ml-2 text-xs text-muted-foreground">
                          {order.dose}
                          {order.doseUnit ? ` ${order.doseUnit}` : ""} · {order.frequency}
                        </span>
                      </span>
                      <span
                        className="text-[11px] text-muted-foreground"
                        title={formatDateTime(order.orderedAt)}
                      >
                        Ordered {formatRelative(order.orderedAt)} by {order.prescribingProviderName}
                        {order.refillsRemaining > 0
                          ? ` · ${order.refillsRemaining} refill${order.refillsRemaining === 1 ? "" : "s"} left`
                          : ""}
                      </span>
                    </div>
                    <div className="flex shrink-0 flex-wrap items-center gap-1.5">
                      <MedicationPriorityBadge priority={order.priority} />
                      {order.controlledSubstance ? (
                        <ControlledSubstanceBadge schedule={order.controlledSchedule} />
                      ) : null}
                      {order.highAlert ? <HighAlertMedicationBadge /> : null}
                      <MedicationOrderStatusBadge status={order.status} />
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
