"use client";

import { AlertTriangle, ClipboardCheck, Eye, ShieldCheck } from "lucide-react";
import Link from "next/link";
import * as React from "react";

import { FindingSeverityChip, ModalityChip } from "@/components/imaging/imaging-badges";
import { Breadcrumbs } from "@/components/layout/breadcrumbs";
import { DataTable, type Column } from "@/components/shared/data-table";
import { ErrorState } from "@/components/shared/error-state";
import { PageHeader } from "@/components/shared/page-header";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { routes } from "@/config/routes";
import { useI18n } from "@/i18n";
import { getApiErrorMessage } from "@/lib/api/errors";
import { hasCapability } from "@/lib/auth/permissions";
import { useAcknowledgeCriticalFinding, useCriticalImagingFindings } from "@/lib/hooks/use-imaging";
import { toastError, toastSaved } from "@/lib/utils/toast";
import { useAuthStore } from "@/store/auth-store";
import { type CriticalFindingSummary } from "@/types/imaging";

export default function ImagingCriticalFindingsPage() {
  const { t } = useI18n();
  const findingsQuery = useCriticalImagingFindings();
  const ack = useAcknowledgeCriticalFinding();
  const userRole = useAuthStore((state) => state.user?.role);
  const canManage = hasCapability(userRole, "RADIOLOGY_MANAGE");
  const findings = findingsQuery.data ?? [];
  const unacknowledged = findings.filter((finding) => !finding.acknowledged);
  const acknowledged = findings.filter((finding) => finding.acknowledged);

  async function acknowledge(row: CriticalFindingSummary) {
    try {
      await ack.mutateAsync({
        id: row.findingId,
        payload: { notes: t("pages.imaging.critical.acknowledgeNote") },
      });
      toastSaved(t("pages.imaging.critical.toastAcknowledged", { order: row.orderNumber }));
    } catch (error) {
      toastError(t("pages.imaging.critical.toastAcknowledgeFailed"), getApiErrorMessage(error));
    }
  }

  if (findingsQuery.isError) {
    return (
      <ErrorState
        description={t("pages.imaging.critical.loadError")}
        onRetry={() => findingsQuery.refetch()}
      />
    );
  }

  return (
    <>
      <Breadcrumbs
        items={[
          { label: t("common.home"), href: routes.dashboard },
          { label: t("pages.imaging.title"), href: routes.imaging.list },
          { label: t("pages.imaging.critical.breadcrumb") },
        ]}
      />
      <PageHeader
        title={t("pages.imaging.critical.title")}
        description={t("pages.imaging.critical.description")}
      />
      <Card>
        <CardHeader className="pb-3">
          <CardTitle className="flex items-center gap-2">
            <AlertTriangle className="h-4 w-4 text-destructive" />
            {t("pages.imaging.critical.awaitingTitle")}
          </CardTitle>
          <CardDescription>{t("pages.imaging.critical.awaitingDescription")}</CardDescription>
        </CardHeader>
        <CardContent>
          <CriticalTable
            rows={unacknowledged}
            isLoading={findingsQuery.isLoading}
            canManage={canManage}
            onAcknowledge={acknowledge}
          />
        </CardContent>
      </Card>
      <Card>
        <CardHeader className="pb-3">
          <CardTitle className="flex items-center gap-2">
            <ClipboardCheck className="h-4 w-4 text-success" />
            {t("pages.imaging.critical.documentedTitle")}
          </CardTitle>
          <CardDescription>{t("pages.imaging.critical.documentedDescription")}</CardDescription>
        </CardHeader>
        <CardContent>
          <CriticalTable
            rows={acknowledged}
            isLoading={findingsQuery.isLoading}
            canManage={false}
            onAcknowledge={acknowledge}
            documented
          />
        </CardContent>
      </Card>
    </>
  );
}

function CriticalTable({
  rows,
  isLoading,
  canManage,
  documented,
  onAcknowledge,
}: {
  rows: CriticalFindingSummary[];
  isLoading?: boolean;
  canManage: boolean;
  documented?: boolean;
  onAcknowledge: (row: CriticalFindingSummary) => void;
}) {
  const { t, formatDate } = useI18n();
  const columns = React.useMemo<Column<CriticalFindingSummary>[]>(
    () => [
      {
        key: "patient",
        header: t("common.patient"),
        cell: (row) => (
          <Link href={routes.imaging.orderDetail(row.orderId)} className="flex flex-col hover:underline">
            <span className="text-sm font-semibold">{row.patientName}</span>
            <span className="text-xs text-muted-foreground">MRN {row.patientMrn}</span>
          </Link>
        ),
      },
      {
        key: "finding",
        header: t("pages.imaging.critical.finding"),
        cell: (row) => (
          <div className="flex flex-col gap-1">
            <span className="text-sm font-semibold">{row.finding}</span>
            <span className="text-[11px] text-muted-foreground">
              {row.bodyPart} · {t("pages.imaging.critical.notified")} {row.notifiedTo}
            </span>
            <FindingSeverityChip severity={row.severity} />
          </div>
        ),
      },
      {
        key: "modality",
        header: t("common.modality"),
        width: "150px",
        cell: (row) => <ModalityChip modality={row.modalityCode} />,
      },
      {
        key: "provider",
        header: t("common.provider"),
        responsive: "md",
        cell: (row) => row.orderingProviderName,
      },
      {
        key: "time",
        header: t("pages.imaging.critical.communicated"),
        responsive: "lg",
        cell: (row) => (
          <span className="text-xs" title={formatDate(row.communicatedAt, { dateStyle: "medium", timeStyle: "short" })}>
            {formatDate(row.communicatedAt, { dateStyle: "medium", timeStyle: "short" })}
          </span>
        ),
      },
      {
        key: "status",
        header: t("common.review"),
        cell: (row) =>
          row.acknowledged ? (
            <span className="inline-flex items-center gap-1 rounded-full border border-success/30 bg-success/10 px-2 py-1 text-xs text-success">
              <ShieldCheck className="h-3 w-3" />
              {t("pages.imaging.critical.documented")}
            </span>
          ) : (
            <span className="inline-flex items-center gap-1 rounded-full border border-destructive/60 bg-destructive/10 px-2 py-1 text-xs font-semibold uppercase tracking-wide text-destructive ring-2 ring-destructive/20">
              <AlertTriangle className="h-3 w-3" />
              {t("pages.imaging.critical.callRequired")}
            </span>
          ),
      },
      {
        key: "actions",
        header: "",
        className: "text-right",
        cell: (row) => (
          <div className="flex justify-end gap-1">
            <Button variant="outline" size="sm" asChild>
              <Link href={routes.imaging.orderDetail(row.orderId)}>
                <Eye className="h-4 w-4" />
                {t("common.open")}
              </Link>
            </Button>
            {!documented && canManage ? (
              <Button size="sm" onClick={() => onAcknowledge(row)}>
                {t("pages.imaging.critical.acknowledge")}
              </Button>
            ) : null}
          </div>
        ),
      },
    ],
    [canManage, documented, formatDate, onAcknowledge, t],
  );
  return (
    <DataTable
      columns={columns}
      rows={rows}
      rowKey={(row) => row.findingId}
      density="compact"
      stickyHeader
      isLoading={isLoading}
      emptyTitle={
        documented
          ? t("pages.imaging.critical.emptyDocumentedTitle")
          : t("pages.imaging.critical.emptyOpenTitle")
      }
      emptyDescription={t("pages.imaging.critical.emptyDescription")}
    />
  );
}
