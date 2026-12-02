"use client";

import { Plus, ShieldCheck, Wallet } from "lucide-react";
import Link from "next/link";

import { StatCard } from "@/components/dashboard/stat-card";
import {
  ClaimStatusBadge,
  EligibilityStatusBadge,
  PolicyStatusBadge,
} from "@/components/insurance/claim-status-badge";
import { Breadcrumbs } from "@/components/layout/breadcrumbs";
import { DataTable, type Column } from "@/components/shared/data-table";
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
import {
  Tabs,
  TabsContent,
  TabsList,
  TabsTrigger,
} from "@/components/ui/tabs";
import { routes } from "@/config/routes";
import { useI18n } from "@/i18n";
import { getApiErrorMessage } from "@/lib/api/errors";
import {
  useInsuranceClaims,
  useInsuranceDashboard,
  useInsurancePolicies,
  useInsuranceProviders,
} from "@/lib/hooks/use-insurance";
import { formatCurrency, formatDate } from "@/lib/utils/format";
import { type Claim, type InsurancePolicy, type InsuranceProvider } from "@/types/insurance";

export default function InsuranceOverviewPage() {
  const { t } = useI18n();

  const claimColumns: Column<Claim>[] = [
    {
      key: "claim",
      header: t("common.claim"),
      cell: (claim) => (
        <div className="flex flex-col">
          <Link className="font-mono text-sm hover:underline" href={routes.insurance.claimDetail(claim.id)}>
            {claim.claimNumber}
          </Link>
          <span className="text-xs text-muted-foreground">
            {claim.serviceDate ? formatDate(claim.serviceDate) : t("pages.insurance.serviceDatePending")}
          </span>
        </div>
      ),
    },
    {
      key: "patient",
      header: t("common.patient"),
      cell: (claim) => (
        <div className="flex flex-col">
          <span className="font-medium">{claim.patientName}</span>
          <span className="text-xs text-muted-foreground">{t("common.mrn")} {claim.patientMrn}</span>
        </div>
      ),
    },
    { key: "payer", header: t("pages.insurance.payer"), cell: (claim) => claim.providerName },
    {
      key: "amount",
      header: t("pages.insurance.billed"),
      className: "text-right",
      cell: (claim) => (
        <span className="font-medium tabular-nums">{formatCurrency(claim.billedAmount)}</span>
      ),
    },
    { key: "status", header: t("common.status"), cell: (claim) => <ClaimStatusBadge status={claim.status} /> },
  ];

  const policyColumns: Column<InsurancePolicy>[] = [
    {
      key: "patient",
      header: t("common.patient"),
      cell: (policy) => (
        <Link href={routes.insurance.policyDetail(policy.id)} className="flex flex-col hover:underline">
          <span className="font-medium">{policy.patientName}</span>
          <span className="text-xs text-muted-foreground">{t("common.mrn")} {policy.patientMrn}</span>
        </Link>
      ),
    },
    {
      key: "coverage",
      header: t("pages.insurance.coverage"),
      cell: (policy) => (
        <div className="flex flex-col">
          <span>{policy.providerName}</span>
          <span className="text-xs text-muted-foreground">{policy.planName}</span>
        </div>
      ),
    },
    { key: "policy", header: t("pages.insurance.policyNumber"), cell: (policy) => <span className="font-mono text-sm">{policy.policyNumber}</span> },
    { key: "status", header: t("common.status"), cell: (policy) => <PolicyStatusBadge status={policy.status} /> },
    {
      key: "eligibility",
      header: t("pages.insurance.eligibility"),
      cell: (policy) => <EligibilityStatusBadge status={policy.eligibilityStatus} />,
    },
  ];

  const providerColumns: Column<InsuranceProvider>[] = [
    {
      key: "provider",
      header: t("insurance.provider"),
      cell: (provider) => (
        <div className="flex flex-col">
          <span className="font-medium">{provider.name}</span>
          <span className="text-xs text-muted-foreground">{provider.payerId ?? t("pages.insurance.noPayerId")}</span>
        </div>
      ),
    },
    { key: "contact", header: t("pages.insurance.contact"), cell: (provider) => provider.contactEmail ?? provider.contactPhone ?? "—" },
    {
      key: "status",
      header: t("common.status"),
      cell: (provider) => (provider.isActive ? t("common.active") : t("common.inactive")),
    },
  ];
  const dashboardQuery = useInsuranceDashboard();
  const claimsQuery = useInsuranceClaims({ page: 1, pageSize: 5 });
  const policiesQuery = useInsurancePolicies({ page: 1, pageSize: 5 });
  const providersQuery = useInsuranceProviders({ page: 1, pageSize: 5 });
  const dashboard = dashboardQuery.data;

  if (dashboardQuery.isError) {
    return (
      <ErrorState
        description={getApiErrorMessage(dashboardQuery.error)}
        onRetry={() => dashboardQuery.refetch()}
      />
    );
  }

  return (
    <>
      <Breadcrumbs items={[{ label: t("common.home"), href: routes.dashboard }, { label: t("pages.insurance.title") }]} />
      <PageHeader
        title={t("pages.insurance.title")}
        description={t("pages.insurance.description")}
        actions={
          <>
            <Button variant="outline" asChild>
              <Link href={routes.insurance.providers}>
                <ShieldCheck className="h-4 w-4" /> {t("insurance.providers")}
              </Link>
            </Button>
            <Button asChild>
              <Link href={routes.insurance.claims}>
                <Plus className="h-4 w-4" /> {t("pages.insurance.newClaim")}
              </Link>
            </Button>
          </>
        }
      />

      <section className="grid grid-cols-2 gap-3 sm:grid-cols-4">
        <StatCard
          label={t("pages.insurance.outstandingBilled")}
          value={formatCurrency(dashboard?.totalBilledAmount ?? 0)}
          icon={Wallet}
          hint={t("pages.insurance.allOpenClaims")}
        />
        <StatCard
          label={t("pages.insurance.payerPaid")}
          value={formatCurrency(dashboard?.totalPayerPaidAmount ?? 0)}
          hint={collectionRate(dashboard, t)}
        />
        <StatCard
          label={t("pages.insurance.patientResponsibility")}
          value={formatCurrency(dashboard?.totalPatientResponsibilityAmount ?? 0)}
          hint={t("pages.insurance.patientShareHint")}
        />
        <StatCard
          label={t("pages.insurance.denialRate")}
          value={denialRate(dashboard)}
          hint={t("pages.insurance.deniedPartialHint", {
            denied: dashboard?.deniedClaims ?? 0,
            partial: dashboard?.partiallyApprovedClaims ?? 0,
          })}
        />
      </section>

      <Card>
        <CardHeader className="pb-2">
          <CardTitle>{t("pages.insurance.claimsPipeline")}</CardTitle>
          <CardDescription>
            {t("pages.insurance.claimsPipelineDesc", { count: dashboard?.totalClaims ?? 0 })}
          </CardDescription>
        </CardHeader>
        <CardContent>
          <PipelineBar dashboard={dashboard} />
        </CardContent>
      </Card>

      <Tabs defaultValue="claims">
        <TabsList>
          <TabsTrigger value="claims">{t("common.claims")}</TabsTrigger>
          <TabsTrigger value="policies">{t("pages.insurance.patientPolicies")}</TabsTrigger>
          <TabsTrigger value="providers">{t("insurance.providers")}</TabsTrigger>
        </TabsList>

        <TabsContent value="claims">
          <Card>
            <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-3">
              <div>
                <CardTitle>{t("pages.insurance.recentClaims")}</CardTitle>
                <CardDescription>{t("pages.insurance.recentClaimsDesc")}</CardDescription>
              </div>
              <Button variant="ghost" size="sm" asChild>
                <Link href={routes.insurance.claims}>{t("common.viewAll")}</Link>
              </Button>
            </CardHeader>
            <CardContent className="pt-0">
              <DataTable
                columns={claimColumns}
                rows={claimsQuery.data?.data ?? []}
                rowKey={(claim) => claim.id}
                isLoading={claimsQuery.isLoading}
                error={
                  claimsQuery.isError
                    ? { message: getApiErrorMessage(claimsQuery.error), onRetry: () => claimsQuery.refetch() }
                    : null
                }
                emptyTitle={t("pages.insurance.noClaims")}
                emptyDescription={t("pages.insurance.noClaimsDesc")}
              />
            </CardContent>
          </Card>
        </TabsContent>

        <TabsContent value="policies">
          <Card>
            <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-3">
              <div>
                <CardTitle>{t("pages.insurance.patientPolicies")}</CardTitle>
                <CardDescription>{t("pages.insurance.patientPoliciesDesc")}</CardDescription>
              </div>
              <Button variant="ghost" size="sm" asChild>
                <Link href={routes.insurance.policies}>{t("pages.insurance.managePolicies")}</Link>
              </Button>
            </CardHeader>
            <CardContent className="pt-0">
              <DataTable
                columns={policyColumns}
                rows={policiesQuery.data?.data ?? []}
                rowKey={(policy) => policy.id}
                isLoading={policiesQuery.isLoading}
                error={
                  policiesQuery.isError
                    ? { message: getApiErrorMessage(policiesQuery.error), onRetry: () => policiesQuery.refetch() }
                    : null
                }
                emptyTitle={t("pages.insurance.noPolicies")}
                emptyDescription={t("pages.insurance.noPoliciesDesc")}
              />
            </CardContent>
          </Card>
        </TabsContent>

        <TabsContent value="providers">
          <Card>
            <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-3">
              <div>
                <CardTitle>{t("pages.insurance.providerDirectory")}</CardTitle>
                <CardDescription>{t("pages.insurance.providerDirectoryDesc")}</CardDescription>
              </div>
              <Button variant="ghost" size="sm" asChild>
                <Link href={routes.insurance.providers}>{t("pages.insurance.viewProviders")}</Link>
              </Button>
            </CardHeader>
            <CardContent className="pt-0">
              <DataTable
                columns={providerColumns}
                rows={providersQuery.data?.data ?? []}
                rowKey={(provider) => provider.id}
                isLoading={providersQuery.isLoading}
                error={
                  providersQuery.isError
                    ? { message: getApiErrorMessage(providersQuery.error), onRetry: () => providersQuery.refetch() }
                    : null
                }
                emptyTitle={t("pages.insurance.noProviders")}
                emptyDescription={t("pages.insurance.noProvidersDesc")}
              />
            </CardContent>
          </Card>
        </TabsContent>
      </Tabs>
    </>
  );
}

/* ── pipeline bar + KPI helpers ───────────────────────────── */

import { type TranslationKey } from "@/i18n";
import { type InsuranceDashboard } from "@/types/insurance";

const PIPELINE: Array<{
  key: keyof Pick<
    InsuranceDashboard,
    | "pendingClaims"
    | "submittedClaims"
    | "approvedClaims"
    | "partiallyApprovedClaims"
    | "deniedClaims"
  >;
  labelKey: TranslationKey;
  tone: string;
}> = [
  { key: "pendingClaims", labelKey: "pages.insurance.status.pending", tone: "bg-muted-foreground/40" },
  { key: "submittedClaims", labelKey: "pages.insurance.status.submitted", tone: "bg-primary/70" },
  { key: "approvedClaims", labelKey: "pages.insurance.status.approved", tone: "bg-success" },
  { key: "partiallyApprovedClaims", labelKey: "pages.insurance.status.partial", tone: "bg-warning" },
  { key: "deniedClaims", labelKey: "pages.insurance.status.denied", tone: "bg-destructive" },
];

function PipelineBar({ dashboard }: { dashboard: InsuranceDashboard | undefined }) {
  const { t } = useI18n();
  const total = Math.max(1, dashboard?.totalClaims ?? 0);
  return (
    <div className="space-y-2">
      <div
        className="flex h-2 w-full overflow-hidden rounded-full bg-muted"
        role="img"
        aria-label={t("pages.insurance.pipelineAria")}
      >
        {PIPELINE.map((seg) => {
          const value = (dashboard?.[seg.key] ?? 0) as number;
          const width = (value / total) * 100;
          if (width <= 0) return null;
          return (
            <span
              key={seg.key}
              className={seg.tone}
              style={{ width: `${width}%` }}
              title={`${t(seg.labelKey)}: ${value}`}
            />
          );
        })}
      </div>
      <div className="grid grid-cols-2 gap-2 text-[11px] sm:grid-cols-5">
        {PIPELINE.map((seg) => {
          const value = (dashboard?.[seg.key] ?? 0) as number;
          return (
            <div key={seg.key} className="flex items-center gap-1.5">
              <span className={`h-2 w-2 shrink-0 rounded-full ${seg.tone}`} aria-hidden />
              <span className="text-muted-foreground">{t(seg.labelKey)}:</span>
              <span className="font-mono tabular-nums">{value}</span>
            </div>
          );
        })}
      </div>
    </div>
  );
}

function denialRate(dashboard: InsuranceDashboard | undefined): string {
  if (!dashboard) return "—";
  const adjudicated =
    (dashboard.approvedClaims ?? 0) +
    (dashboard.partiallyApprovedClaims ?? 0) +
    (dashboard.deniedClaims ?? 0);
  if (adjudicated === 0) return "0%";
  return `${Math.round(((dashboard.deniedClaims ?? 0) / adjudicated) * 100)}%`;
}

function collectionRate(
  dashboard: InsuranceDashboard | undefined,
  t: (key: TranslationKey, values?: Record<string, string | number>) => string,
): string {
  if (!dashboard) return "—";
  const billed = Number(dashboard.totalBilledAmount) || 0;
  const paid = Number(dashboard.totalPayerPaidAmount) || 0;
  if (billed === 0) return t("pages.insurance.zeroCollected");
  return t("pages.insurance.percentOfBilled", { percent: Math.round((paid / billed) * 100) });
}
