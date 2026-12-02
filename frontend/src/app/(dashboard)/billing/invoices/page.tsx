"use client";

import { FilePlus2, Plus } from "lucide-react";
import Link from "next/link";
import { useState } from "react";

import { InvoiceForm } from "@/components/billing/invoice-form";
import { InvoiceStatusBadge } from "@/components/billing/billing-status-badge";
import { Breadcrumbs } from "@/components/layout/breadcrumbs";
import { ActiveFilterChips } from "@/components/shared/active-filter-chips";
import { DataTable, type Column } from "@/components/shared/data-table";
import { EmptyState } from "@/components/shared/empty-state";
import { ErrorState } from "@/components/shared/error-state";
import { FilterBar } from "@/components/shared/filter-bar";
import { PageHeader } from "@/components/shared/page-header";
import { Button } from "@/components/ui/button";
import {
  Sheet,
  SheetBody,
  SheetContent,
  SheetDescription,
  SheetHeader,
  SheetTitle,
} from "@/components/ui/sheet";
import { routes } from "@/config/routes";
import { useI18n } from "@/i18n";
import { billingApi } from "@/lib/api/billing";
import { getApiErrorMessage } from "@/lib/api/errors";
import { hasCapability } from "@/lib/auth/permissions";
import { useBillingPriceOptions, useCreateInvoiceFromVisit, useBillingInvoices } from "@/lib/hooks/use-billing";
import { useDebounce } from "@/lib/hooks/use-debounce";
import { useInsuranceClaims } from "@/lib/hooks/use-insurance";
import { useUrlState } from "@/lib/hooks/use-url-state";
import { useVisits } from "@/lib/hooks/use-visits";
import { formatCurrency, formatDate } from "@/lib/utils/format";
import { toastError, toastSaved } from "@/lib/utils/toast";
import { useAuthStore } from "@/store/auth-store";
import { type BillingInvoice, type BillingInvoiceFromVisitPayload, type InvoiceStatus } from "@/types/billing";

export default function BillingInvoicesPage() {
  const { t } = useI18n();
  const [filters, setFilters, resetFilters] = useUrlState({ q: "", status: "all", balance: "all" });
  const debouncedSearch = useDebounce(filters.q, 250);
  const [page, setPage] = useState(1);
  const [creating, setCreating] = useState(false);
  const userRole = useAuthStore((s) => s.user?.role);
  const canManage = hasCapability(userRole, "BILLING_MANAGE");
  const canViewVisits = hasCapability(userRole, "VISITS_VIEW");
  const invoicesQuery = useBillingInvoices({
    page,
    pageSize: 25,
    search: debouncedSearch || undefined,
    status: filters.status === "all" ? undefined : (filters.status as InvoiceStatus),
    hasBalance: filters.balance === "all" ? undefined : filters.balance === "open",
  });
  const visitsQuery = useVisits(
    { page: 1, pageSize: 200 },
    { enabled: creating && canViewVisits },
  );
  const claimsQuery = useInsuranceClaims({ page: 1, pageSize: 200 });
  const priceOptionsQuery = useBillingPriceOptions(todayDateInputValue(), creating);
  const createInvoice = useCreateInvoiceFromVisit();

  const STATUS_OPTIONS: Array<{ value: InvoiceStatus; label: string }> = [
    { value: "draft", label: t("common.draft") },
    { value: "issued", label: t("common.issued") },
    { value: "partially_paid", label: t("common.partiallyPaid") },
    { value: "paid", label: t("common.paid") },
    { value: "voided", label: t("common.voided") },
    { value: "refunded", label: t("common.refunded") },
  ];

  const columns: Column<BillingInvoice>[] = [
    {
      key: "invoice",
      header: t("common.invoice"),
      cell: (invoice) => (
        <Link href={routes.billing.invoiceDetail(invoice.id)} className="flex flex-col hover:underline">
          <span className="font-mono text-sm">{invoice.invoiceNumber}</span>
          <span className="text-xs text-muted-foreground">{t("pages.billing.invoices.due", { date: formatDate(invoice.dueDate) })}</span>
        </Link>
      ),
      sortAccessor: (invoice) => invoice.invoiceNumber,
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
      key: "patientResp",
      header: t("pages.billing.invoices.patientResp"),
      className: "text-right",
      cell: (invoice) => <span className="tabular-nums">{formatCurrency(invoice.patientResponsibilityAmount)}</span>,
    },
    {
      key: "balance",
      header: t("common.balance"),
      className: "text-right",
      sortAccessor: (invoice) => invoice.balanceAmount,
      cell: (invoice) => (
        <span
          className={
            invoice.balanceAmount > 0
              ? "font-mono font-semibold tabular-nums text-warning"
              : "font-mono tabular-nums text-muted-foreground"
          }
        >
          {formatCurrency(invoice.balanceAmount)}
        </span>
      ),
    },
    { key: "status", header: t("common.status"), cell: (invoice) => <InvoiceStatusBadge status={invoice.status} /> },
  ];

  async function create(visitId: string, payload: BillingInvoiceFromVisitPayload) {
    try {
      const invoice = await createInvoice.mutateAsync({ visitId, payload });
      toastSaved(t("pages.billing.invoices.createdToast", { invoiceNumber: invoice.invoiceNumber }));
      setCreating(false);
    } catch (error) {
      toastError(t("pages.billing.invoices.createFailed"), getApiErrorMessage(error));
    }
  }

  function renderInvoiceCreateBody() {
    if (!canViewVisits) {
      return (
        <EmptyState
          title={t("pages.billing.invoices.visitLookupUnavailable")}
          description={t("pages.billing.invoices.visitLookupUnavailableDesc")}
        />
      );
    }

    if (visitsQuery.isLoading) {
      return (
        <div className="rounded-lg border border-border bg-surface/40 p-4 text-sm text-muted-foreground">
          {t("pages.billing.invoices.loadingVisitLookup")}
        </div>
      );
    }

    if (visitsQuery.isError) {
      return (
        <ErrorState
          title={t("pages.billing.invoices.visitLookupFailed")}
          description={getApiErrorMessage(visitsQuery.error)}
          onRetry={() => visitsQuery.refetch()}
        />
      );
    }

    return (
      <InvoiceForm
        visits={visitsQuery.data?.data ?? []}
        claims={claimsQuery.data?.data ?? []}
        priceOptions={priceOptionsQuery.data ?? []}
        priceOptionsServiceDate={todayDateInputValue()}
        pricesLoading={priceOptionsQuery.isLoading}
        pricesError={priceOptionsQuery.isError ? getApiErrorMessage(priceOptionsQuery.error) : undefined}
        loading={createInvoice.isPending}
        onCancel={() => setCreating(false)}
        onLoadPriceOptions={billingApi.listPriceOptions}
        onRetryPrices={() => priceOptionsQuery.refetch()}
        onSubmit={create}
      />
    );
  }

  return (
    <>
      <Breadcrumbs
        items={[
          { label: t("common.home"), href: routes.dashboard },
          { label: t("pages.billing.title"), href: routes.billing.list },
          { label: t("common.invoices") },
        ]}
      />
      <PageHeader
        title={t("common.invoices")}
        description={t("pages.billing.invoices.description")}
        actions={
          canManage ? (
            <Button onClick={() => setCreating(true)}>
              <Plus className="h-4 w-4" /> {t("pages.billing.createInvoice")}
            </Button>
          ) : null
        }
      />

      <FilterBar
        sticky
        search={filters.q}
        onSearchChange={(value) => {
          setFilters({ q: value });
          setPage(1);
        }}
        searchPlaceholder={t("pages.billing.invoices.searchPlaceholder")}
        values={{ status: filters.status, balance: filters.balance }}
        onChange={(id, value) => {
          setFilters({ [id]: value } as never);
          setPage(1);
        }}
        onReset={() => {
          resetFilters();
          setPage(1);
        }}
        filters={[
          { id: "status", label: t("common.status"), options: STATUS_OPTIONS },
          {
            id: "balance",
            label: t("common.balance"),
            options: [
              { value: "open", label: t("pages.billing.invoices.openBalance") },
              { value: "closed", label: t("pages.billing.invoices.noBalance") },
            ],
          },
        ]}
      />

      <ActiveFilterChips
        chips={[
          filters.q
            ? {
                id: "q",
                label: t("common.search"),
                value: `"${filters.q}"`,
                onClear: () => {
                  setFilters({ q: "" });
                  setPage(1);
                },
              }
            : null,
          filters.status !== "all"
            ? {
                id: "status",
                label: t("common.status"),
                value:
                  STATUS_OPTIONS.find((o) => o.value === filters.status)?.label ??
                  filters.status,
                onClear: () => {
                  setFilters({ status: "all" });
                  setPage(1);
                },
              }
            : null,
          filters.balance !== "all"
            ? {
                id: "balance",
                label: t("common.balance"),
                value: filters.balance === "open" ? t("pages.billing.invoices.openBalance") : t("pages.billing.invoices.noBalance"),
                onClear: () => {
                  setFilters({ balance: "all" });
                  setPage(1);
                },
              }
            : null,
        ]}
        onClearAll={() => {
          resetFilters();
          setPage(1);
        }}
      />

      <DataTable
        columns={columns}
        rows={invoicesQuery.data?.data ?? []}
        rowKey={(invoice) => invoice.id}
        isLoading={invoicesQuery.isLoading}
        error={
          invoicesQuery.isError
            ? { message: getApiErrorMessage(invoicesQuery.error), onRetry: () => invoicesQuery.refetch() }
            : null
        }
        emptyTitle={t("pages.billing.invoices.emptyTitle")}
        emptyDescription={t("pages.billing.invoices.emptyDescription")}
        emptyAction={
          canManage ? (
            <Button size="sm" onClick={() => setCreating(true)}>
              <FilePlus2 className="h-4 w-4" /> {t("pages.billing.invoices.createFirst")}
            </Button>
          ) : null
        }
        page={invoicesQuery.data?.page ?? page}
        pageSize={invoicesQuery.data?.pageSize ?? 25}
        total={invoicesQuery.data?.total ?? 0}
        onPageChange={setPage}
        density="compact"
        stickyHeader
      />

      <Sheet open={creating} onOpenChange={setCreating}>
        <SheetContent className="sm:max-w-2xl md:max-w-3xl">
          <SheetHeader>
            <SheetTitle>{t("pages.billing.invoices.createFromVisit")}</SheetTitle>
            <SheetDescription>
              {t("pages.billing.invoices.createFromVisitDesc")}
            </SheetDescription>
          </SheetHeader>
          <SheetBody>
            {renderInvoiceCreateBody()}
          </SheetBody>
        </SheetContent>
      </Sheet>
    </>
  );
}

function todayDateInputValue(): string {
  const today = new Date();
  today.setMinutes(today.getMinutes() - today.getTimezoneOffset());
  return today.toISOString().slice(0, 10);
}
