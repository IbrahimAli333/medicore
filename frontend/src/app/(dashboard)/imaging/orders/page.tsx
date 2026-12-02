"use client";

import { Ban, CalendarPlus, CheckCircle2, Eye, Play, UserCheck } from "lucide-react";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import * as React from "react";

import {
  FindingSeverityChip,
  ImagingOrderStatusBadge,
  ImagingPriorityBadge,
  ModalityChip,
  ReportStatusBadge,
} from "@/components/imaging/imaging-badges";
import { Breadcrumbs } from "@/components/layout/breadcrumbs";
import { ActiveFilterChips } from "@/components/shared/active-filter-chips";
import { ConfirmDialog } from "@/components/shared/confirm-dialog";
import { DataTable, type Column } from "@/components/shared/data-table";
import { FilterBar } from "@/components/shared/filter-bar";
import { PageHeader } from "@/components/shared/page-header";
import { RowActions, type RowAction } from "@/components/shared/row-actions";
import { routes } from "@/config/routes";
import { useI18n, type TranslationKey } from "@/i18n";
import { getApiErrorMessage } from "@/lib/api/errors";
import { useDebounce } from "@/lib/hooks/use-debounce";
import {
  useCancelImagingOrder,
  useCheckInImagingOrder,
  useCompleteImagingStudy,
  useImagingOrders,
  useStartImagingStudy,
} from "@/lib/hooks/use-imaging";
import { useUrlState } from "@/lib/hooks/use-url-state";
import { formatDateTime, formatRelative } from "@/lib/utils/format";
import { toastError, toastSaved } from "@/lib/utils/toast";
import {
  type ImagingModality,
  type ImagingOrder,
  type ImagingOrderStatus,
  type ImagingPriority,
} from "@/types/imaging";

const STATUS_KEYS: Record<ImagingOrderStatus, TranslationKey> = {
  ordered: "imaging.status.ordered",
  scheduled: "imaging.status.scheduled",
  checked_in: "imaging.status.checked_in",
  in_progress: "imaging.status.in_progress",
  completed: "imaging.status.completed",
  cancelled: "imaging.status.cancelled",
};
const PRIORITY_KEYS: Record<ImagingPriority, TranslationKey> = {
  stat: "imaging.priority.stat",
  urgent: "imaging.priority.urgent",
  routine: "imaging.priority.routine",
};
const MODALITY_KEYS: Record<ImagingModality, TranslationKey> = {
  XRAY: "pages.imaging.orders.modalityXray",
  CT: "pages.imaging.orders.modalityCt",
  MRI: "pages.imaging.orders.modalityMri",
  Ultrasound: "pages.imaging.orders.modalityUltrasound",
  Mammography: "pages.imaging.orders.modalityMammography",
  "Nuclear medicine": "pages.imaging.orders.modalityNuclearMedicine",
};
const PAGE_SIZE = 25;

export default function ImagingOrdersPage() {
  const { t } = useI18n();
  const router = useRouter();
  const searchParams = useSearchParams();
  const patientIdFromUrl = searchParams.get("patientId") ?? "";
  const [filters, setFilters, resetFilters] = useUrlState({
    q: "",
    status: "all",
    priority: "all",
    modality: "all",
    critical: "all",
    patientId: patientIdFromUrl,
  });
  const debouncedSearch = useDebounce(filters.q, 200);
  const [page, setPage] = React.useState(1);
  const [cancelTarget, setCancelTarget] = React.useState<ImagingOrder | null>(null);
  const ordersQuery = useImagingOrders({ page: 1, pageSize: 200 });
  const checkIn = useCheckInImagingOrder();
  const startStudy = useStartImagingStudy();
  const completeStudy = useCompleteImagingStudy();
  const cancelOrder = useCancelImagingOrder();
  const orders = React.useMemo(() => ordersQuery.data?.data ?? [], [ordersQuery.data?.data]);
  const statusOptions = Object.entries(STATUS_KEYS).map(([value, key]) => ({ value: value as ImagingOrderStatus, label: t(key) }));
  const priorityOptions = Object.entries(PRIORITY_KEYS).map(([value, key]) => ({ value: value as ImagingPriority, label: t(key) }));
  const modalityOptions = Object.entries(MODALITY_KEYS).map(([value, key]) => ({ value: value as ImagingModality, label: t(key) }));

  const filtered = React.useMemo(() => {
    const q = debouncedSearch.trim().toLowerCase();
    return orders.filter((order) => {
      if (filters.patientId && order.patientId !== filters.patientId) return false;
      const hay = `${order.orderNumber} ${order.patientName} ${order.patientMrn} ${order.modalityCode} ${order.studyDescription} ${order.bodyPart} ${order.orderingProviderName}`.toLowerCase();
      if (q && !hay.includes(q)) return false;
      if (filters.status !== "all" && order.status !== filters.status) return false;
      if (filters.priority !== "all" && order.priority !== filters.priority) return false;
      if (filters.modality !== "all" && order.modalityCode !== filters.modality) return false;
      if (filters.critical === "yes" && !order.hasCriticalFinding) return false;
      if (filters.critical === "open" && !order.criticalFindings.some((finding) => !finding.acknowledgedAt)) return false;
      return true;
    });
  }, [debouncedSearch, filters, orders]);

  const sorted = React.useMemo(
    () =>
      [...filtered].sort((a, b) => {
        const pa = priorityWeight(a.priority);
        const pb = priorityWeight(b.priority);
        if (pa !== pb) return pa - pb;
        return (a.scheduledStartAt ?? a.orderedAt).localeCompare(b.scheduledStartAt ?? b.orderedAt);
      }),
    [filtered],
  );

  const pagedOrders = React.useMemo(() => {
    const start = (page - 1) * PAGE_SIZE;
    return sorted.slice(start, start + PAGE_SIZE);
  }, [page, sorted]);

  React.useEffect(() => {
    setPage(1);
  }, [debouncedSearch, filters.status, filters.priority, filters.modality, filters.critical, filters.patientId]);

  const mutateOrder = React.useCallback(async (action: "check_in" | "start" | "complete", order: ImagingOrder) => {
    try {
      if (action === "check_in") await checkIn.mutateAsync(order.id);
      if (action === "start") await startStudy.mutateAsync(order.id);
      if (action === "complete") await completeStudy.mutateAsync(order.id);
      toastSaved(t("pages.imaging.orders.toastUpdated", { order: order.orderNumber }));
    } catch (error) {
      toastError(t("pages.imaging.orders.toastUpdateFailed"), getApiErrorMessage(error));
    }
  }, [checkIn, completeStudy, startStudy, t]);

  async function confirmCancel() {
    if (!cancelTarget) return;
    try {
      await cancelOrder.mutateAsync({ id: cancelTarget.id, reason: "Cancelled from imaging queue" });
      toastSaved(t("pages.imaging.orders.toastCancelled", { order: cancelTarget.orderNumber }));
      setCancelTarget(null);
    } catch (error) {
      toastError(t("pages.imaging.orders.toastCancelFailed"), getApiErrorMessage(error));
    }
  }

  const columns = React.useMemo<Column<ImagingOrder>[]>(
    () => [
      {
        key: "priority",
        header: t("common.priorityShort"),
        width: "80px",
        sortAccessor: (order) => priorityWeight(order.priority),
        cell: (order) => <ImagingPriorityBadge priority={order.priority} />,
      },
      {
        key: "order",
        header: t("common.order"),
        cell: (order) => (
          <Link href={routes.imaging.orderDetail(order.id)} className="flex flex-col hover:underline">
            <span className="font-mono text-sm">{order.orderNumber}</span>
            <span className="text-[11px] text-muted-foreground">{formatRelative(order.orderedAt)}</span>
          </Link>
        ),
      },
      {
        key: "patient",
        header: t("common.patient"),
        cell: (order) => (
          <Link href={routes.patients.chart(order.patientId, { tab: "imaging", returnTo: routes.imaging.orders })} className="flex flex-col hover:underline">
            <span className="font-medium">{order.patientName}</span>
            <span className="text-[11px] text-muted-foreground">MRN {order.patientMrn}</span>
          </Link>
        ),
      },
      {
        key: "study",
        header: t("pages.imaging.orders.study"),
        cell: (order) => (
          <div className="flex min-w-0 flex-col">
            <span className="truncate text-sm font-medium">{order.studyDescription}</span>
            <span className="text-[11px] text-muted-foreground">{order.bodyPart}</span>
          </div>
        ),
      },
      {
        key: "modality",
        header: t("common.modality"),
        responsive: "md",
        cell: (order) => <ModalityChip modality={order.modalityCode} />,
      },
      {
        key: "schedule",
        header: t("common.schedule"),
        responsive: "lg",
        cell: (order) => (
          <span className="text-xs">
            {order.scheduledStartAt ? formatDateTime(order.scheduledStartAt, "MMM d, h:mm a") : t("common.unscheduled")}
          </span>
        ),
      },
      {
        key: "status",
        header: t("common.status"),
        cell: (order) => (
          <div className="flex flex-col items-start gap-1">
            <ImagingOrderStatusBadge status={order.status} />
            {order.hasCriticalFinding ? <FindingSeverityChip severity="critical" /> : null}
          </div>
        ),
      },
      {
        key: "report",
        header: t("common.report"),
        responsive: "lg",
        cell: (order) => <ReportStatusBadge status={order.report?.status} />,
      },
      {
        key: "actions",
        header: "",
        width: "48px",
        className: "text-right",
        cell: (order) => {
          const actions: (RowAction | "separator")[] = [
            {
              id: "open",
              label: t("pages.imaging.orders.openOrder"),
              icon: Eye,
              onSelect: () => router.push(routes.imaging.orderDetail(order.id)),
            },
          ];
          if (order.status === "ordered") {
            actions.push({
              id: "schedule",
              label: t("common.schedule"),
              icon: CalendarPlus,
              onSelect: () => router.push(routes.imaging.orderDetail(order.id)),
            });
          }
          if (order.status === "scheduled") {
            actions.push({
              id: "check-in",
              label: t("pages.imaging.orders.checkIn"),
              icon: UserCheck,
              onSelect: () => mutateOrder("check_in", order),
            });
          }
          if (order.status === "checked_in") {
            actions.push({
              id: "start",
              label: t("pages.imaging.orders.startStudy"),
              icon: Play,
              onSelect: () => mutateOrder("start", order),
            });
          }
          if (order.status === "in_progress") {
            actions.push({
              id: "complete",
              label: t("pages.imaging.orders.completeStudy"),
              icon: CheckCircle2,
              onSelect: () => mutateOrder("complete", order),
            });
          }
          if (order.status !== "completed" && order.status !== "cancelled") {
            actions.push("separator", {
              id: "cancel",
              label: t("pages.imaging.orders.cancelOrder"),
              icon: Ban,
              destructive: true,
              onSelect: () => setCancelTarget(order),
            });
          }
          return <RowActions actions={actions} />;
        },
      },
    ],
    [mutateOrder, router, t],
  );

  const chips = [
    filters.q ? { id: "q", label: t("common.search"), value: `"${filters.q}"`, onClear: () => setFilters({ q: "" }) } : null,
    filters.status !== "all"
      ? { id: "status", label: t("common.status"), value: t(STATUS_KEYS[filters.status as ImagingOrderStatus]), onClear: () => setFilters({ status: "all" }) }
      : null,
    filters.priority !== "all"
      ? { id: "priority", label: t("common.priority"), value: t(PRIORITY_KEYS[filters.priority as ImagingPriority]), onClear: () => setFilters({ priority: "all" }) }
      : null,
    filters.modality !== "all"
      ? { id: "modality", label: t("common.modality"), value: t(MODALITY_KEYS[filters.modality as ImagingModality]), onClear: () => setFilters({ modality: "all" }) }
      : null,
    filters.critical !== "all"
      ? { id: "critical", label: t("common.critical"), value: filters.critical === "yes" ? t("pages.imaging.orders.hasCritical") : t("pages.imaging.orders.openCritical"), onClear: () => setFilters({ critical: "all" }) }
      : null,
  ].filter(Boolean);

  return (
    <>
      <Breadcrumbs
        items={[
          { label: t("common.home"), href: routes.dashboard },
          { label: t("pages.imaging.title"), href: routes.imaging.list },
          { label: t("nav.orders") },
        ]}
      />
      <PageHeader title={t("pages.imaging.orders.title")} description={t("pages.imaging.orders.description")} />

      <FilterBar
        sticky
        search={filters.q}
        onSearchChange={(value) => setFilters({ q: value })}
        searchPlaceholder={t("pages.imaging.orders.searchPlaceholder")}
        values={{
          status: filters.status,
          priority: filters.priority,
          modality: filters.modality,
          critical: filters.critical,
        }}
        onChange={(id, value) => setFilters({ [id]: value })}
        onReset={() => resetFilters()}
        filters={[
          { id: "status", label: t("common.status"), width: "w-[170px]", options: statusOptions },
          { id: "priority", label: t("common.priority"), width: "w-[140px]", options: priorityOptions },
          { id: "modality", label: t("common.modality"), width: "w-[190px]", options: modalityOptions },
          {
            id: "critical",
            label: t("common.critical"),
            width: "w-[150px]",
            options: [
              { value: "yes", label: t("pages.imaging.orders.hasCritical") },
              { value: "open", label: t("pages.imaging.orders.openCritical") },
            ],
          },
        ]}
      />
      <ActiveFilterChips chips={chips} onClearAll={() => resetFilters()} />
      <DataTable
        columns={columns}
        rows={pagedOrders}
        rowKey={(order) => order.id}
        density="compact"
        stickyHeader
        isLoading={ordersQuery.isLoading}
        error={ordersQuery.isError ? { message: getApiErrorMessage(ordersQuery.error), onRetry: () => ordersQuery.refetch() } : null}
        page={page}
        pageSize={PAGE_SIZE}
        total={sorted.length}
        onPageChange={setPage}
        emptyTitle={t("pages.imaging.orders.emptyTitle")}
        emptyDescription={t("pages.imaging.orders.emptyDescription")}
      />
      <ConfirmDialog
        open={Boolean(cancelTarget)}
        onOpenChange={(open) => !open && setCancelTarget(null)}
        title={t("pages.imaging.orders.cancelTitle")}
        description={cancelTarget ? t("pages.imaging.orders.cancelDescription", { order: cancelTarget.orderNumber }) : undefined}
        confirmLabel={t("pages.imaging.orders.cancelOrder")}
        destructive
        onConfirm={confirmCancel}
      />
    </>
  );
}

function priorityWeight(priority: ImagingPriority) {
  if (priority === "stat") return 0;
  if (priority === "urgent") return 1;
  return 2;
}
