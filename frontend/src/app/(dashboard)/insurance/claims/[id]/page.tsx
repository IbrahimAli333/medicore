"use client";

import {
  ArrowLeft,
  CheckCircle2,
  MinusCircle,
  Send,
  XCircle,
} from "lucide-react";
import Link from "next/link";
import { useParams } from "next/navigation";
import { useState } from "react";

import { StatCard } from "@/components/dashboard/stat-card";
import { AdjudicationDialog } from "@/components/insurance/adjudication-dialog";
import { ClaimBreakdown } from "@/components/insurance/claim-breakdown";
import { ClaimStatusBadge } from "@/components/insurance/claim-status-badge";
import { Breadcrumbs } from "@/components/layout/breadcrumbs";
import { ConfirmDialog } from "@/components/shared/confirm-dialog";
import { ErrorState } from "@/components/shared/error-state";
import { PageHeader } from "@/components/shared/page-header";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import { routes } from "@/config/routes";
import { useI18n } from "@/i18n";
import { enumLabel } from "@/i18n/enum-labels";
import { getApiErrorMessage } from "@/lib/api/errors";
import { hasCapability } from "@/lib/auth/permissions";
import {
  useInsuranceAuditEvents,
  useInsuranceClaim,
  useSubmitInsuranceClaim,
  useUpdateInsuranceClaimStatus,
} from "@/lib/hooks/use-insurance";
import { formatCurrency, formatDate, formatDateTime } from "@/lib/utils/format";
import { toastError, toastSaved } from "@/lib/utils/toast";
import { useAuthStore } from "@/store/auth-store";
import {
  type Claim,
  type ClaimStatus,
  type ClaimStatusPayload,
} from "@/types/insurance";

export default function InsuranceClaimDetailPage() {
  const { t } = useI18n();
  const params = useParams<{ id: string }>();
  const userRole = useAuthStore((s) => s.user?.role);
  const canSubmitClaims = hasCapability(userRole, "CLAIM_SUBMIT");
  const claimQuery = useInsuranceClaim(params.id);
  const auditQuery = useInsuranceAuditEvents({
    page: 1,
    pageSize: 20,
    claimId: params.id,
  });
  const submitClaim = useSubmitInsuranceClaim();
  const updateStatus = useUpdateInsuranceClaimStatus();
  const claim = claimQuery.data;

  const [submitOpen, setSubmitOpen] = useState(false);
  const [adjudication, setAdjudication] = useState<ClaimStatus | null>(null);

  async function confirmSubmit() {
    if (!claim) return;
    try {
      await submitClaim.mutateAsync(claim.id);
      toastSaved(t("pages.insurance.claims.toastSubmitted", { number: claim.claimNumber }));
      setSubmitOpen(false);
    } catch (error) {
      toastError(t("pages.insurance.claims.toastSubmitFailed"), getApiErrorMessage(error));
    }
  }

  async function confirmAdjudication(payload: ClaimStatusPayload) {
    if (!claim) return;
    try {
      await updateStatus.mutateAsync({ id: claim.id, payload });
      const verbs: Record<string, string> = {
        approved: t("pages.insurance.status.approved"),
        partially_approved: t("pages.insurance.status.partiallyApproved"),
        denied: t("pages.insurance.status.denied"),
      };
      toastSaved(`${verbs[payload.status] ?? t("pages.insurance.claims.toastUpdated")} ${claim.claimNumber}`);
      setAdjudication(null);
    } catch (error) {
      toastError(t("pages.insurance.claims.toastUpdateFailed"), getApiErrorMessage(error));
    }
  }

  if (claimQuery.isLoading) {
    return (
      <div className="space-y-4">
        <Skeleton className="h-24" />
        <Skeleton className="h-32" />
        <Skeleton className="h-80" />
      </div>
    );
  }

  if (claimQuery.isError || !claim) {
    return (
      <ErrorState
        description={getApiErrorMessage(claimQuery.error)}
        onRetry={() => claimQuery.refetch()}
      />
    );
  }

  return (
    <>
      <Breadcrumbs
        items={[
          { label: t("common.home"), href: routes.dashboard },
          { label: t("pages.insurance.title"), href: routes.insurance.list },
          { label: t("common.claims"), href: routes.insurance.claims },
          { label: claim.claimNumber },
        ]}
      />
      <PageHeader
        title={claim.claimNumber}
        description={`${claim.patientName} · ${claim.providerName}`}
        actions={
          <>
            <ClaimStatusBadge status={claim.status} />
            <Button variant="outline" size="sm" asChild>
              <Link href={routes.insurance.claims}>
                <ArrowLeft className="h-4 w-4" /> {t("common.back")}
              </Link>
            </Button>
            {canSubmitClaims ? (
              <ClaimActions
                claim={claim}
                onSubmit={() => setSubmitOpen(true)}
                onAdjudicate={setAdjudication}
              />
            ) : null}
          </>
        }
      />

      <section className="grid grid-cols-2 gap-3 sm:grid-cols-4">
        <StatCard label={t("pages.insurance.billed")} value={formatCurrency(claim.billedAmount)} />
        <StatCard label={t("pages.insurance.claims.allowed")} value={formatCurrency(claim.allowedAmount)} />
        <StatCard label={t("pages.insurance.payerPaid")} value={formatCurrency(claim.payerPaidAmount)} />
        <StatCard
          label={t("pages.insurance.claims.patientOwes")}
          value={formatCurrency(claim.patientResponsibilityAmount)}
        />
      </section>

      <Card>
        <CardHeader className="pb-2">
          <CardTitle>{t("pages.insurance.claims.postingBreakdown")}</CardTitle>
        </CardHeader>
        <CardContent>
          <ClaimBreakdown claim={claim} />
          {claim.denialReason ? (
            <p className="mt-3 rounded-md border border-destructive/40 bg-destructive/10 p-2 text-xs text-destructive">
              <strong>{t("pages.insurance.claims.denialReason")}</strong> {claim.denialReason}
            </p>
          ) : null}
        </CardContent>
      </Card>

      <div className="grid grid-cols-1 gap-4 lg:grid-cols-3">
        <Card>
          <CardHeader className="pb-3">
            <CardTitle>{t("pages.insurance.claims.claimContext")}</CardTitle>
          </CardHeader>
          <CardContent className="space-y-2 text-sm">
            <Row label={t("common.patient")} value={`${claim.patientName} · ${t("common.mrn")} ${claim.patientMrn}`} />
            <Row label={t("pages.insurance.payer")} value={claim.providerName} />
            <Row label={t("pages.insurance.payerId")} value={claim.payerId ?? "—"} mono />
            <Row label={t("pages.insurance.serviceDate")} value={formatDate(claim.serviceDate)} />
            <Row label={t("pages.insurance.claims.diagnosis")} value={claim.diagnosisCode ?? "—"} mono />
            <Row label={t("pages.insurance.claims.procedure")} value={claim.procedureCode ?? "—"} mono />
            <Row
              label={t("pages.insurance.claims.appointment")}
              value={
                claim.appointmentId && claim.appointmentReference ? (
                  <Link
                    href={routes.appointments.detail(claim.appointmentId)}
                    className="font-mono text-xs hover:underline"
                  >
                    {claim.appointmentReference}
                  </Link>
                ) : (
                  "—"
                )
              }
            />
            <Row
              label={t("pages.insurance.claims.visit")}
              value={
                claim.visitId && claim.visitReference ? (
                  <Link
                    href={routes.visits.detail(claim.visitId)}
                    className="font-mono text-xs hover:underline"
                  >
                    {claim.visitReference}
                  </Link>
                ) : (
                  "—"
                )
              }
            />
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="pb-3">
            <CardTitle>{t("pages.insurance.patientResponsibility")}</CardTitle>
          </CardHeader>
          <CardContent className="space-y-2 text-sm">
            <Row label={t("pages.insurance.claims.deductible")} value={formatCurrency(claim.deductibleAmount)} />
            <Row label={t("pages.insurance.claims.copay")} value={formatCurrency(claim.copayAmount)} />
            <Row label={t("pages.insurance.claims.coinsurance")} value={formatCurrency(claim.coinsuranceAmount)} />
            <div className="my-1 border-t border-border/60" />
            <Row
              label={t("pages.insurance.claims.total")}
              value={
                <span className="font-semibold text-foreground">
                  {formatCurrency(claim.patientResponsibilityAmount)}
                </span>
              }
            />
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="pb-3">
            <CardTitle>{t("pages.insurance.claims.authTimeline")}</CardTitle>
          </CardHeader>
          <CardContent className="space-y-2 text-sm">
            <Row label={t("pages.insurance.claims.authNumber")} value={claim.authorizationNumber ?? "—"} mono />
            <Row label={t("pages.insurance.status.submitted")} value={formatDateTime(claim.submittedAt)} />
            <Row label={t("pages.insurance.claims.adjudicated")} value={formatDateTime(claim.adjudicatedAt)} />
            <Row label={t("pages.insurance.claims.notes")} value={claim.notes ?? "—"} />
          </CardContent>
        </Card>
      </div>

      <Card>
        <CardHeader className="pb-3">
          <CardTitle>{t("pages.insurance.claims.auditLog")}</CardTitle>
        </CardHeader>
        <CardContent className="space-y-2">
          {auditQuery.isLoading ? (
            <Skeleton className="h-24" />
          ) : auditQuery.isError ? (
            <ErrorState
              description={getApiErrorMessage(auditQuery.error)}
              onRetry={() => auditQuery.refetch()}
            />
          ) : auditQuery.data?.data.length ? (
            auditQuery.data.data.map((event) => (
              <div
                key={event.id}
                className="flex items-start justify-between gap-3 rounded-md border border-border bg-surface-elevated p-3 text-sm"
              >
                <div className="min-w-0">
                  <p className="font-medium">{enumLabel(t, "audit.action", event.action)}</p>
                  <p className="mt-0.5 text-xs text-muted-foreground">
                    {enumLabel(t, "audit.entity", event.entityType)} · {event.actorName ?? t("common.unknown")}
                  </p>
                </div>
                <span className="shrink-0 text-xs text-muted-foreground tabular-nums">
                  {formatDateTime(event.createdAt)}
                </span>
              </div>
            ))
          ) : (
            <p className="rounded-md border border-dashed border-border py-8 text-center text-sm text-muted-foreground">
              {t("pages.insurance.claims.noAuditEvents")}
            </p>
          )}
        </CardContent>
      </Card>

      {/* ── submit confirm ────────────────────────────────────── */}
      <ConfirmDialog
        open={submitOpen}
        onOpenChange={setSubmitOpen}
        title={t("pages.insurance.claims.submitConfirmTitle", {
          claim: claim.claimNumber,
          payer: claim.providerName,
        })}
        description={t("pages.insurance.claims.submitConfirmDescDetail")}
        confirmLabel={t("pages.insurance.claims.submitToPayer")}
        loading={submitClaim.isPending}
        onConfirm={confirmSubmit}
      />

      {/* ── adjudication ──────────────────────────────────────── */}
      <AdjudicationDialog
        open={Boolean(adjudication)}
        onOpenChange={(open) => !open && setAdjudication(null)}
        claim={claim}
        nextStatus={adjudication}
        loading={updateStatus.isPending}
        onConfirm={confirmAdjudication}
      />
    </>
  );
}

function ClaimActions({
  claim,
  onSubmit,
  onAdjudicate,
}: {
  claim: Claim;
  onSubmit: () => void;
  onAdjudicate: (next: ClaimStatus) => void;
}) {
  const { t } = useI18n();
  if (claim.status === "pending") {
    return (
      <Button size="sm" onClick={onSubmit}>
        <Send className="h-4 w-4" /> {t("pages.insurance.claims.submit")}
      </Button>
    );
  }
  if (claim.status === "submitted") {
    return (
      <>
        <Button
          size="sm"
          variant="outline"
          onClick={() => onAdjudicate("partially_approved")}
        >
          <MinusCircle className="h-4 w-4" /> {t("pages.insurance.status.partial")}
        </Button>
        <Button size="sm" onClick={() => onAdjudicate("approved")}>
          <CheckCircle2 className="h-4 w-4" /> {t("pages.insurance.claims.approve")}
        </Button>
        <Button
          size="sm"
          variant="outline"
          className="text-destructive hover:text-destructive"
          onClick={() => onAdjudicate("denied")}
        >
          <XCircle className="h-4 w-4" /> {t("pages.insurance.claims.deny")}
        </Button>
      </>
    );
  }
  return null;
}

function Row({
  label,
  value,
  mono,
}: {
  label: string;
  value: React.ReactNode;
  mono?: boolean;
}) {
  return (
    <div className="flex items-baseline justify-between gap-3 border-b border-border/40 pb-1.5 last:border-b-0 last:pb-0">
      <span className="text-xs uppercase tracking-wider text-muted-foreground">
        {label}
      </span>
      <span
        className={
          mono
            ? "max-w-[60%] truncate text-right font-mono text-xs"
            : "max-w-[60%] text-right text-sm"
        }
      >
        {value}
      </span>
    </div>
  );
}
