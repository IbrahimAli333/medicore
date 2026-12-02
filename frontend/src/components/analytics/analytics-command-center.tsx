"use client";

import {
  Activity,
  AlertTriangle,
  ArrowDownRight,
  ArrowUpRight,
  BarChart3,
  Clock,
  Download,
  Filter,
  Siren,
} from "lucide-react";
import Link from "next/link";
import * as React from "react";

import { OperationalAISummaryCard } from "@/components/ai-assistant/operational-ai-summary-card";
import {
  AnalyticsChartCard,
  AnalyticsHeatmapCard,
} from "@/components/analytics/analytics-charts";
import {
  formatAnalyticsValue,
  moduleDisplay,
  PRIORITY_VARIANTS,
  translateDynamic,
} from "@/components/analytics/analytics-utils";
import { Breadcrumbs } from "@/components/layout/breadcrumbs";
import { ActivityEventFeed } from "@/components/notifications/activity-event-feed";
import { EmptyState } from "@/components/shared/empty-state";
import { ErrorState } from "@/components/shared/error-state";
import { PageHeader } from "@/components/shared/page-header";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { Skeleton } from "@/components/ui/skeleton";
import { routes } from "@/config/routes";
import { useI18n } from "@/i18n";
import { hasCapability } from "@/lib/auth/permissions";
import { useAnalyticsCommandCenter, useAnalyticsDepartments } from "@/lib/hooks/use-analytics";
import { useUrlState } from "@/lib/hooks/use-url-state";
import { cn } from "@/lib/utils/cn";
import { formatDateTime } from "@/lib/utils/format";
import {
  type AnalyticsCommandCenterParams,
  type AnalyticsKpi,
  type AnalyticsQueueItem,
  type AnalyticsTimePreset,
} from "@/types/analytics";
import { useAuthStore } from "@/store/auth-store";

const FILTER_DEFAULTS = {
  preset: "today",
  departmentId: "all",
  startDate: "",
  endDate: "",
};

export function AnalyticsCommandCenter() {
  const { t } = useI18n();
  const role = useAuthStore((state) => state.user?.role);
  const canUseAI = hasCapability(role, "AI_USE");
  const [filters, setFilters, resetFilters] = useUrlState(FILTER_DEFAULTS);
  const params = React.useMemo<AnalyticsCommandCenterParams>(() => ({
    preset: filters.preset as AnalyticsTimePreset,
    startDate: filters.preset === "custom" ? filters.startDate || undefined : undefined,
    endDate: filters.preset === "custom" ? filters.endDate || undefined : undefined,
    departmentId: filters.departmentId !== "all" ? filters.departmentId : undefined,
  }), [filters]);
  const commandCenter = useAnalyticsCommandCenter(params);
  const departmentsQuery = useAnalyticsDepartments();
  const departments = commandCenter.data?.departments ?? departmentsQuery.data ?? [];
  const activityParams = React.useMemo(() => ({
    pageSize: 10,
    departmentId: filters.departmentId !== "all" ? filters.departmentId : undefined,
    createdFrom: commandCenter.data?.range.startAt,
    createdTo: commandCenter.data?.range.endAt,
  }), [commandCenter.data?.range.endAt, commandCenter.data?.range.startAt, filters.departmentId]);

  const handlePresetChange = (value: string) => {
    setFilters({
      preset: value,
      startDate: value === "custom" ? filters.startDate : "",
      endDate: value === "custom" ? filters.endDate : "",
    });
  };

  return (
    <div className="space-y-6">
      <Breadcrumbs items={[{ label: t("common.home"), href: routes.dashboard }, { label: t("nav.analytics") }]} />
      <PageHeader
        title={t("analytics.title")}
        description={t("analytics.description")}
        actions={
          <Button variant="outline" size="sm" onClick={() => window.print()}>
            <Download className="h-4 w-4" />
            {t("analytics.export")}
          </Button>
        }
      />

      <div className="sticky top-14 z-20 flex flex-col gap-2 rounded-lg border border-border bg-surface px-3 py-2.5 backdrop-blur sm:flex-row sm:items-center sm:justify-between print:static">
        <div className="flex flex-wrap items-center gap-2">
          <span className="inline-flex items-center gap-2 text-xs font-semibold uppercase text-muted-foreground">
            <Filter className="h-3.5 w-3.5" />
            {t("analytics.scope")}
          </span>
          <Select value={filters.preset} onValueChange={handlePresetChange}>
            <SelectTrigger className="w-[150px]" aria-label={t("analytics.timeRange")}>
              <SelectValue />
            </SelectTrigger>
            <SelectContent>
              <SelectItem value="today">{t("analytics.range.today")}</SelectItem>
              <SelectItem value="7d">{t("analytics.range.7d")}</SelectItem>
              <SelectItem value="30d">{t("analytics.range.30d")}</SelectItem>
              <SelectItem value="custom">{t("analytics.range.custom")}</SelectItem>
            </SelectContent>
          </Select>
          <Select value={filters.departmentId} onValueChange={(departmentId) => setFilters({ departmentId })}>
            <SelectTrigger className="w-[210px]" aria-label={t("common.department")}>
              <SelectValue />
            </SelectTrigger>
            <SelectContent>
              <SelectItem value="all">{t("analytics.department.all")}</SelectItem>
              {departments.map((department) => (
                <SelectItem key={department.id} value={department.id}>
                  {department.code} · {department.name}
                </SelectItem>
              ))}
            </SelectContent>
          </Select>
          {filters.preset === "custom" ? (
            <>
              <Input
                type="date"
                value={filters.startDate}
                onChange={(event) => setFilters({ startDate: event.target.value })}
                className="h-9 w-[145px]"
                aria-label={t("analytics.startDate")}
              />
              <Input
                type="date"
                value={filters.endDate}
                onChange={(event) => setFilters({ endDate: event.target.value })}
                className="h-9 w-[145px]"
                aria-label={t("analytics.endDate")}
              />
            </>
          ) : null}
          <Button variant="ghost" size="sm" onClick={resetFilters}>
            {t("common.resetFilters")}
          </Button>
        </div>
        <div className="flex items-center gap-2 text-xs text-muted-foreground">
          <Clock className="h-3.5 w-3.5" />
          {commandCenter.data ? formatDateTime(commandCenter.data.generatedAt) : t("common.live")}
        </div>
      </div>

      {commandCenter.isLoading ? (
        <AnalyticsLoading />
      ) : commandCenter.isError ? (
        <ErrorState
          title={t("analytics.errorTitle")}
          description={t("analytics.errorDesc")}
          onRetry={() => commandCenter.refetch()}
        />
      ) : !commandCenter.data || commandCenter.data.kpis.length === 0 ? (
        <EmptyState
          icon={BarChart3}
          title={t("analytics.emptyTitle")}
          description={t("analytics.emptyDesc")}
        />
      ) : (
        <div className="space-y-6">
          <section className="grid gap-3 md:grid-cols-2 xl:grid-cols-4">
            {commandCenter.data.kpis.slice(0, 12).map((kpi) => (
              <AnalyticsKpiCard key={kpi.key} kpi={kpi} />
            ))}
          </section>

          <section className="grid gap-4 xl:grid-cols-[minmax(0,1.4fr)_minmax(360px,0.6fr)]">
            <CriticalCommandPanel bottlenecks={commandCenter.data.bottlenecks} />
            <ActivityEventFeed params={activityParams} title={t("analytics.liveActivity")} compact />
          </section>

          {canUseAI ? (
            <section className="grid gap-4 xl:grid-cols-[minmax(360px,0.65fr)_minmax(0,1.35fr)]">
              <OperationalAISummaryCard
                departmentId={filters.departmentId !== "all" ? filters.departmentId : undefined}
                compact
              />
              <QueuePanel title={t("analytics.operationalQueues")} items={commandCenter.data.queues} />
            </section>
          ) : null}

          <section className="grid gap-4 xl:grid-cols-2">
            {commandCenter.data.series.map((series) => (
              <AnalyticsChartCard key={series.key} series={series} />
            ))}
          </section>

          {commandCenter.data.heatmaps.length > 0 ? (
            <section className="grid gap-4 xl:grid-cols-2">
              {commandCenter.data.heatmaps.map((heatmap) => (
                <AnalyticsHeatmapCard key={heatmap.key} heatmap={heatmap} />
              ))}
            </section>
          ) : null}

          <section className="grid gap-4 lg:grid-cols-2">
            {!canUseAI ? <QueuePanel title={t("analytics.operationalQueues")} items={commandCenter.data.queues} /> : null}
            <ModuleAccessPanel modules={commandCenter.data.availableModules} />
          </section>
        </div>
      )}
    </div>
  );
}

function AnalyticsKpiCard({ kpi }: { kpi: AnalyticsKpi }) {
  const { t, formatNumber } = useI18n();
  const label = translateDynamic(t, kpi.labelKey, kpi.key);
  const value = formatAnalyticsValue(formatNumber, kpi.value, kpi.unit, kpi.precision);
  const trendLabel = kpi.deltaPercent == null
    ? formatAnalyticsValue(formatNumber, Math.abs(kpi.deltaValue), kpi.unit, kpi.precision)
    : `${formatNumber(Math.abs(kpi.deltaPercent), { maximumFractionDigits: 1 })}%`;
  const content = (
    <Card className={cn(kpi.priority === "critical" && "border-destructive/70 bg-destructive/10")}>
      <CardContent className="flex min-h-[118px] flex-col justify-between p-4">
        <div className="flex items-start justify-between gap-2">
          <p className="text-xs font-semibold uppercase text-muted-foreground">{label}</p>
          <Badge variant={PRIORITY_VARIANTS[kpi.priority]}>{moduleDisplay(kpi.sourceModule)}</Badge>
        </div>
        <div>
          <p className="text-2xl font-semibold tabular-nums">{value}</p>
          <p className="mt-1 inline-flex items-center gap-1 text-xs text-muted-foreground">
            {kpi.trend === "up" ? <ArrowUpRight className="h-3.5 w-3.5 text-success" /> : null}
            {kpi.trend === "down" ? <ArrowDownRight className="h-3.5 w-3.5 text-destructive" /> : null}
            {kpi.trend === "flat" ? <Activity className="h-3.5 w-3.5" /> : null}
            {trendLabel}
          </p>
        </div>
      </CardContent>
    </Card>
  );
  return kpi.href ? <Link href={kpi.href}>{content}</Link> : content;
}

function CriticalCommandPanel({ bottlenecks }: { bottlenecks: AnalyticsQueueItem[] }) {
  const { t } = useI18n();
  const critical = bottlenecks.filter((item) => item.priority === "critical");
  const warning = bottlenecks.filter((item) => item.priority === "warning");
  return (
    <Card className={cn("h-full", critical.length > 0 && "border-destructive/70 bg-destructive/10 ring-1 ring-destructive/30")}>
      <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-3">
        <CardTitle className="inline-flex items-center gap-2">
          <Siren className="h-4 w-4 text-destructive" />
          {t("analytics.criticalPanel")}
        </CardTitle>
        <Badge variant={critical.length > 0 ? "destructive" : warning.length > 0 ? "warning" : "success"}>
          {critical.length + warning.length}
        </Badge>
      </CardHeader>
      <CardContent>
        {bottlenecks.length === 0 ? (
          <div className="rounded-md border border-border bg-surface p-4 text-sm text-muted-foreground">
            {t("analytics.noBottlenecks")}
          </div>
        ) : (
          <div className="grid gap-2 md:grid-cols-2">
            {bottlenecks.slice(0, 8).map((item) => (
              <QueueItemRow key={item.key} item={item} />
            ))}
          </div>
        )}
      </CardContent>
    </Card>
  );
}

function QueuePanel({ title, items }: { title: string; items: AnalyticsQueueItem[] }) {
  return (
    <Card>
      <CardHeader className="pb-3">
        <CardTitle>{title}</CardTitle>
      </CardHeader>
      <CardContent className="grid gap-2 sm:grid-cols-2">
        {items.length > 0 ? items.map((item) => <QueueItemRow key={item.key} item={item} />) : <NoQueueRows />}
      </CardContent>
    </Card>
  );
}

function QueueItemRow({ item }: { item: AnalyticsQueueItem }) {
  const { t, formatNumber } = useI18n();
  const label = translateDynamic(t, item.labelKey, item.key);
  const value = formatAnalyticsValue(formatNumber, item.value, item.unit, item.unit === "currency" ? 0 : 1);
  const content = (
    <div className="flex items-center justify-between gap-3 rounded-md border border-border bg-surface px-3 py-2.5">
      <div className="min-w-0">
        <p className="truncate text-sm font-medium">{label}</p>
        <p className="text-[11px] uppercase text-muted-foreground">{moduleDisplay(item.sourceModule)}</p>
      </div>
      <div className="flex items-center gap-2">
        {item.priority !== "info" ? <AlertTriangle className="h-4 w-4 text-warning" /> : null}
        <span className="text-sm font-semibold tabular-nums">{value}</span>
      </div>
    </div>
  );
  return item.href ? <Link href={item.href}>{content}</Link> : content;
}

function ModuleAccessPanel({ modules }: { modules: string[] }) {
  const { t } = useI18n();
  return (
    <Card>
      <CardHeader className="pb-3">
        <CardTitle>{t("analytics.roleAwareWidgets")}</CardTitle>
      </CardHeader>
      <CardContent className="flex flex-wrap gap-2">
        {modules.map((module) => (
          <Badge key={module} variant="outline">{moduleDisplay(module)}</Badge>
        ))}
      </CardContent>
    </Card>
  );
}

function NoQueueRows() {
  const { t } = useI18n();
  return <p className="text-sm text-muted-foreground">{t("common.noData")}</p>;
}

function AnalyticsLoading() {
  return (
    <div className="space-y-6">
      <div className="grid gap-3 md:grid-cols-2 xl:grid-cols-4">
        {Array.from({ length: 8 }).map((_, index) => (
          <Skeleton key={index} className="h-[118px]" />
        ))}
      </div>
      <div className="grid gap-4 xl:grid-cols-2">
        {Array.from({ length: 4 }).map((_, index) => (
          <Skeleton key={index} className="h-72" />
        ))}
      </div>
    </div>
  );
}
