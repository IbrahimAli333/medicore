"use client";

import { ArrowLeft, Ban, CreditCard, Send, Undo2 } from "lucide-react";
import Link from "next/link";
import { useParams } from "next/navigation";
import { useState } from "react";

import { InvoiceStatusBadge, paymentMethodLabel, PaymentStatusBadge } from "@/components/billing/billing-status-badge";
import { PaymentForm } from "@/components/billing/payment-form";
import { ReasonDialog } from "@/components/billing/reason-dialog";
import { RefundDialog } from "@/components/billing/refund-dialog";
import { StatCard } from "@/components/dashboard/stat-card";
import { Breadcrumbs } from "@/components/layout/breadcrumbs";
import { ConfirmDialog } from "@/components/shared/confirm-dialog";
import { DataTable, type Column } from "@/components/shared/data-table";
import { ErrorState } from "@/components/shared/error-state";
import { PageHeader } from "@/components/shared/page-header";
import { RowActions, type RowAction } from "@/components/shared/row-actions";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import {
  Sheet,
  SheetBody,
  SheetContent,
  SheetDescription,
  SheetHeader,
  SheetTitle,
} from "@/components/ui/sheet";
import { Skeleton } from "@/components/ui/skeleton";
import { routes } from "@/config/routes";
import { useI18n } from "@/i18n";
import { enumLabel } from "@/i18n/enum-labels";
import { getApiErrorMessage } from "@/lib/api/errors";
import { hasCapability } from "@/lib/auth/permissions";
import {
  useBillingAuditEvents,
  useBillingInvoice,
  useIssueBillingInvoice,
  useRecordBillingPayment,
  useRefundBillingPayment,
  useVoidBillingInvoice,
  useVoidBillingPayment,
} from "@/lib/hooks/use-billing";
import { formatCurrency, formatDate, formatDateTime } from "@/lib/utils/format";
import { toastError, toastSaved } from "@/lib/utils/toast";
import { useAuthStore } from "@/store/auth-store";
import { type BillingLineItem, type BillingPayment, type BillingPaymentPayload } from "@/types/billing";

export default function BillingInvoiceDetailPage() {
  const { t } = useI18n();
  const params = useParams<{ id: string }>();
  const userRole = useAuthStore((s) => s.user?.role);
  const canManage = hasCapability(userRole, "BILLING_MANAGE");
  const invoiceQuery = useBillingInvoice(params.id);
  const auditQuery = useBillingAuditEvents({ page: 1, pageSize: 25, invoiceId: params.id });
  const issueInvoice = useIssueBillingInvoice();
  const voidInvoice = useVoidBillingInvoice();
  const recordPayment = useRecordBillingPayment();
  const voidPayment = useVoidBillingPayment();
  const refundPayment = useRefundBillingPayment();
  const [paymentOpen, setPaymentOpen] = useState(false);
  const [issueOpen, setIssueOpen] = useState(false);
  const [voidInvoiceOpen, setVoidInvoiceOpen] = useState(false);
  const [voidPaymentTarget, setVoidPaymentTarget] = useState<BillingPayment | null>(null);
  const [refundTarget, setRefundTarget] = useState<BillingPayment | null>(null);
  const invoice = invoiceQuery.data;
  // Mirrors the backend: insurer remittances settle the insurance share only.
  const insuranceOutstanding = invoice
    ? Math.max(
        invoice.insuranceResponsibilityAmount -
          invoice.payments
            .filter((payment) => payment.status !== "voided" && payment.paymentMethod === "insurance_remittance")
            .reduce((sum, payment) => sum + payment.amount - payment.refundedAmount, 0),
        0,
      )
    : 0;

  const lineColumns: Column<BillingLineItem>[] = [
    {
      key: "service",
      header: t("pages.billing.invoices.service"),
      cell: (item) => (
        <div className="flex flex-col">
          <span className="font-medium">{item.description}</span>
          <span className="text-xs text-muted-foreground">
            {item.serviceCode}
            {item.cptCode ? ` · CPT ${item.cptCode}` : ""}
          </span>
        </div>
      ),
    },
    { key: "date", header: t("common.date"), cell: (item) => formatDate(item.serviceDate), responsive: "md" },
    { key: "qty", header: t("pages.billing.invoices.qty"), className: "text-right", cell: (item) => item.quantity },
    { key: "unit", header: t("pages.billing.invoices.unit"), className: "text-right", cell: (item) => formatCurrency(item.unitPrice) },
    { key: "insurance", header: t("common.insurance"), className: "text-right", cell: (item) => formatCurrency(item.insuranceResponsibilityAmount) },
    { key: "patient", header: t("common.patient"), className: "text-right", cell: (item) => formatCurrency(item.patientResponsibilityAmount) },
    { key: "total", header: t("pages.billing.invoices.total"), className: "text-right", cell: (item) => formatCurrency(item.totalAmount) },
  ];

  const paymentColumns: Column<BillingPayment>[] = [
    { key: "paid", header: t("pages.billing.invoices.paidAt"), cell: (payment) => formatDateTime(payment.paidAt) },
    { key: "method", header: t("pages.billing.invoices.method"), cell: (payment) => paymentMethodLabel(payment.paymentMethod, t) },
    { key: "reference", header: t("pages.billing.invoices.reference"), cell: (payment) => payment.paymentReference ?? "—", responsive: "md" },
    { key: "amount", header: t("pages.billing.invoices.amount"), className: "text-right", cell: (payment) => formatCurrency(payment.amount) },
    { key: "refund", header: t("common.refunded"), className: "text-right", cell: (payment) => formatCurrency(payment.refundedAmount) },
    { key: "status", header: t("common.status"), cell: (payment) => <PaymentStatusBadge status={payment.status} /> },
    {
      key: "actions",
      header: "",
      width: "48px",
      className: "text-right",
      cell: (payment) => {
        if (!canManage || payment.status === "voided") return null;
        const remaining = payment.amount - payment.refundedAmount;
        const actions: (RowAction | "separator")[] = [];
        if (remaining > 0) {
          actions.push({
            id: "refund",
            label: t("pages.billing.invoices.refundAction"),
            icon: Undo2,
            onSelect: () => setRefundTarget(payment),
          });
        }
        actions.push({
          id: "void",
          label: t("pages.billing.invoices.voidPaymentAction"),
          icon: Ban,
          destructive: true,
          onSelect: () => setVoidPaymentTarget(payment),
        });
        return <RowActions actions={actions} />;
      },
    },
  ];

  async function confirmIssue() {
    if (!invoice) return;
    try {
      await issueInvoice.mutateAsync(invoice.id);
      toastSaved(t("pages.billing.invoices.issuedToast", { invoiceNumber: invoice.invoiceNumber }));
      setIssueOpen(false);
    } catch (error) {
      toastError(t("pages.billing.invoices.issueFailed"), getApiErrorMessage(error));
    }
  }

  async function confirmVoidInvoice(reason: string) {
    if (!invoice) return;
    try {
      await voidInvoice.mutateAsync({ id: invoice.id, reason });
      toastSaved(t("pages.billing.invoices.voidedToast", { invoiceNumber: invoice.invoiceNumber }));
      setVoidInvoiceOpen(false);
    } catch (error) {
      toastError(t("pages.billing.invoices.voidFailed"), getApiErrorMessage(error));
    }
  }

  async function postPayment(payload: BillingPaymentPayload) {
    if (!invoice) return;
    try {
      await recordPayment.mutateAsync({ invoiceId: invoice.id, payload });
      toastSaved(t("pages.billing.invoices.paymentPostedToast"));
      setPaymentOpen(false);
    } catch (error) {
      toastError(t("pages.billing.invoices.paymentPostFailed"), getApiErrorMessage(error));
    }
  }

  async function confirmVoidPayment(reason: string) {
    if (!voidPaymentTarget) return;
    try {
      await voidPayment.mutateAsync({ id: voidPaymentTarget.id, reason });
      toastSaved(t("pages.billing.invoices.paymentVoidedToast"));
      setVoidPaymentTarget(null);
    } catch (error) {
      toastError(t("pages.billing.invoices.paymentVoidFailed"), getApiErrorMessage(error));
    }
  }

  async function confirmRefund(amount: number, notes: string) {
    if (!refundTarget) return;
    try {
      await refundPayment.mutateAsync({
        id: refundTarget.id,
        amount,
        notes: notes || undefined,
      });
      toastSaved(t("pages.billing.invoices.refundedToast", { amount: formatCurrency(amount) }));
      setRefundTarget(null);
    } catch (error) {
      toastError(t("pages.billing.invoices.refundFailed"), getApiErrorMessage(error));
    }
  }

  if (invoiceQuery.isLoading) {
    return (
      <div className="space-y-4">
        <Skeleton className="h-24" />
        <Skeleton className="h-80" />
      </div>
    );
  }

  if (invoiceQuery.isError || !invoice) {
    return (
      <ErrorState
        description={getApiErrorMessage(invoiceQuery.error)}
        onRetry={() => invoiceQuery.refetch()}
      />
    );
  }

  return (
    <>
      <Breadcrumbs
        items={[
          { label: t("common.home"), href: routes.dashboard },
          { label: t("pages.billing.title"), href: routes.billing.list },
          { label: t("common.invoices"), href: routes.billing.invoices },
          { label: invoice.invoiceNumber },
        ]}
      />
      <PageHeader
        title={invoice.invoiceNumber}
        description={`${invoice.patientName} · ${t("common.mrn")} ${invoice.patientMrn}`}
        actions={
          <>
            <InvoiceStatusBadge status={invoice.status} />
            <Button variant="outline" asChild>
              <Link href={routes.billing.invoices}>
                <ArrowLeft className="h-4 w-4" /> {t("common.back")}
              </Link>
            </Button>
            {canManage ? (
              <>
                {invoice.status === "draft" ? (
                  <Button onClick={() => setIssueOpen(true)}>
                    <Send className="h-4 w-4" /> {t("pages.billing.invoices.issue")}
                  </Button>
                ) : null}
                {invoice.status !== "draft" && invoice.status !== "voided" ? (
                  <Button
                    onClick={() => setPaymentOpen(true)}
                    disabled={invoice.balanceAmount <= 0 && insuranceOutstanding <= 0}
                  >
                    <CreditCard className="h-4 w-4" /> {t("pages.billing.invoices.recordPayment")}
                  </Button>
                ) : null}
                {invoice.status !== "voided" ? (
                  <Button
                    variant="outline"
                    className="text-destructive hover:text-destructive"
                    onClick={() => setVoidInvoiceOpen(true)}
                  >
                    <Ban className="h-4 w-4" /> {t("pages.billing.invoices.void")}
                  </Button>
                ) : null}
              </>
            ) : null}
          </>
        }
      />

      <section className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <StatCard label={t("pages.billing.invoices.subtotal")} value={formatCurrency(invoice.subtotalAmount)} />
        <StatCard label={t("pages.billing.insuranceResponsibility")} value={formatCurrency(invoice.insuranceResponsibilityAmount)} />
        <StatCard label={t("pages.billing.invoices.patientResponsibility")} value={formatCurrency(invoice.patientResponsibilityAmount)} />
        <StatCard label={t("common.balance")} value={formatCurrency(invoice.balanceAmount)} />
      </section>

      <div className="grid grid-cols-1 gap-4 lg:grid-cols-3">
        <Card>
          <CardHeader>
            <CardTitle>{t("pages.billing.invoices.invoiceContext")}</CardTitle>
          </CardHeader>
          <CardContent className="space-y-3 text-sm">
            <Row label={t("pages.billing.invoices.visit")} value={invoice.visitReference ?? "—"} />
            <Row label={t("pages.billing.invoices.visitType")} value={enumLabel(t, "visit.type", invoice.visitType)} />
            <Row label={t("common.claim")} value={invoice.claimNumber ?? "—"} />
            <Row label={t("pages.billing.invoices.claimStatus")} value={invoice.claimStatus ?? "—"} />
            <Row label={t("common.issued")} value={formatDate(invoice.issueDate)} />
            <Row label={t("common.due")} value={formatDate(invoice.dueDate)} />
          </CardContent>
        </Card>

        <Card className="lg:col-span-2">
          <CardHeader>
            <CardTitle>{t("pages.billing.invoices.responsibilityBreakdown")}</CardTitle>
          </CardHeader>
          <CardContent className="grid grid-cols-1 gap-3 text-sm sm:grid-cols-2">
            <Row label={t("common.paid")} value={formatCurrency(invoice.paidAmount)} />
            <Row label={t("common.refunded")} value={formatCurrency(invoice.refundedAmount)} />
            <Row label={t("pages.billing.invoices.patientBalance")} value={formatCurrency(invoice.balanceAmount)} />
            <Row label={t("pages.billing.invoices.notes")} value={invoice.notes ?? "—"} />
          </CardContent>
        </Card>
      </div>

      <Card>
        <CardHeader>
          <CardTitle>{t("pages.billing.invoices.lineItems")}</CardTitle>
        </CardHeader>
        <CardContent>
          <DataTable
            columns={lineColumns}
            rows={invoice.lineItems}
            rowKey={(item) => item.id}
            emptyTitle={t("pages.billing.invoices.noLineItems")}
            emptyDescription={t("pages.billing.invoices.noLineItemsDesc")}
            density="compact"
          />
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>{t("pages.billing.invoices.payments")}</CardTitle>
        </CardHeader>
        <CardContent>
          <DataTable
            columns={paymentColumns}
            rows={invoice.payments}
            rowKey={(payment) => payment.id}
            emptyTitle={t("pages.billing.invoices.noPayments")}
            emptyDescription={t("pages.billing.invoices.noPaymentsDesc")}
            density="compact"
          />
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>{t("pages.billing.invoices.auditEvents")}</CardTitle>
        </CardHeader>
        <CardContent className="space-y-3">
          {auditQuery.isLoading ? (
            <Skeleton className="h-24" />
          ) : auditQuery.isError ? (
            <ErrorState
              description={getApiErrorMessage(auditQuery.error)}
              onRetry={() => auditQuery.refetch()}
            />
          ) : auditQuery.data?.data.length ? (
            auditQuery.data.data.map((event) => (
              <div key={event.id} className="rounded-lg border border-border p-3 text-sm">
                <div className="flex items-center justify-between gap-3">
                  <span className="font-medium">{enumLabel(t, "audit.action", event.action)}</span>
                  <span className="text-xs text-muted-foreground">{formatDateTime(event.createdAt)}</span>
                </div>
                <p className="mt-1 text-xs text-muted-foreground">
                  {enumLabel(t, "audit.entity", event.entityType)} · {event.actorName ?? t("common.unknown")}
                </p>
              </div>
            ))
          ) : (
            <p className="rounded-lg border border-dashed border-border py-10 text-center text-sm text-muted-foreground">
              {t("pages.billing.invoices.noAuditEvents")}
            </p>
          )}
        </CardContent>
      </Card>

      <Sheet open={paymentOpen} onOpenChange={setPaymentOpen}>
        <SheetContent>
          <SheetHeader>
            <SheetTitle>{t("pages.billing.invoices.recordPayment")}</SheetTitle>
            <SheetDescription>
              {t("pages.billing.invoices.recordPaymentDesc")}
            </SheetDescription>
          </SheetHeader>
          <SheetBody>
            <PaymentForm
              maxAmount={invoice.balanceAmount}
              maxInsuranceAmount={insuranceOutstanding}
              loading={recordPayment.isPending}
              onCancel={() => setPaymentOpen(false)}
              onSubmit={postPayment}
            />
          </SheetBody>
        </SheetContent>
      </Sheet>

      <ConfirmDialog
        open={issueOpen}
        onOpenChange={setIssueOpen}
        title={t("pages.billing.invoices.issueTitle", { invoiceNumber: invoice.invoiceNumber })}
        description={t("pages.billing.invoices.issueDesc")}
        confirmLabel={t("pages.billing.invoices.issueConfirm")}
        loading={issueInvoice.isPending}
        onConfirm={confirmIssue}
      />

      <ReasonDialog
        open={voidInvoiceOpen}
        onOpenChange={setVoidInvoiceOpen}
        title={t("pages.billing.invoices.voidTitle", { invoiceNumber: invoice.invoiceNumber })}
        description={t("pages.billing.invoices.voidDesc")}
        reasonLabel={t("pages.billing.invoices.voidReasonLabel")}
        placeholder={t("pages.billing.invoices.voidPlaceholder")}
        confirmLabel={t("pages.billing.invoices.voidConfirm")}
        loading={voidInvoice.isPending}
        onConfirm={confirmVoidInvoice}
      />

      <ReasonDialog
        open={Boolean(voidPaymentTarget)}
        onOpenChange={(open) => !open && setVoidPaymentTarget(null)}
        title={t("pages.billing.invoices.voidPaymentTitle")}
        description={
          voidPaymentTarget
            ? t("pages.billing.invoices.voidPaymentDesc", {
                amount: formatCurrency(voidPaymentTarget.amount),
                method: paymentMethodLabel(voidPaymentTarget.paymentMethod, t),
                date: formatDate(voidPaymentTarget.paidAt),
              })
            : undefined
        }
        reasonLabel={t("pages.billing.invoices.voidReasonLabel")}
        placeholder={t("pages.billing.invoices.voidPaymentPlaceholder")}
        confirmLabel={t("pages.billing.invoices.voidPaymentConfirm")}
        loading={voidPayment.isPending}
        onConfirm={confirmVoidPayment}
      />

      <RefundDialog
        open={Boolean(refundTarget)}
        onOpenChange={(open) => !open && setRefundTarget(null)}
        paymentLabel={
          refundTarget
            ? t("pages.billing.invoices.paymentVia", {
                amount: formatCurrency(refundTarget.amount),
                method: paymentMethodLabel(refundTarget.paymentMethod, t),
              })
            : ""
        }
        maxAmount={
          refundTarget ? refundTarget.amount - refundTarget.refundedAmount : 0
        }
        loading={refundPayment.isPending}
        onConfirm={confirmRefund}
      />
    </>
  );
}

function Row({ label, value }: { label: string; value: React.ReactNode }) {
  return (
    <div className="flex items-start justify-between gap-4">
      <span className="text-muted-foreground">{label}</span>
      <span className="max-w-[65%] text-right font-medium">{value}</span>
    </div>
  );
}
