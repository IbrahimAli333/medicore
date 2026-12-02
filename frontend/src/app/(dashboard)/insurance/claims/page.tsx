"use client";

import {
  CheckCircle2,
  Eye,
  FilePlus2,
  MinusCircle,
  Plus,
  Send,
  XCircle,
} from "lucide-react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useMemo, useState } from "react";

import { AdjudicationDialog } from "@/components/insurance/adjudication-dialog";
import { ClaimForm } from "@/components/insurance/claim-form";
import { ClaimStatusBadge } from "@/components/insurance/claim-status-badge";
import { Breadcrumbs } from "@/components/layout/breadcrumbs";
import { ActiveFilterChips } from "@/components/shared/active-filter-chips";
import { ConfirmDialog } from "@/components/shared/confirm-dialog";
import { DataTable, type Column } from "@/components/shared/data-table";
import { FilterBar } from "@/components/shared/filter-bar";
import { PageHeader } from "@/components/shared/page-header";
import { RowActions, type RowAction } from "@/components/shared/row-actions";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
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
import { getApiErrorMessage } from "@/lib/api/errors";
import { hasCapability } from "@/lib/auth/permissions";
import { useAppointments } from "@/lib/hooks/use-appointments";
import { useDebounce } from "@/lib/hooks/use-debounce";
import {
  useCreateInsuranceClaim,
  useInsuranceClaims,
  useInsurancePolicies,
  useInsuranceProviders,
  useSubmitInsuranceClaim,
  useUpdateInsuranceClaimStatus,
} from "@/lib/hooks/use-insurance";
import { useUrlState } from "@/lib/hooks/use-url-state";
import { useVisits } from "@/lib/hooks/use-visits";
import { formatCurrency, formatDate, formatDateTime } from "@/lib/utils/format";
import { toastError, toastSaved } from "@/lib/utils/toast";
import { useAuthStore } from "@/store/auth-store";
import {
  type Claim,
  type ClaimPayload,
  type ClaimStatus,
  type ClaimStatusPayload,
} from "@/types/insurance";

export default function ClaimsPage() {
  const { t } = useI18n();
  const router = useRouter();

  const STATUS_OPTIONS: Array<{ value: ClaimStatus; label: string }> = [
    { value: "pending", label: t("pages.insurance.status.pending") },
    { value: "submitted", label: t("pages.insurance.status.submitted") },
    { value: "approved", label: t("pages.insurance.status.approved") },
    { value: "partially_approved", label: t("pages.insurance.status.partiallyApproved") },
    { value: "denied", label: t("pages.insurance.status.denied") },
  ];

  const STATUS_LABEL: Record<string, string> = Object.fromEntries(
    STATUS_OPTIONS.map((o) => [o.value, o.label]),
  );

  const [filters, setFilters, resetFilters] = useUrlState({
    q: "",
    status: "all",
    providerId: "all",
    from: "",
    to: "",
  });
  const debouncedSearch = useDebounce(filters.q, 250);
  const [page, setPage] = useState(1);
  const [creating, setCreating] = useState(false);
  const userRole = useAuthStore((s) => s.user?.role);
  const canManage = hasCapability(userRole, "INSURANCE_MANAGE");
  const canSubmitClaims = hasCapability(userRole, "CLAIM_SUBMIT");
  const canViewAppointments = hasCapability(userRole, "APPOINTMENTS_VIEW");
  const canViewVisits = hasCapability(userRole, "VISITS_VIEW");

  const claimsQuery = useInsuranceClaims({
    page,
    pageSize: 25,
    search: debouncedSearch || undefined,
    status: filters.status === "all" ? undefined : (filters.status as ClaimStatus),
    providerId: filters.providerId === "all" ? undefined : filters.providerId,
  });
  const policiesQuery = useInsurancePolicies({ page: 1, pageSize: 200, status: "active" });
  const providersQuery = useInsuranceProviders({ page: 1, pageSize: 200, isActive: true });
  const appointmentsQuery = useAppointments(
    { page: 1, pageSize: 200 },
    { enabled: creating && canViewAppointments },
  );
  const visitsQuery = useVisits(
    { page: 1, pageSize: 200 },
    { enabled: creating && canViewVisits },
  );
  const createClaim = useCreateInsuranceClaim();
  const submitClaim = useSubmitInsuranceClaim();
  const updateStatus = useUpdateInsuranceClaimStatus();

  const [submitTarget, setSubmitTarget] = useState<Claim | null>(null);
  const [adjudication, setAdjudication] = useState<{
    claim: Claim;
    nextStatus: ClaimStatus;
  } | null>(null);

  // Client-side date-range filter — the API doesn't accept one yet, so we
  // narrow the page locally after it comes back.
  const filteredRows = useMemo(() => {
    const rows = claimsQuery.data?.data ?? [];
    if (!filters.from && !filters.to) return rows;
    const fromT = filters.from ? Date.parse(filters.from) : Number.NEGATIVE_INFINITY;
    const toT = filters.to
      ? Date.parse(filters.to) + 24 * 3600_000 - 1
      : Number.POSITIVE_INFINITY;
    return rows.filter((c) => {
      if (!c.serviceDate) return false;
      const t = Date.parse(c.serviceDate);
      return t >= fromT && t <= toT;
    });
  }, [claimsQuery.data, filters.from, filters.to]);

  const columns: Column<Claim>[] = [
    {
      key: "claim",
      header: t("common.claim"),
      cell: (claim) => (
        <Link href={routes.insurance.claimDetail(claim.id)} className="flex flex-col hover:underline">
          <span className="font-mono text-sm">{claim.claimNumber}</span>
          <span className="text-xs text-muted-foreground">
            {claim.serviceDate ? formatDate(claim.serviceDate) : t("pages.insurance.claims.noServiceDate")}
          </span>
        </Link>
      ),
      sortAccessor: (claim) => claim.claimNumber,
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
    {
      key: "payer",
      header: t("pages.insurance.payer"),
      cell: (claim) => (
        <div className="flex flex-col">
          <span>{claim.providerName}</span>
          <span className="text-xs text-muted-foreground">{claim.payerId ?? t("pages.insurance.noPayerId")}</span>
        </div>
      ),
      responsive: "md",
    },
    {
      key: "billed",
      header: t("pages.insurance.billed"),
      className: "text-right",
      cell: (claim) => (
        <span className="font-mono tabular-nums">{formatCurrency(claim.billedAmount)}</span>
      ),
    },
    {
      key: "paid",
      header: t("common.paid"),
      className: "text-right",
      cell: (claim) => (
        <span className="font-mono tabular-nums text-muted-foreground">
          {formatCurrency(claim.payerPaidAmount)}
        </span>
      ),
      responsive: "lg",
    },
    {
      key: "responsibility",
      header: t("common.patient"),
      className: "text-right",
      cell: (claim) => (
        <span className="font-mono tabular-nums text-muted-foreground">
          {formatCurrency(claim.patientResponsibilityAmount)}
        </span>
      ),
      responsive: "lg",
    },
    {
      key: "submitted",
      header: t("pages.insurance.status.submitted"),
      cell: (claim) => (
        <span className="text-xs text-muted-foreground">
          {claim.submittedAt ? formatDateTime(claim.submittedAt) : "—"}
        </span>
      ),
      responsive: "lg",
    },
    {
      key: "status",
      header: t("common.status"),
      cell: (claim) => <ClaimStatusBadge status={claim.status} />,
      width: "140px",
    },
    {
      key: "actions",
      header: "",
      width: "48px",
      className: "text-right",
      cell: (claim) =>
        canManage || canSubmitClaims ? (
          <ClaimRowMenu claim={claim} canSubmitClaims={canSubmitClaims} />
        ) : null,
    },
  ];

  function ClaimRowMenu({
    claim,
    canSubmitClaims,
  }: {
    claim: Claim;
    canSubmitClaims: boolean;
  }) {
    const actions: (RowAction | "separator")[] = [
      {
        id: "open",
        label: t("pages.insurance.claims.openClaim"),
        icon: Eye,
        shortcut: "↵",
        onSelect: () => router.push(routes.insurance.claimDetail(claim.id)),
      },
    ];

    if (canSubmitClaims && claim.status === "pending") {
      actions.push({
        id: "submit",
        label: t("pages.insurance.claims.submitToPayer"),
        icon: Send,
        onSelect: () => setSubmitTarget(claim),
      });
    }
    if (canSubmitClaims && claim.status === "submitted") {
      actions.push(
        {
          id: "approve",
          label: t("pages.insurance.claims.approveEllipsis"),
          icon: CheckCircle2,
          onSelect: () => setAdjudication({ claim, nextStatus: "approved" }),
        },
        {
          id: "partial",
          label: t("pages.insurance.claims.partiallyApproveEllipsis"),
          icon: MinusCircle,
          onSelect: () =>
            setAdjudication({ claim, nextStatus: "partially_approved" }),
        },
        {
          id: "deny",
          label: t("pages.insurance.claims.denyEllipsis"),
          icon: XCircle,
          destructive: true,
          onSelect: () => setAdjudication({ claim, nextStatus: "denied" }),
        },
      );
    }
    return <RowActions actions={actions} />;
  }

  async function create(payload: ClaimPayload) {
    try {
      const claim = await createClaim.mutateAsync(payload);
      toastSaved(t("pages.insurance.claims.toastCreated", { number: claim.claimNumber }));
      setCreating(false);
    } catch (error) {
      toastError(t("pages.insurance.claims.toastCreateFailed"), getApiErrorMessage(error));
    }
  }

  function lookupNotice(
    title: string,
    description: string,
  ) {
    return (
      <div
        role="alert"
        className="rounded-lg border border-warning/30 bg-warning/10 px-3 py-2 text-sm text-warning"
      >
        <p className="font-medium">{title}</p>
        <p className="mt-1 text-xs text-muted-foreground">{description}</p>
      </div>
    );
  }

  function renderClaimCreateBody() {
    const appointmentNotice = !canViewAppointments
      ? lookupNotice(
          t("pages.insurance.claims.appointmentLookupUnavailable"),
          t("pages.insurance.claims.appointmentLookupUnavailableDesc"),
        )
      : appointmentsQuery.isError
        ? lookupNotice(
            t("pages.insurance.claims.appointmentLookupFailed"),
            getApiErrorMessage(appointmentsQuery.error),
          )
        : null;
    const visitNotice = !canViewVisits
      ? lookupNotice(
          t("pages.insurance.claims.visitLookupUnavailable"),
          t("pages.insurance.claims.visitLookupUnavailableDesc"),
        )
      : visitsQuery.isError
        ? lookupNotice(
            t("pages.insurance.claims.visitLookupFailed"),
            getApiErrorMessage(visitsQuery.error),
          )
        : null;

    return (
      <div className="space-y-4">
        {appointmentNotice}
        {visitNotice}
        <ClaimForm
          policies={policiesQuery.data?.data ?? []}
          appointments={canViewAppointments ? appointmentsQuery.data?.data ?? [] : []}
          visits={canViewVisits ? visitsQuery.data?.data ?? [] : []}
          loading={createClaim.isPending}
          onCancel={() => setCreating(false)}
          onSubmit={create}
        />
      </div>
    );
  }

  async function confirmSubmit() {
    if (!submitTarget) return;
    try {
      await submitClaim.mutateAsync(submitTarget.id);
      toastSaved(t("pages.insurance.claims.toastSubmitted", { number: submitTarget.claimNumber }));
      setSubmitTarget(null);
    } catch (error) {
      toastError(t("pages.insurance.claims.toastSubmitFailed"), getApiErrorMessage(error));
    }
  }

  async function confirmAdjudication(payload: ClaimStatusPayload) {
    if (!adjudication) return;
    try {
      await updateStatus.mutateAsync({
        id: adjudication.claim.id,
        payload,
      });
      const verbs: Record<string, string> = {
        approved: t("pages.insurance.status.approved"),
        partially_approved: t("pages.insurance.status.partiallyApproved"),
        denied: t("pages.insurance.status.denied"),
      };
      toastSaved(
        `${verbs[adjudication.nextStatus] ?? t("pages.insurance.claims.toastUpdated")} ${adjudication.claim.claimNumber}`,
      );
      setAdjudication(null);
    } catch (error) {
      toastError(t("pages.insurance.claims.toastStatusFailed"), getApiErrorMessage(error));
    }
  }

  const chips = [
    filters.q
      ? {
          id: "q",
          label: t("common.search"),
          value: `"${filters.q}"`,
          onClear: () => setFilters({ q: "" }),
        }
      : null,
    filters.status !== "all"
      ? {
          id: "status",
          label: t("common.status"),
          value: STATUS_LABEL[filters.status] ?? filters.status,
          onClear: () => setFilters({ status: "all" }),
        }
      : null,
    filters.providerId !== "all"
      ? {
          id: "providerId",
          label: t("pages.insurance.payer"),
          value:
            providersQuery.data?.data.find((p) => p.id === filters.providerId)
              ?.name ?? filters.providerId,
          onClear: () => setFilters({ providerId: "all" }),
        }
      : null,
    filters.from || filters.to
      ? {
          id: "range",
          label: t("pages.insurance.serviceDate"),
          value: `${filters.from || "…"} → ${filters.to || "…"}`,
          onClear: () => setFilters({ from: "", to: "" }),
        }
      : null,
  ];

  return (
    <>
      <Breadcrumbs
        items={[
          { label: t("common.home"), href: routes.dashboard },
          { label: t("pages.insurance.title"), href: routes.insurance.list },
          { label: t("common.claims") },
        ]}
      />
      <PageHeader
        title={t("common.claims")}
        description={t("pages.insurance.claims.description")}
        actions={
          canManage ? (
            <Button onClick={() => setCreating(true)}>
              <Plus className="h-4 w-4" /> {t("pages.insurance.newClaim")}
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
        searchPlaceholder={t("pages.insurance.claims.searchPlaceholder")}
        values={{ status: filters.status, providerId: filters.providerId }}
        onChange={(id, value) => {
          setFilters({ [id]: value } as never);
          setPage(1);
        }}
        onReset={() => {
          resetFilters();
          setPage(1);
        }}
        filters={[
          {
            id: "status",
            label: t("common.status"),
            options: STATUS_OPTIONS,
          },
          {
            id: "providerId",
            label: t("pages.insurance.payer"),
            width: "w-[200px]",
            options:
              providersQuery.data?.data.map((p) => ({
                value: p.id,
                label: p.name,
              })) ?? [],
          },
        ]}
        trailing={
          <div className="flex items-center gap-1.5">
            <span className="text-[10px] uppercase tracking-widest text-muted-foreground">
              {t("pages.insurance.serviceDate")}
            </span>
            <Input
              type="date"
              aria-label={t("pages.insurance.claims.serviceDateFrom")}
              value={filters.from}
              onChange={(e) => {
                setFilters({ from: e.target.value });
                setPage(1);
              }}
              className="h-8 w-[140px]"
            />
            <span className="text-muted-foreground">–</span>
            <Input
              type="date"
              aria-label={t("pages.insurance.claims.serviceDateTo")}
              value={filters.to}
              min={filters.from || undefined}
              onChange={(e) => {
                setFilters({ to: e.target.value });
                setPage(1);
              }}
              className="h-8 w-[140px]"
            />
          </div>
        }
      />

      <ActiveFilterChips
        chips={chips}
        onClearAll={() => {
          resetFilters();
          setPage(1);
        }}
      />

      <DataTable
        columns={columns}
        rows={filteredRows}
        rowKey={(claim) => claim.id}
        stickyHeader
        isLoading={claimsQuery.isLoading}
        error={
          claimsQuery.isError
            ? { message: getApiErrorMessage(claimsQuery.error), onRetry: () => claimsQuery.refetch() }
            : null
        }
        emptyTitle={t("pages.insurance.claims.emptyTitle")}
        emptyDescription={
          chips.some(Boolean)
            ? t("pages.insurance.claims.emptyFiltered")
            : t("pages.insurance.claims.emptyNoData")
        }
        emptyAction={
          chips.some(Boolean) ? (
            <Button
              variant="outline"
              size="sm"
              onClick={() => {
                resetFilters();
                setPage(1);
              }}
            >
              {t("pages.insurance.claims.clearFilters")}
            </Button>
          ) : canManage ? (
            <Button size="sm" onClick={() => setCreating(true)}>
              <FilePlus2 className="h-4 w-4" /> {t("pages.insurance.claims.createFirst")}
            </Button>
          ) : null
        }
        page={claimsQuery.data?.page ?? page}
        pageSize={claimsQuery.data?.pageSize ?? 25}
        total={claimsQuery.data?.total ?? 0}
        onPageChange={setPage}
      />

      {/* ── create claim ─────────────────────────────────────── */}
      <Sheet open={creating} onOpenChange={setCreating}>
        <SheetContent>
          <SheetHeader>
            <SheetTitle>{t("pages.insurance.claims.createTitle")}</SheetTitle>
            <SheetDescription>
              {t("pages.insurance.claims.createDesc")}
            </SheetDescription>
          </SheetHeader>
          <SheetBody>
            {renderClaimCreateBody()}
          </SheetBody>
        </SheetContent>
      </Sheet>

      {/* ── submit confirm ───────────────────────────────────── */}
      <ConfirmDialog
        open={Boolean(submitTarget)}
        onOpenChange={(open) => !open && setSubmitTarget(null)}
        title={t("pages.insurance.claims.submitConfirmTitle", {
          claim: submitTarget?.claimNumber ?? t("pages.insurance.claims.claimFallback"),
          payer: submitTarget?.providerName ?? t("pages.insurance.claims.payerFallback"),
        })}
        description={t("pages.insurance.claims.submitConfirmDesc")}
        confirmLabel={t("pages.insurance.claims.submit")}
        loading={submitClaim.isPending}
        onConfirm={confirmSubmit}
      />

      {/* ── adjudication (approve / partial / deny) ─────────── */}
      <AdjudicationDialog
        open={Boolean(adjudication)}
        onOpenChange={(open) => !open && setAdjudication(null)}
        claim={adjudication?.claim ?? null}
        nextStatus={adjudication?.nextStatus ?? null}
        loading={updateStatus.isPending}
        onConfirm={confirmAdjudication}
      />
    </>
  );
}
