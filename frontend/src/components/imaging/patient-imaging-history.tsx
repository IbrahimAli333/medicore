"use client";

import { Clock, History } from "lucide-react";
import Link from "next/link";

import {
  FindingSeverityChip,
  ImagingOrderStatusBadge,
  ImagingPriorityBadge,
  ModalityChip,
  ReportStatusBadge,
} from "@/components/imaging/imaging-badges";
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
import { type ImagingOrder } from "@/types/imaging";

interface PatientImagingHistoryProps {
  patientId: string;
  currentOrderId?: string;
  orders: ImagingOrder[];
  limit?: number;
}

export function PatientImagingHistory({
  patientId,
  currentOrderId,
  orders,
  limit = 6,
}: PatientImagingHistoryProps) {
  const rows = [...orders]
    .sort((a, b) => b.orderedAt.localeCompare(a.orderedAt))
    .slice(0, limit);

  return (
    <Card>
      <CardHeader className="pb-3">
        <div className="flex items-center justify-between gap-2">
          <CardTitle className="flex items-center gap-2">
            <History className="h-4 w-4 text-muted-foreground" />
            Patient imaging history
          </CardTitle>
          <Link
            href={`${routes.imaging.orders}?patientId=${patientId}`}
            className="text-xs text-primary hover:underline"
          >
            View all
          </Link>
        </div>
        <CardDescription>Prior studies returned by the live radiology history endpoint.</CardDescription>
      </CardHeader>
      <CardContent>
        {rows.length === 0 ? (
          <EmptyState
            icon={Clock}
            title="No imaging history"
            description="Completed patient studies will appear here."
          />
        ) : (
          <ol className="divide-y divide-border rounded-lg border border-border bg-surface">
            {rows.map((order) => {
              const isCurrent = order.id === currentOrderId;
              return (
                <li key={order.id}>
                  <Link
                    href={routes.imaging.orderDetail(order.id)}
                    className={cn(
                      "flex flex-col gap-2 px-3 py-2 text-sm transition-colors hover:bg-accent/40 md:flex-row md:items-center",
                      isCurrent && "bg-primary/5",
                    )}
                  >
                    <div className="flex min-w-0 flex-1 flex-col">
                      <span className="truncate">
                        <span className="font-mono text-xs text-muted-foreground">{order.orderNumber}</span>
                        <span className="ml-2 font-medium">{order.studyDescription}</span>
                      </span>
                      <span className="text-[11px] text-muted-foreground" title={formatDateTime(order.orderedAt)}>
                        Ordered {formatRelative(order.orderedAt)} by {order.orderingProviderName}
                      </span>
                    </div>
                    <div className="flex flex-wrap items-center gap-1.5">
                      <ModalityChip modality={order.modalityCode} />
                      <ImagingPriorityBadge priority={order.priority} />
                      <ImagingOrderStatusBadge status={order.status} />
                      <ReportStatusBadge status={order.report?.status} />
                      {order.hasCriticalFinding ? <FindingSeverityChip severity="critical" /> : null}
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
