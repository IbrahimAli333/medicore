"use client";

import {
  AlertTriangle,
  CalendarClock,
  CheckCircle2,
  ClipboardList,
  FileText,
  ScanLine,
  UserCheck,
} from "lucide-react";
import Link from "next/link";
import * as React from "react";

import {
  FindingSeverityChip,
  ImagingOrderStatusBadge,
  ImagingPriorityBadge,
  ModalityChip,
  ReportStatusBadge,
} from "@/components/imaging/imaging-badges";
import { StatCard } from "@/components/dashboard/stat-card";
import { Breadcrumbs } from "@/components/layout/breadcrumbs";
import { DataTable, type Column } from "@/components/shared/data-table";
import { EmptyState } from "@/components/shared/empty-state";
import { ErrorState } from "@/components/shared/error-state";
import { PageHeader } from "@/components/shared/page-header";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { routes } from "@/config/routes";
import { useI18n, type TranslationKey } from "@/i18n";
import { getApiErrorMessage } from "@/lib/api/errors";
import { useCriticalImagingFindings, useImagingDashboard, useImagingOrders } from "@/lib/hooks/use-imaging";
import { cn } from "@/lib/utils/cn";
import { formatDateTime, formatRelative } from "@/lib/utils/format";
import { type CriticalFindingSummary, type ImagingOrder, type ImagingOrderStatus } from "@/types/imaging";

const emptyDashboard = {
  ordersOpen: 0,
  scheduledToday: 0,
  checkedIn: 0,
  inProgress: 0,
  awaitingReport: 0,
  completedToday: 0,
  criticalOpen: 0,
  avgTurnaroundMinutes: 0,
  pipeline: [] as Array<{ status: ImagingOrderStatus; count: number }>,
};

const STATUS_LABEL_KEY: Record<ImagingOrderStatus, TranslationKey> = {
  ordered: "imaging.status.ordered",
  scheduled: "imaging.status.scheduled",
  checked_in: "imaging.status.checked_in",
  in_progress: "imaging.status.in_progress",
  completed: "imaging.status.completed",
  cancelled: "imaging.status.cancelled",
};

export default function ImagingPage() {
  const { t } = useI18n();
  const dashboardQuery = useImagingDashboard();
  const ordersQuery = useImagingOrders({ page: 1, pageSize: 25 });
  const criticalQuery = useCriticalImagingFindings(false);
  const dashboard = dashboardQuery.data ?? emptyDashboard;
  const orders = ordersQuery.data?.data ?? [];
  const criticalFindings = criticalQuery.data ?? [];

  const columns = React.useMemo<Column<ImagingOrder>[]>(
    () => [
      {
        key: "order",
        header: t("common.order"),
        cell: (order) => (
          <Link href={routes.imaging.orderDetail(order.id)} className="flex flex-col hover:underline">
            <span className="font-mono text-xs font-semibold">{order.orderNumber}</span>
            <span className="truncate text-sm font-medium">{order.studyDescription}</span>
          </Link>
        ),
      },
      {
        key: "patient",
        header: t("common.patient"),
        cell: (order) => (
          <div className="flex flex-col">
            <span className="text-sm font-medium">{order.patientName}</span>
            <span className="text-xs text-muted-foreground">{t("common.mrn")} {order.patientMrn}</span>
          </div>
        ),
      },
      {
        key: "modality",
        header: t("common.modality"),
        cell: (order) => <ModalityChip modality={order.modalityCode} />,
      },
      {
        key: "priority",
        header: t("common.priority"),
        responsive: "md",
        cell: (order) => <ImagingPriorityBadge priority={order.priority} />,
      },
      {
        key: "status",
        header: t("common.status"),
        cell: (order) => <ImagingOrderStatusBadge status={order.status} />,
      },
      {
        key: "report",
        header: t("common.report"),
        responsive: "lg",
        cell: (order) => <ReportStatusBadge status={order.report?.status} />,
      },
      {
        key: "scheduled",
        header: t("common.schedule"),
        responsive: "lg",
        cell: (order) => (
          <span className="text-xs">
            {order.scheduledStartAt ? formatDateTime(order.scheduledStartAt, "MMM d, h:mm a") : t("common.unscheduled")}
          </span>
        ),
      },
    ],
    [t],
  );

  if (ordersQuery.isError) {
    return (
      <ErrorState
        description={getApiErrorMessage(ordersQuery.error)}
        onRetry={() => ordersQuery.refetch()}
      />
    );
  }

  return (
    <>
      <Breadcrumbs items={[{ label: t("common.home"), href: routes.dashboard }, { label: t("pages.imaging.title") }]} />
      <PageHeader
        title={t("pages.imaging.title")}
        description={t("pages.imaging.description")}
        actions={
          <Button asChild>
            <Link href={routes.imaging.orders}>
              <ClipboardList className="h-4 w-4" />
              {t("pages.imaging.openQueue")}
            </Link>
          </Button>
        }
      />

      <section className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-7">
        <StatCard label={t("common.open")} value={`${dashboard.ordersOpen}`} icon={ClipboardList} hint={t("common.activeOrders")} />
        <StatCard label={t("common.scheduled")} value={`${dashboard.scheduledToday}`} icon={CalendarClock} hint={t("common.today")} />
        <StatCard label={t("common.checkedIn")} value={`${dashboard.checkedIn}`} icon={UserCheck} hint={t("common.waiting")} />
        <StatCard label={t("common.inProgress")} value={`${dashboard.inProgress}`} icon={ScanLine} hint={t("pages.imaging.beingAcquired")} />
        <StatCard label={t("pages.imaging.awaitingReport")} value={`${dashboard.awaitingReport}`} icon={FileText} hint={t("pages.imaging.completedStudy")} />
        <StatCard label={t("common.completed")} value={`${dashboard.completedToday}`} icon={CheckCircle2} hint={t("common.today")} />
        <StatCard label={t("common.critical")} value={`${dashboard.criticalOpen}`} icon={AlertTriangle} hint={t("common.openCalls")} />
      </section>

      <div className="grid gap-4 xl:grid-cols-[minmax(0,1fr)_380px]">
        <Card>
          <CardHeader className="pb-3">
            <CardTitle>{t("pages.imaging.pipeline")}</CardTitle>
            <CardDescription>{t("pages.imaging.pipelineDesc")}</CardDescription>
          </CardHeader>
          <CardContent>
            <PipelineBar pipeline={dashboard.pipeline} />
          </CardContent>
        </Card>
        <CriticalFindingsCard findings={criticalFindings} />
      </div>

      <DataTable
        columns={columns}
        rows={orders}
        rowKey={(order) => order.id}
        density="compact"
        stickyHeader
        isLoading={ordersQuery.isLoading}
        emptyTitle={t("pages.imaging.noOrders")}
        emptyDescription={t("pages.imaging.noOrdersDesc")}
        emptyAction={
          <Button asChild variant="outline">
            <Link href={routes.imaging.orders}>{t("pages.imaging.openFullQueue")}</Link>
          </Button>
        }
      />
    </>
  );
}

function PipelineBar({ pipeline }: { pipeline: Array<{ status: ImagingOrderStatus; count: number }> }) {
  const { t } = useI18n();
  const total = Math.max(1, pipeline.reduce((sum, item) => sum + item.count, 0));
  const visible = pipeline.filter((item) => item.count > 0);
  if (visible.length === 0) {
    return <EmptyState icon={ScanLine} title={t("pages.imaging.noPipeline")} description={t("pages.imaging.noPipelineDesc")} />;
  }
  return (
    <div className="space-y-3">
      <div className="flex h-3 overflow-hidden rounded-full bg-muted">
        {visible.map((item) => (
          <div
            key={item.status}
            className={cn(
              "h-full",
              item.status === "ordered" && "bg-warning",
              item.status === "scheduled" && "bg-primary/60",
              item.status === "checked_in" && "bg-primary",
              item.status === "in_progress" && "bg-primary/80",
              item.status === "completed" && "bg-success",
              item.status === "cancelled" && "bg-muted-foreground/40",
            )}
            style={{ width: `${(item.count / total) * 100}%` }}
          />
        ))}
      </div>
      <div className="grid gap-2 sm:grid-cols-2 lg:grid-cols-3">
        {visible.map((item) => (
          <div key={item.status} className="flex items-center justify-between rounded-md border border-border px-3 py-2 text-xs">
            <span className="text-muted-foreground">{t(STATUS_LABEL_KEY[item.status])}</span>
            <span className="font-mono font-semibold">{item.count}</span>
          </div>
        ))}
      </div>
    </div>
  );
}

function CriticalFindingsCard({ findings }: { findings: CriticalFindingSummary[] }) {
  const { t } = useI18n();

  return (
    <Card>
      <CardHeader className="pb-3">
        <CardTitle>{t("pages.imaging.openCriticalFindings")}</CardTitle>
        <CardDescription>{t("pages.imaging.openCriticalFindingsDesc")}</CardDescription>
      </CardHeader>
      <CardContent className="space-y-2">
        {findings.length === 0 ? (
          <EmptyState icon={AlertTriangle} title={t("pages.imaging.noCriticalFindings")} description={t("pages.imaging.noCriticalFindingsDesc")} />
        ) : (
          findings.slice(0, 5).map((finding) => (
            <Link
              key={finding.findingId}
              href={routes.imaging.orderDetail(finding.orderId)}
              className="block rounded-md border border-destructive/30 bg-destructive/5 px-3 py-2 hover:bg-destructive/10"
            >
              <div className="flex items-center justify-between gap-2">
                <span className="text-sm font-semibold">{finding.patientName}</span>
                <FindingSeverityChip severity={finding.severity} />
              </div>
              <p className="mt-1 line-clamp-2 text-xs">{finding.finding}</p>
              <p className="mt-1 text-[11px] text-muted-foreground">
                {finding.modalityCode} {finding.bodyPart} · {formatRelative(finding.communicatedAt)}
              </p>
            </Link>
          ))
        )}
      </CardContent>
    </Card>
  );
}
