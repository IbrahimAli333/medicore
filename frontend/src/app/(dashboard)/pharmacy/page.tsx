"use client";

import {
  AlertTriangle,
  Eye,
  PackageCheck,
  Pill,
  ShieldAlert,
  ShieldCheck,
  Syringe,
} from "lucide-react";
import Link from "next/link";
import * as React from "react";

import {
  ControlledSubstanceBadge,
  HighAlertMedicationBadge,
  MedicationOrderStatusBadge,
  MedicationPriorityBadge,
  MedicationWarningBadge,
} from "@/components/pharmacy/pharmacy-badges";
import { StatCard } from "@/components/dashboard/stat-card";
import { Breadcrumbs } from "@/components/layout/breadcrumbs";
import { DataTable, type Column } from "@/components/shared/data-table";
import { EmptyState } from "@/components/shared/empty-state";
import { ErrorState } from "@/components/shared/error-state";
import { PageHeader } from "@/components/shared/page-header";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { routes } from "@/config/routes";
import { useI18n, type TranslationKey } from "@/i18n";
import { getApiErrorMessage } from "@/lib/api/errors";
import {
  usePharmacyDashboard,
  usePharmacyOrders,
  usePharmacyWarnings,
} from "@/lib/hooks/use-pharmacy";
import { cn } from "@/lib/utils/cn";
import { formatDateTime, formatRelative } from "@/lib/utils/format";
import {
  type MedicationOrder,
  type MedicationOrderStatus,
  type PharmacyWarningSummary,
} from "@/types/pharmacy";

const STATUS_LABEL_KEY: Record<MedicationOrderStatus, TranslationKey> = {
  ordered: "pharmacy.status.ordered",
  verified: "pharmacy.status.verified",
  dispensing: "pharmacy.status.dispensing",
  dispensed: "pharmacy.status.dispensed",
  administered: "pharmacy.status.administered",
  cancelled: "pharmacy.status.cancelled",
  expired: "pharmacy.status.expired",
};

const PIPELINE_TONE: Record<MedicationOrderStatus, string> = {
  ordered: "bg-muted-foreground/40",
  verified: "bg-primary/40",
  dispensing: "bg-warning/60",
  dispensed: "bg-primary",
  administered: "bg-success",
  cancelled: "bg-destructive/40",
  expired: "bg-muted-foreground/30",
};

export default function PharmacyPage() {
  const { t } = useI18n();
  const dashboardQuery = usePharmacyDashboard();
  const ordersQuery = usePharmacyOrders({ page: 1, pageSize: 25 });
  const warningsQuery = usePharmacyWarnings({ acknowledged: false });
  const dashboard = dashboardQuery.data;
  const orders = ordersQuery.data?.data ?? [];
  const warnings = warningsQuery.data ?? [];

  const criticalWarnings = warnings.filter((w) => w.severity === "critical");
  const localizedOrderColumns = React.useMemo<Column<MedicationOrder>[]>(
    () => [
      {
        key: "priority",
        header: t("common.priorityShort"),
        width: "80px",
        cell: (order) => <MedicationPriorityBadge priority={order.priority} />,
      },
      {
        key: "order",
        header: t("common.order"),
        cell: (order) => (
          <Link href={routes.pharmacy.orderDetail(order.id)} className="flex flex-col hover:underline">
            <span className="font-mono text-sm">{order.orderNumber}</span>
            <span className="text-[11px] text-muted-foreground">{formatRelative(order.orderedAt)}</span>
          </Link>
        ),
      },
      {
        key: "patient",
        header: t("common.patient"),
        cell: (order) => (
          <Link href={routes.patients.chart(order.patientId, { tab: "medications", returnTo: routes.pharmacy.list })} className="flex flex-col hover:underline">
            <span className="font-medium">{order.patientName}</span>
            <span className="text-[11px] text-muted-foreground">{t("common.mrn")} {order.patientMrn}</span>
          </Link>
        ),
      },
      {
        key: "medication",
        header: t("common.medication"),
        cell: (order) => (
          <div className="min-w-0">
            <p className="truncate text-sm font-medium">{order.medicationName}</p>
            <p className="text-[11px] text-muted-foreground">
              {order.dose}
              {order.doseUnit ? ` ${order.doseUnit}` : ""} · {order.frequency}
            </p>
          </div>
        ),
      },
      {
        key: "risk",
        header: t("common.risk"),
        responsive: "md",
        cell: (order) => (
          <div className="flex flex-wrap gap-1">
            {order.controlledSubstance ? <ControlledSubstanceBadge schedule={order.controlledSchedule} /> : null}
            {order.highAlert ? <HighAlertMedicationBadge /> : null}
            {order.warnings.some((w) => !w.acknowledgedAt) ? (
              <MedicationWarningBadge severity="warning" compact />
            ) : null}
          </div>
        ),
      },
      {
        key: "status",
        header: t("common.status"),
        cell: (order) => <MedicationOrderStatusBadge status={order.status} />,
      },
      {
        key: "due",
        header: t("common.due"),
        responsive: "lg",
        cell: (order) => (
          <span className="text-xs tabular-nums" title={order.nextDueAt ? formatDateTime(order.nextDueAt) : ""}>
            {order.nextDueAt ? formatRelative(order.nextDueAt) : "—"}
          </span>
        ),
      },
    ],
    [t],
  );
  const localizedWarningColumns = React.useMemo<Column<PharmacyWarningSummary>[]>(
    () => [
      {
        key: "severity",
        header: t("common.risk"),
        width: "150px",
        cell: (warning) => (
          <MedicationWarningBadge severity={warning.severity} type={warning.warningType} compact />
        ),
      },
      {
        key: "patient",
        header: t("common.patient"),
        cell: (warning) => (
          <Link href={routes.pharmacy.orderDetail(warning.orderId)} className="flex flex-col hover:underline">
            <span className="font-medium">{warning.patientName}</span>
            <span className="text-[11px] text-muted-foreground">{t("common.mrn")} {warning.patientMrn}</span>
          </Link>
        ),
      },
      {
        key: "medication",
        header: t("common.medication"),
        cell: (warning) => (
          <div className="min-w-0">
            <p className="truncate text-sm font-medium">{warning.medicationName}</p>
            <p className="line-clamp-2 text-[11px] text-muted-foreground">{warning.message}</p>
          </div>
        ),
      },
      {
        key: "created",
        header: t("common.created"),
        responsive: "lg",
        cell: (warning) => (
          <span className="text-xs" title={formatDateTime(warning.createdAt)}>
            {formatRelative(warning.createdAt)}
          </span>
        ),
      },
    ],
    [t],
  );

  return (
    <>
      <Breadcrumbs items={[{ label: t("common.home"), href: routes.dashboard }, { label: t("pages.pharmacy.title") }]} />
      <PageHeader
        title={t("pages.pharmacy.title")}
        description={t("pages.pharmacy.description")}
        actions={
          <div className="flex flex-wrap gap-2">
            <Button asChild variant="outline">
              <Link href={routes.pharmacy.catalog}>
                <Pill className="h-4 w-4" /> {t("common.catalog")}
              </Link>
            </Button>
            <Button asChild variant="outline">
              <Link href={routes.pharmacy.mar}>
                <Syringe className="h-4 w-4" /> {t("pages.pharmacy.mar")}
              </Link>
            </Button>
            <Button asChild>
              <Link href={routes.pharmacy.orders}>
                <PackageCheck className="h-4 w-4" /> {t("pages.pharmacy.medicationQueue")}
              </Link>
            </Button>
          </div>
        }
      />

      {criticalWarnings.length > 0 ? (
        <Card className="border-2 border-destructive/50 bg-destructive/5">
          <CardContent className="flex flex-col gap-3 p-4 sm:flex-row sm:items-center">
            <div className="flex items-start gap-3">
              <span className="mt-0.5 flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-destructive/15 text-destructive ring-2 ring-destructive/30">
                <AlertTriangle className="h-4 w-4" />
              </span>
              <div>
                <p className="text-sm font-semibold text-destructive">
                  {t(
                    criticalWarnings.length === 1
                      ? "pages.pharmacy.criticalWarningTitle"
                      : "pages.pharmacy.criticalWarningsTitle",
                    { count: criticalWarnings.length },
                  )}
                </p>
                <p className="text-xs text-muted-foreground">
                  {t("pages.pharmacy.criticalWarningDesc")}
                </p>
              </div>
            </div>
            <div className="ml-auto flex flex-wrap gap-2">
              {criticalWarnings.slice(0, 3).map((warning) => (
                <Button
                  key={warning.warningId}
                  size="sm"
                  variant="outline"
                  asChild
                  className="border-destructive/40 text-destructive hover:bg-destructive/10"
                >
                  <Link href={routes.pharmacy.orderDetail(warning.orderId)}>
                    <MedicationWarningBadge severity="critical" type={warning.warningType} compact />
                    <span className="ml-1 max-w-[160px] truncate">{warning.patientName}</span>
                  </Link>
                </Button>
              ))}
              {criticalWarnings.length > 3 ? (
                <Button size="sm" variant="ghost" asChild>
                  <Link href={routes.pharmacy.orders + "?queue=warning"}>
                    {t("pages.pharmacy.moreWarnings", { count: criticalWarnings.length - 3 })}
                  </Link>
                </Button>
              ) : null}
            </div>
          </CardContent>
        </Card>
      ) : null}

      {dashboardQuery.isError ? (
        <ErrorState description={getApiErrorMessage(dashboardQuery.error)} onRetry={() => dashboardQuery.refetch()} />
      ) : (
        <section className="grid grid-cols-2 gap-4 sm:grid-cols-3 xl:grid-cols-6">
          <StatCard label={t("common.open")} value={String(dashboard?.ordersOpen ?? 0)} icon={Pill} hint={t("pages.pharmacy.openOrders")} />
          <StatCard label={t("pages.pharmacy.verified")} value={String(dashboard?.verified ?? 0)} icon={ShieldCheck} hint={t("pages.pharmacy.readyToDispense")} />
          <StatCard label={t("pages.pharmacy.dispensing")} value={String(dashboard?.dispensing ?? 0)} icon={PackageCheck} hint={t("common.inProgress")} />
          <StatCard label={t("pages.pharmacy.warnings")} value={String(dashboard?.warningsOpen ?? 0)} icon={AlertTriangle} hint={t("pages.pharmacy.needsReview")} />
          <StatCard label={t("pages.pharmacy.controlled")} value={String(dashboard?.controlledOpen ?? 0)} icon={ShieldAlert} hint={t("pages.pharmacy.openScheduled")} />
          <StatCard label={t("pages.pharmacy.marToday")} value={String(dashboard?.administeredToday ?? 0)} icon={Syringe} hint={t("pages.pharmacy.administered")} />
        </section>
      )}

      <div className="grid gap-4 xl:grid-cols-[minmax(0,1fr)_360px]">
        <Card>
          <CardHeader className="pb-3">
            <CardTitle>{t("pages.pharmacy.pipeline")}</CardTitle>
            <CardDescription>{t("pages.pharmacy.pipelineDesc")}</CardDescription>
          </CardHeader>
          <CardContent>
            <PipelineBar pipeline={dashboard?.pipeline ?? []} />
          </CardContent>
        </Card>
        <Card>
          <CardHeader className="pb-3">
            <CardTitle className="text-base">{t("pages.pharmacy.refillsHighAlert")}</CardTitle>
            <CardDescription>{t("pages.pharmacy.refillsHighAlertDesc")}</CardDescription>
          </CardHeader>
          <CardContent className="grid grid-cols-2 gap-2 text-xs">
            <Marker label={t("pages.pharmacy.refillsAvailable")} value={String(dashboard?.refillsAvailable ?? 0)} hint={t("pages.pharmacy.patientPickups")} />
            <Marker label={t("pharmacy.status.dispensed")} value={String(dashboard?.dispensed ?? 0)} hint={t("pages.pharmacy.readyToGive")} />
            <Marker label={t("pharmacy.status.cancelled")} value={String(dashboard?.cancelled ?? 0)} hint={t("common.today")} />
            <Marker label={t("pharmacy.status.expired")} value={String(dashboard?.expired ?? 0)} hint={t("common.today")} />
          </CardContent>
        </Card>
      </div>

      <div className="grid gap-4 xl:grid-cols-[1.6fr_1fr]">
        <Card>
          <CardHeader className="flex-row items-center justify-between gap-3 pb-3">
            <CardTitle className="flex items-center gap-2">
              <Pill className="h-4 w-4 text-muted-foreground" />
              {t("pages.pharmacy.medicationQueue")}
            </CardTitle>
            <Button asChild variant="outline" size="sm">
              <Link href={routes.pharmacy.orders}>{t("common.viewAll")}</Link>
            </Button>
          </CardHeader>
          <CardContent>
            <DataTable
              columns={localizedOrderColumns}
              rows={orders}
              rowKey={(order) => order.id}
              density="compact"
              isLoading={ordersQuery.isLoading}
              error={
                ordersQuery.isError
                  ? { message: getApiErrorMessage(ordersQuery.error), onRetry: () => ordersQuery.refetch() }
                  : null
              }
              emptyTitle={t("pages.pharmacy.noOrders")}
              emptyDescription={t("pages.pharmacy.noOrdersDesc")}
            />
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="flex-row items-center justify-between gap-3 pb-3">
            <CardTitle className="flex items-center gap-2">
              <AlertTriangle className="h-4 w-4 text-muted-foreground" />
              {t("pages.pharmacy.openWarnings")}
            </CardTitle>
            <Button asChild variant="outline" size="sm">
              <Link href={routes.pharmacy.orders + "?queue=warning"}>{t("common.viewAll")}</Link>
            </Button>
          </CardHeader>
          <CardContent>
            {warningsQuery.isError ? (
              <ErrorState description={getApiErrorMessage(warningsQuery.error)} onRetry={() => warningsQuery.refetch()} />
            ) : warnings.length === 0 && !warningsQuery.isLoading ? (
              <EmptyState
                icon={ShieldCheck}
                title={t("pages.pharmacy.noWarnings")}
                description={t("pages.pharmacy.noWarningsDesc")}
              />
            ) : (
              <DataTable
                columns={localizedWarningColumns}
                rows={warnings.slice(0, 8)}
                rowKey={(warning) => warning.warningId}
                density="compact"
                isLoading={warningsQuery.isLoading}
                emptyTitle={t("pages.pharmacy.noWarnings")}
              />
            )}
          </CardContent>
        </Card>
      </div>

      <div className="flex flex-wrap items-center gap-2 rounded-lg border border-border bg-surface-elevated px-3 py-2 text-xs text-muted-foreground">
        <Eye className="h-3.5 w-3.5" /> {t("common.crossLinks")}:
        <Link href={routes.pharmacy.orders} className="font-medium text-primary hover:underline">
          {t("pages.pharmacy.medicationQueue")}
        </Link>
        <span>·</span>
        <Link href={routes.pharmacy.mar} className="font-medium text-primary hover:underline">
          {t("pages.pharmacy.mar")}
        </Link>
        <span>·</span>
        <Link href={routes.pharmacy.catalog} className="font-medium text-primary hover:underline">
          {t("common.catalog")}
        </Link>
        <span>·</span>
        <Link href={routes.visits.list} className="font-medium text-primary hover:underline">
          {t("pages.visits.title")}
        </Link>
        <span>·</span>
        <Link href={routes.patients.list} className="font-medium text-primary hover:underline">
          {t("pages.patients.title")}
        </Link>
      </div>

    </>
  );
}

function PipelineBar({ pipeline }: { pipeline: Array<{ status: MedicationOrderStatus; count: number }> }) {
  const { t } = useI18n();
  const total = Math.max(1, pipeline.reduce((sum, segment) => sum + segment.count, 0));
  const segments = pipeline.filter((segment) => segment.count > 0);
  return (
    <div className="space-y-3">
      <div className="flex h-3 overflow-hidden rounded-full bg-muted">
        {segments.map((segment) => (
          <div
            key={segment.status}
            className={cn("h-full", PIPELINE_TONE[segment.status])}
            style={{ width: `${(segment.count / total) * 100}%` }}
            aria-label={`${t(STATUS_LABEL_KEY[segment.status])}: ${segment.count}`}
            title={`${t(STATUS_LABEL_KEY[segment.status])}: ${segment.count}`}
          />
        ))}
      </div>
      <div className="grid gap-2 sm:grid-cols-2 lg:grid-cols-4">
        {segments.map((segment) => (
          <div
            key={segment.status}
            className="flex items-center justify-between rounded-md border border-border px-3 py-2 text-xs"
          >
            <span className="text-muted-foreground">{t(STATUS_LABEL_KEY[segment.status])}</span>
            <span className="font-mono font-semibold tabular-nums">{segment.count}</span>
          </div>
        ))}
      </div>
    </div>
  );
}

function Marker({ label, value, hint }: { label: string; value: string; hint?: string }) {
  return (
    <div className="rounded-md border border-border px-3 py-2">
      <p className="text-[10px] uppercase tracking-widest text-muted-foreground">{label}</p>
      <p className="font-mono text-base font-semibold tabular-nums">{value}</p>
      {hint ? <p className="text-[10px] text-muted-foreground">{hint}</p> : null}
    </div>
  );
}
