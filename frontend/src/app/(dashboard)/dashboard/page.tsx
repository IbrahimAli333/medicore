"use client";

import { AlertTriangle, BarChart3, type LucideIcon } from "lucide-react";
import Link from "next/link";
import * as React from "react";

import { StatCard } from "@/components/dashboard/stat-card";
import { ActivityEventFeed } from "@/components/notifications/activity-event-feed";
import { PageHeader } from "@/components/shared/page-header";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { routes } from "@/config/routes";
import { useI18n, type TranslationKey } from "@/i18n";
import {
  dailyModuleAccessForRole,
  defaultLanding,
  MODULE_LABEL_KEYS,
  ROLE_PROFILES,
} from "@/lib/auth/role-profiles";
import { ROLES, type Role } from "@/lib/constants/roles";
import { useAnalyticsCommandCenter } from "@/lib/hooks/use-analytics";
import { formatCurrency } from "@/lib/utils/format";
import { useAuthStore } from "@/store/auth-store";
import { type AnalyticsKpi, type AnalyticsQueueItem } from "@/types/analytics";

const ROLE_KPIS: Record<string, string[]> = {
  admin: ["critical_alerts", "active_visits", "low_stock_count", "active_staff"],
  receptionist: ["patients_today", "active_visits", "average_wait_time", "pending_claims"],
  doctor: ["active_visits", "lab_critical_results", "critical_findings_count", "medication_warnings"],
  nurse: ["active_visits", "average_wait_time", "medication_warnings", "patients_today"],
  radiologist: ["imaging_tat", "critical_findings_count", "active_visits", "critical_alerts"],
  radiology_technician: ["imaging_tat", "critical_findings_count", "active_visits", "critical_alerts"],
  lab_technician: ["lab_tat", "lab_critical_results", "active_visits", "critical_alerts"],
  pharmacist: ["medication_warnings", "low_stock_count", "pharmacy_workload", "critical_alerts"],
  billing_officer: ["revenue_this_month", "pending_claims", "denied_claims", "patients_today"],
  finance_staff: ["revenue_this_month", "pending_claims", "denied_claims", "critical_alerts"],
  insurance_officer: ["pending_claims", "denied_claims", "patients_today", "critical_alerts"],
  inventory_manager: ["low_stock_count", "critical_alerts", "active_staff", "patients_today"],
  hr_staff: ["active_staff", "critical_alerts", "patients_today", "active_visits"],
  department_manager: ["active_visits", "low_stock_count", "active_staff", "critical_alerts"],
};

const REPORTING_ROLES = new Set<Role>([
  ROLES.ADMIN,
  ROLES.FINANCE_STAFF,
  ROLES.BILLING_OFFICER,
  ROLES.INSURANCE_OFFICER,
  ROLES.INVENTORY_MANAGER,
  ROLES.DEPARTMENT_MANAGER,
]);

function kpiValue(kpi: AnalyticsKpi): string {
  if (kpi.unit === "currency") return formatCurrency(kpi.value);
  if (kpi.unit === "percent") return `${kpi.value.toFixed(kpi.precision)}%`;
  if (kpi.unit === "minutes") return `${kpi.value.toFixed(kpi.precision)} min`;
  return kpi.value.toFixed(kpi.precision);
}

function kpiIcon(kpi: AnalyticsKpi): LucideIcon {
  return kpi.priority === "critical" ? AlertTriangle : BarChart3;
}

function kpiDelta(kpi: AnalyticsKpi): { value: string; direction: "up" | "down" | "flat" } | undefined {
  if (kpi.key === "low_stock_count") return undefined;
  return {
    value: kpi.deltaPercent == null ? String(kpi.deltaValue) : `${kpi.deltaPercent.toFixed(1)}%`,
    direction: kpi.trend,
  };
}

function kpiHint(kpi: AnalyticsKpi, t: (key: TranslationKey) => string): string {
  return kpi.key === "low_stock_count"
    ? t("analytics.kpi.lowStockHint")
    : t("analytics.range.today");
}

function queueLabel(item: AnalyticsQueueItem, t: (key: TranslationKey) => string): string {
  return t(item.labelKey as TranslationKey);
}

export default function DashboardPage() {
  const { t } = useI18n();
  const user = useAuthStore((state) => state.user);
  const analyticsQuery = useAnalyticsCommandCenter({ preset: "today" });
  const commandCenter = analyticsQuery.data;
  const profile = user?.role ? ROLE_PROFILES[user.role] : undefined;
  const showReports = user?.role ? REPORTING_ROLES.has(user.role) : false;
  const roleModules = dailyModuleAccessForRole(user?.role).filter((item) => item.tier === "primary").slice(0, 8);
  const workspaceHref = defaultLanding(user?.role);

  const selectedKpis = React.useMemo(() => {
    const kpis = commandCenter?.kpis ?? [];
    const preferred = ROLE_KPIS[user?.role ?? ""] ?? [];
    const byKey = new Map(kpis.map((kpi) => [kpi.key, kpi]));
    const ordered = preferred.map((key) => byKey.get(key)).filter(Boolean) as AnalyticsKpi[];
    if (ordered.length >= 4) return ordered.slice(0, 4);
    return [...ordered, ...kpis.filter((kpi) => !preferred.includes(kpi.key))].slice(0, 4);
  }, [commandCenter?.kpis, user?.role]);

  return (
    <>
      <PageHeader
        title={t("dashboard.greeting", { name: user?.name?.split(" ")[0] ?? t("common.clinician") })}
        description={profile ? t(`roleSummary.${profile.role}` as TranslationKey) : t("dashboard.description")}
        actions={
          <div className="flex flex-wrap gap-2">
            {showReports ? (
              <Badge variant={analyticsQuery.isError ? "destructive" : "success"} className="h-7 px-3">
                {analyticsQuery.isError ? t("analytics.errorTitle") : t("dashboard.systemsOperational")}
              </Badge>
            ) : null}
            <Button asChild size="sm" variant="outline"><Link href={workspaceHref}>{t("dashboard.primaryWorkspace")}</Link></Button>
          </div>
        }
      />

      {showReports ? (
        <section className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
          {selectedKpis.map((kpi) => (
            <StatCard
              key={kpi.key}
              label={t(kpi.labelKey as TranslationKey)}
              value={kpiValue(kpi)}
              delta={kpiDelta(kpi)}
              hint={kpiHint(kpi, t)}
              icon={kpiIcon(kpi)}
            />
          ))}
          {analyticsQuery.isLoading && selectedKpis.length === 0
            ? Array.from({ length: 4 }).map((_, index) => (
                <StatCard key={index} label={t("common.loading")} value="-" icon={BarChart3} />
              ))
            : null}
        </section>
      ) : null}

      <section className="grid grid-cols-1 gap-4 lg:grid-cols-3">
        <div className="space-y-4 lg:col-span-2">
          <Card>
            <CardHeader className="pb-3">
              <CardTitle>{t("dashboard.roleWorkspace")}</CardTitle>
            </CardHeader>
            <CardContent className="grid grid-cols-1 gap-2 sm:grid-cols-2 xl:grid-cols-3">
              {roleModules.map(({ module, canManage }) => {
                const Icon = module.icon;
                return (
                  <Link
                    key={module.id}
                    href={module.href}
                    className="group flex min-h-20 items-center gap-3 rounded-md border border-border bg-surface-elevated p-3 transition-colors hover:border-primary/40 hover:bg-primary/5"
                  >
                    <span className="flex h-9 w-9 items-center justify-center rounded-md bg-primary/10 text-primary">
                      <Icon className="h-4 w-4" />
                    </span>
                    <span className="min-w-0">
                      <span className="block truncate text-sm font-medium">{t(MODULE_LABEL_KEYS[module.id])}</span>
                      <span className="block truncate text-xs text-muted-foreground">{canManage ? t("access.canManage") : t("access.canView")}</span>
                    </span>
                  </Link>
                );
              })}
            </CardContent>
          </Card>

          {showReports ? (
            <Card>
              <CardHeader className="pb-3">
                <CardTitle>{t("analytics.operationalQueues")}</CardTitle>
              </CardHeader>
              <CardContent className="grid gap-2 md:grid-cols-2">
                {(commandCenter?.queues ?? []).slice(0, 8).map((queue) => (
                  <Link
                    key={queue.key}
                    href={queue.href ?? routes.analytics}
                    className="flex items-center justify-between gap-3 rounded-md border border-border bg-surface-elevated px-3 py-2 hover:border-primary/40 hover:bg-primary/5"
                  >
                    <span className="min-w-0">
                      <span className="block truncate text-sm font-medium">{queueLabel(queue, t)}</span>
                      <span className="block truncate text-xs text-muted-foreground">{queue.sourceModule}</span>
                    </span>
                    <Badge variant={queue.priority === "critical" ? "destructive" : queue.priority === "warning" ? "warning" : "muted"} className="tabular-nums">
                      {queue.value}
                    </Badge>
                  </Link>
                ))}
                {!analyticsQuery.isLoading && (commandCenter?.queues ?? []).length === 0 ? (
                  <p className="text-sm text-muted-foreground">{t("analytics.emptyDesc")}</p>
                ) : null}
              </CardContent>
            </Card>
          ) : null}
        </div>
        <ActivityEventFeed
          params={{ pageSize: 8 }}
          title={t("dashboard.recentActivity")}
          compact
        />
      </section>
    </>
  );
}
