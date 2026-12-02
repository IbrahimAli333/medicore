"use client";

import { ArrowLeft, BadgeDollarSign, FileText, ShieldCheck, Stethoscope } from "lucide-react";
import Link from "next/link";
import * as React from "react";

import { Breadcrumbs } from "@/components/layout/breadcrumbs";
import { type Column, DataTable } from "@/components/shared/data-table";
import { FilterBar, type FilterDef } from "@/components/shared/filter-bar";
import { PageHeader } from "@/components/shared/page-header";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { routes } from "@/config/routes";
import { useI18n, type TranslationKey } from "@/i18n";
import { getApiErrorMessage } from "@/lib/api/errors";
import { useDebounce } from "@/lib/hooks/use-debounce";
import { useReceptionSearch } from "@/lib/hooks/use-reception-search";
import { useUrlState } from "@/lib/hooks/use-url-state";
import { formatCurrency, formatDate, formatDateTime } from "@/lib/utils/format";
import { sexLabelKey } from "@/lib/utils/patient";
import { CLAIM_STATUS_LABEL_KEY, POLICY_STATUS_LABEL_KEY } from "@/components/insurance/claim-status-badge";
import { type ClaimStatus, type PolicyStatus } from "@/types/insurance";
import { type ReceptionInsuranceSummary, type ReceptionSearchRow } from "@/types/reception-search";

type Translator = (key: TranslationKey, values?: Record<string, string | number>) => string;

const DEFAULT_FILTERS = {
  q: "",
  careSetting: "all",
  visitStatus: "all",
  admissionStatus: "all",
  invoiceStatus: "all",
  balance: "all",
  insured: "all",
  from: "",
  to: "",
};

const CARE_SETTING_VALUES = ["ambulator", "stasionar", "emergency", "icu", "ward"] as const;

const VISIT_STATUS_VALUES = [
  "scheduled",
  "checked_in",
  "triaged",
  "with_provider",
  "ready_for_discharge",
  "completed",
  "left_without_being_seen",
  "cancelled",
] as const;

const ADMISSION_STATUS_VALUES = ["pending", "admitted", "transferred", "discharged", "deceased"] as const;

const INVOICE_STATUS_VALUES = ["draft", "issued", "partially_paid", "paid", "voided", "refunded"] as const;

const CARE_SETTING_LABEL_KEYS = new Set([
  "ambulator",
  "stasionar",
  "emergency",
  "operating_room",
  "icu",
  "ward",
  "pharmacy",
  "laboratory",
  "radiology",
  "dentistry",
  "traumatology",
  "cardiology",
  "billing",
  "administration",
]);

const VISIT_TYPE_LABEL_KEYS = new Set(["outpatient", "inpatient", "emergency", "telehealth"]);

const STATUS_LABEL_KEYS: Record<string, TranslationKey> = {
  scheduled: "visits.status.scheduled",
  checked_in: "visits.status.checked_in",
  triaged: "visits.status.triaged",
  with_provider: "visits.status.with_provider",
  ready_for_discharge: "visits.status.ready_for_discharge",
  completed: "visits.status.completed",
  left_without_being_seen: "visits.status.left_without_being_seen",
  pending: "inpatient.admissionStatus.pending",
  admitted: "inpatient.admissionStatus.admitted",
  transferred: "inpatient.admissionStatus.transferred",
  discharged: "inpatient.admissionStatus.discharged",
  deceased: "inpatient.admissionStatus.deceased",
  draft: "common.draft",
  issued: "common.issued",
  partially_paid: "common.partiallyPaid",
  paid: "common.paid",
  voided: "common.voided",
  refunded: "common.refunded",
  cancelled: "visits.status.cancelled",
  active: "common.active",
  inactive: "common.inactive",
  merged: "common.merged",
  unknown: "common.unknown",
};

function statusLabel(t: Translator, value: string) {
  const key = STATUS_LABEL_KEYS[value];
  return key ? t(key) : humanize(value);
}

// Claim and policy codes overlap with visit/admission ones ("pending",
// "active"), so they get their own insurance wording.
function insuranceStatusLabel(t: Translator, insurance: ReceptionInsuranceSummary) {
  if (insurance.claimStatus) {
    const key = CLAIM_STATUS_LABEL_KEY[insurance.claimStatus as ClaimStatus];
    return key ? t(key) : humanize(insurance.claimStatus);
  }
  const policyStatus = insurance.policyStatus ?? "active";
  const key = POLICY_STATUS_LABEL_KEY[policyStatus as PolicyStatus];
  return key ? t(key) : humanize(policyStatus);
}

function tagLabel(t: Translator, value: string) {
  if (CARE_SETTING_LABEL_KEYS.has(value)) return t(`careSetting.${value}` as TranslationKey);
  if (VISIT_TYPE_LABEL_KEYS.has(value)) return t(`visit.type.${value}` as TranslationKey);
  return humanize(value);
}

function buildFilters(t: Translator): FilterDef[] {
  return [
    {
      id: "careSetting",
      label: t("pages.inventory.careSetting"),
      options: CARE_SETTING_VALUES.map((value) => ({
        value,
        label: t(`careSetting.${value}` as TranslationKey),
      })),
      width: "w-[150px]",
    },
    {
      id: "visitStatus",
      label: t("pages.receptionSearch.visitStatus"),
      options: VISIT_STATUS_VALUES.map((value) => ({
        value,
        label: t(`visits.status.${value}` as TranslationKey),
      })),
      width: "w-[170px]",
    },
    {
      id: "admissionStatus",
      label: t("pages.receptionSearch.admissionStatus"),
      options: ADMISSION_STATUS_VALUES.map((value) => ({
        value,
        label: t(`inpatient.admissionStatus.${value}` as TranslationKey),
      })),
      width: "w-[180px]",
    },
    {
      id: "invoiceStatus",
      label: t("pages.receptionSearch.invoiceStatus"),
      options: INVOICE_STATUS_VALUES.map((value) => ({
        value,
        label: statusLabel(t, value),
      })),
      width: "w-[170px]",
    },
    {
      id: "balance",
      label: t("common.balance"),
      options: [
        { value: "open", label: t("pages.receptionSearch.openBalance") },
        { value: "closed", label: t("pages.receptionSearch.noBalance") },
      ],
      width: "w-[150px]",
    },
    {
      id: "insured",
      label: t("patientRegistration.step.insuranceDesc"),
      options: [
        { value: "yes", label: t("common.insured") },
        { value: "no", label: t("pages.receptionSearch.selfPayNone") },
      ],
      width: "w-[160px]",
    },
  ];
}

export default function ReceptionSearchPage() {
  const { t } = useI18n();
  const [filters, setFilters, resetFilters] = useUrlState(DEFAULT_FILTERS);
  const [page, setPage] = React.useState(1);
  const [pageSize, setPageSize] = React.useState(25);
  const debouncedSearch = useDebounce(filters.q, 250);

  React.useEffect(() => {
    setPage(1);
  }, [
    debouncedSearch,
    filters.careSetting,
    filters.visitStatus,
    filters.admissionStatus,
    filters.invoiceStatus,
    filters.balance,
    filters.insured,
    filters.from,
    filters.to,
    pageSize,
  ]);

  const params = React.useMemo(
    () => ({
      page,
      pageSize,
      search: debouncedSearch || undefined,
      dateFrom: filters.from || undefined,
      dateTo: filters.to || undefined,
      careSetting: valueOrUndefined(filters.careSetting),
      visitStatus: valueOrUndefined(filters.visitStatus),
      admissionStatus: valueOrUndefined(filters.admissionStatus),
      invoiceStatus: valueOrUndefined(filters.invoiceStatus),
      hasBalance: filters.balance === "open" ? true : filters.balance === "closed" ? false : undefined,
      insured: filters.insured === "yes" ? true : filters.insured === "no" ? false : undefined,
    }),
    [debouncedSearch, filters, page, pageSize],
  );

  const searchQuery = useReceptionSearch(params);
  const rows = searchQuery.data?.data ?? [];
  const showBilling = rows.some((row) => row.billingSummary);
  const showInsurance = rows.some((row) => row.insuranceSummary);
  const filterDefs = React.useMemo(() => buildFilters(t), [t]);
  const columns = React.useMemo(
    () => buildColumns({ showBilling, showInsurance, t }),
    [showBilling, showInsurance, t],
  );

  return (
    <>
      <Breadcrumbs
        items={[
          { label: t("common.home"), href: routes.dashboard },
          { label: t("pages.reception.title"), href: routes.reception },
          { label: t("pages.receptionSearch.globalSearch") },
        ]}
      />

      <PageHeader
        title={t("pages.receptionSearch.title")}
        description={t("pages.receptionSearch.description")}
        actions={
          <Button variant="outline" asChild>
            <Link href={routes.reception}>
              <ArrowLeft className="h-4 w-4" />
              {t("nav.reception")}
            </Link>
          </Button>
        }
      />

      <FilterBar
        search={filters.q}
        onSearchChange={(q) => setFilters({ q })}
        searchPlaceholder={t("pages.receptionSearch.searchPlaceholder")}
        filters={filterDefs}
        values={filters}
        onChange={(id, value) => setFilters({ [id]: value } as Partial<typeof filters>)}
        onReset={resetFilters}
        trailing={
          <div className="flex flex-wrap items-center gap-2">
            <Input
              type="date"
              value={filters.from}
              onChange={(event) => setFilters({ from: event.target.value })}
              className="h-9 w-[150px]"
              aria-label={t("pages.receptionSearch.dateFrom")}
            />
            <Input
              type="date"
              value={filters.to}
              onChange={(event) => setFilters({ to: event.target.value })}
              className="h-9 w-[150px]"
              aria-label={t("pages.receptionSearch.dateTo")}
            />
          </div>
        }
      />

      <DataTable
        columns={columns}
        rows={rows}
        rowKey={(row) => `${row.recordKind}:${row.recordId}`}
        isLoading={searchQuery.isLoading}
        error={searchQuery.isError ? { message: getApiErrorMessage(searchQuery.error), onRetry: () => searchQuery.refetch() } : null}
        emptyTitle={t("pages.receptionSearch.emptyTitle")}
        emptyDescription={t("pages.receptionSearch.emptyDescription")}
        page={searchQuery.data?.page ?? page}
        pageSize={searchQuery.data?.pageSize ?? pageSize}
        total={searchQuery.data?.total ?? 0}
        onPageChange={setPage}
        onPageSizeChange={setPageSize}
        density="compact"
        stickyHeader
      />
    </>
  );
}

function buildColumns({
  showBilling,
  showInsurance,
  t,
}: {
  showBilling: boolean;
  showInsurance: boolean;
  t: Translator;
}): Column<ReceptionSearchRow>[] {
  const columns: Column<ReceptionSearchRow>[] = [
    {
      key: "patient",
      header: t("common.patient"),
      cell: (row) => (
        <div className="min-w-[180px]">
          <Link href={routes.patients.chart(row.patientId, { returnTo: routes.receptionSearch })} className="font-medium text-primary hover:underline">
            {row.patientDisplayName}
          </Link>
          <div className="mt-0.5 text-xs text-muted-foreground">
            {t("common.mrn")} {row.patientMrn} · {row.patientGender ? t(sexLabelKey(row.patientGender)) : "—"} · {formatDate(row.patientDob)}
          </div>
        </div>
      ),
      sortAccessor: (row) => row.patientDisplayName,
    },
    {
      key: "record",
      header: t("pages.receptionSearch.targetRecord"),
      cell: (row) => (
        <div className="min-w-[170px]">
          <div className="flex items-center gap-2">
            <RecordKindBadge kind={row.recordKind} />
            <span className="font-mono text-xs">{row.recordNumber ?? row.recordId.slice(0, 8)}</span>
          </div>
          <RecordLinks row={row} />
        </div>
      ),
    },
    {
      key: "date",
      header: t("common.date"),
      cell: (row) => <span className="font-mono text-xs">{formatDateTime(row.entryDate, "d MMM yyyy, HH:mm")}</span>,
      sortAccessor: (row) => row.entryDate,
      responsive: "md",
    },
    {
      key: "department",
      header: t("pages.receptionSearch.departmentProvider"),
      cell: (row) => (
        <div className="min-w-[150px] text-sm">
          <div>{row.departmentName ?? t("pages.visits.unassigned")}</div>
          <div className="text-xs text-muted-foreground">{row.doctorName ?? t("pages.ed.noProvider")}</div>
        </div>
      ),
      responsive: "md",
    },
    {
      key: "status",
      header: t("common.status"),
      cell: (row) => (
        <div className="flex flex-col items-start gap-1">
          <Badge variant="secondary">{statusLabel(t, row.status ?? "unknown")}</Badge>
          {row.careSetting || row.visitType ? (
            <span className="text-[11px] text-muted-foreground">
              {[row.careSetting, row.visitType]
                .filter((value): value is string => Boolean(value))
                .map((value) => tagLabel(t, value))
                .join(" / ")}
            </span>
          ) : null}
        </div>
      ),
    },
  ];

  if (showBilling) {
    columns.push({
      key: "billing",
      header: t("pages.billing.title"),
      cell: (row) => {
        const billing = row.billingSummary;
        if (!billing) return <span className="text-muted-foreground">—</span>;
        return (
          <div className="min-w-[150px] text-sm">
            <div className="inline-flex items-center gap-1 font-medium">
              <BadgeDollarSign className="h-3.5 w-3.5" />
              {formatCurrency(billing.balanceAmount)}
            </div>
            <div className="text-xs text-muted-foreground">
              {billing.invoiceNumber ?? t("common.invoice")} · {statusLabel(t, billing.invoiceStatus ?? "unknown")}
            </div>
          </div>
        );
      },
      responsive: "lg",
    });
  }

  if (showInsurance) {
    columns.push({
      key: "insurance",
      header: t("common.insurance"),
      cell: (row) => {
        const insurance = row.insuranceSummary;
        if (!insurance) return <span className="text-muted-foreground">—</span>;
        return (
          <div className="min-w-[160px] text-sm">
            <div className="inline-flex items-center gap-1 font-medium">
              <ShieldCheck className="h-3.5 w-3.5" />
              {insurance.providerName ?? t("patientRegistration.step.insuranceDesc")}
            </div>
            <div className="text-xs text-muted-foreground">
              {insurance.claimNumber ?? insurance.policyNumber ?? t("pages.billing.noClaim")} · {insuranceStatusLabel(t, insurance)}
            </div>
          </div>
        );
      },
      responsive: "lg",
    });
  }

  return columns;
}

function RecordKindBadge({ kind }: { kind: ReceptionSearchRow["recordKind"] }) {
  const { t } = useI18n();
  const icon = kind === "patient" ? Stethoscope : kind === "invoice" ? BadgeDollarSign : FileText;
  const Icon = icon;
  return (
    <Badge variant={kind === "invoice" ? "warning" : "outline"} className="gap-1">
      <Icon className="h-3 w-3" />
      {kindLabel(t, kind)}
    </Badge>
  );
}

function RecordLinks({ row }: { row: ReceptionSearchRow }) {
  const { t } = useI18n();
  const links = [
    row.visitId ? { href: routes.visits.detail(row.visitId), label: t("patientChart.fields.visit") } : null,
    row.admissionId ? { href: routes.inpatient.admissionDetail(row.admissionId), label: t("pages.inpatient.admission") } : null,
    row.invoiceId ? { href: routes.billing.invoiceDetail(row.invoiceId), label: t("common.invoice") } : null,
  ].filter(Boolean) as Array<{ href: string; label: string }>;

  if (links.length === 0) return null;

  return (
    <div className="mt-1 flex flex-wrap gap-2 text-xs">
      {links.map((link) => (
        <Link key={link.href} href={link.href} className="text-primary hover:underline">
          {link.label}
        </Link>
      ))}
    </div>
  );
}

function kindLabel(t: Translator, kind: ReceptionSearchRow["recordKind"]) {
  if (kind === "inpatient_admission") return t("pages.inpatient.admission");
  if (kind === "patient") return t("common.patient");
  if (kind === "visit") return t("patientChart.fields.visit");
  if (kind === "invoice") return t("common.invoice");
  return humanize(kind);
}

function humanize(value: string) {
  return value
    .replaceAll("_", " ")
    .replace(/\b\w/g, (match) => match.toUpperCase());
}

function valueOrUndefined(value: string) {
  return value === "all" || value === "" ? undefined : value;
}
