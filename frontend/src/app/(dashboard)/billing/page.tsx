"use client";

import { FilePlus2, Receipt, Wallet } from "lucide-react";
import Link from "next/link";

import { InvoiceStatusBadge } from "@/components/billing/billing-status-badge";
import { StatCard } from "@/components/dashboard/stat-card";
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
import { routes } from "@/config/routes";
import { useI18n } from "@/i18n";
import { getApiErrorMessage } from "@/lib/api/errors";
import { useBillingDashboard } from "@/lib/hooks/use-billing";
import { formatCurrency, formatDate } from "@/lib/utils/format";
import { type BillingInvoice } from "@/types/billing";

export default function BillingPage() {
  const { t } = useI18n();
  const dashboardQuery = useBillingDashboard();
  const dashboard = dashboardQuery.data;
  const columns: Column<BillingInvoice>[] = [
    {
      key: "invoice",
      header: t("common.invoice"),
      cell: (invoice) => (
        <Link href={routes.billing.invoiceDetail(invoice.id)} className="flex flex-col hover:underline">
          <span className="font-mono text-sm">{invoice.invoiceNumber}</span>
          <span className="text-xs text-muted-foreground">
            {t("pages.billing.invoiceIssued", { date: formatDate(invoice.issueDate) })}
          </span>
        </Link>
      ),
    },
    {
      key: "patient",
      header: t("common.patient"),
      cell: (invoice) => (
        <div className="flex flex-col">
          <span className="font-medium">{invoice.patientName}</span>
          <span className="text-xs text-muted-foreground">{t("common.mrn")} {invoice.patientMrn}</span>
        </div>
      ),
    },
    {
      key: "claim",
      header: t("common.claim"),
      cell: (invoice) => invoice.claimNumber ?? "—",
      responsive: "md",
    },
    {
      key: "balance",
      header: t("common.balance"),
      className: "text-right",
      cell: (invoice) => <span className="font-medium tabular-nums">{formatCurrency(invoice.balanceAmount)}</span>,
    },
    { key: "status", header: t("common.status"), cell: (invoice) => <InvoiceStatusBadge status={invoice.status} /> },
  ];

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
      <Breadcrumbs items={[{ label: t("common.home"), href: routes.dashboard }, { label: t("pages.billing.title") }]} />
      <PageHeader
        title={t("pages.billing.title")}
        description={t("pages.billing.description")}
        actions={
          <>
            <Button variant="outline" asChild>
              <Link href={routes.billing.invoices}>
                <Receipt className="h-4 w-4" /> {t("common.invoices")}
              </Link>
            </Button>
            <Button asChild>
              <Link href={routes.billing.invoices}>
                <FilePlus2 className="h-4 w-4" /> {t("pages.billing.createInvoice")}
              </Link>
            </Button>
          </>
        }
      />

      <section className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <StatCard
          label={t("pages.billing.outstandingBalance")}
          value={formatCurrency(dashboard?.outstandingBalance ?? 0)}
          icon={Wallet}
          hint={t("pages.billing.openPatientBalance")}
        />
        <StatCard
          label={t("pages.insurance.patientResponsibility")}
          value={formatCurrency(dashboard?.patientBalance ?? 0)}
          hint={t("pages.billing.allInvoices")}
        />
        <StatCard
          label={t("pages.billing.insuranceResponsibility")}
          value={formatCurrency(dashboard?.insuranceResponsibility ?? 0)}
          hint={t("pages.billing.claimLinkedShare")}
        />
        <StatCard
          label={t("pages.billing.paymentsCollected")}
          value={formatCurrency(dashboard?.paymentsCollected ?? 0)}
          hint={t("pages.billing.refunded", { amount: formatCurrency(dashboard?.refundsIssued ?? 0) })}
        />
      </section>

      <div className="grid grid-cols-1 gap-4 lg:grid-cols-3">
        <Card className="lg:col-span-2">
          <CardHeader className="flex flex-row items-center justify-between space-y-0">
            <div>
              <CardTitle>{t("pages.billing.recentInvoices")}</CardTitle>
              <CardDescription>{t("pages.billing.recentInvoicesDesc")}</CardDescription>
            </div>
            <Button variant="ghost" size="sm" asChild>
              <Link href={routes.billing.invoices}>{t("common.viewAll")}</Link>
            </Button>
          </CardHeader>
          <CardContent>
            <DataTable
              columns={columns}
              rows={dashboard?.recentInvoices ?? []}
              rowKey={(invoice) => invoice.id}
              isLoading={dashboardQuery.isLoading}
              emptyTitle={t("pages.billing.noInvoices")}
              emptyDescription={t("pages.billing.noInvoicesDesc")}
            />
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>{t("pages.billing.revenueStatus")}</CardTitle>
            <CardDescription>{t("pages.billing.revenueStatusDesc")}</CardDescription>
          </CardHeader>
          <CardContent className="space-y-3 text-sm">
            <Row label={t("common.draft")} value={dashboard?.draftInvoices ?? 0} />
            <Row label={t("common.issued")} value={dashboard?.issuedInvoices ?? 0} />
            <Row label={t("common.partiallyPaid")} value={dashboard?.partiallyPaidInvoices ?? 0} />
            <Row label={t("common.paid")} value={dashboard?.paidInvoices ?? 0} />
            <Row label={t("common.voided")} value={dashboard?.voidedInvoices ?? 0} />
            <Row label={t("common.refunded")} value={dashboard?.refundedInvoices ?? 0} />
          </CardContent>
        </Card>
      </div>
    </>
  );
}

function Row({ label, value }: { label: string; value: React.ReactNode }) {
  return (
    <div className="flex items-center justify-between gap-4 rounded-lg border border-border px-3 py-2">
      <span className="text-muted-foreground">{label}</span>
      <span className="font-medium tabular-nums">{value}</span>
    </div>
  );
}
