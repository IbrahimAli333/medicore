"use client";

import {
  Ban,
  Eye,
  FlaskConical,
  PackagePlus,
  Plus,
  Send,
} from "lucide-react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useMemo, useState } from "react";

import {
  LabOrderStatusBadge,
  LabPriorityBadge,
  ResultFlagChip,
} from "@/components/laboratory/lab-badges";
import { Breadcrumbs } from "@/components/layout/breadcrumbs";
import { ActiveFilterChips } from "@/components/shared/active-filter-chips";
import { ConfirmDialog } from "@/components/shared/confirm-dialog";
import {
  type Column,
  DataTable,
} from "@/components/shared/data-table";
import { FilterBar } from "@/components/shared/filter-bar";
import { PageHeader } from "@/components/shared/page-header";
import {
  RowActions,
  type RowAction,
} from "@/components/shared/row-actions";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { routes } from "@/config/routes";
import { useI18n, type TranslationKey } from "@/i18n";
import { getApiErrorMessage } from "@/lib/api/errors";
import { LAB_LIST_MAX_LIMIT, LAB_WORKLIST_LIMIT } from "@/lib/api/laboratory";
import { useDebounce } from "@/lib/hooks/use-debounce";
import { useKeyboardShortcut } from "@/lib/hooks/use-keyboard-shortcut";
import {
  useCancelLabOrder,
  useCollectLabSpecimen,
  useLabCatalog,
  useLabOrders,
  useReceiveLabSpecimen,
} from "@/lib/hooks/use-laboratory";
import { useUrlState } from "@/lib/hooks/use-url-state";
import { formatRelative } from "@/lib/utils/format";
import { toastError, toastSaved } from "@/lib/utils/toast";
import {
  type LabOrder,
  type LabOrderStatus,
  type LabPriority,
} from "@/types/laboratory";

const STATUS_KEYS: Record<LabOrderStatus, TranslationKey> = {
  requested: "lab.status.requested",
  collected: "lab.status.collected",
  in_lab: "lab.status.in_lab",
  processing: "lab.status.processing",
  result_pending: "lab.status.result_pending",
  resulted: "lab.status.resulted",
  cancelled: "lab.status.cancelled",
};

const PRIORITY_KEYS: Record<LabPriority, TranslationKey> = {
  stat: "lab.priority.stat",
  urgent: "lab.priority.urgent",
  routine: "lab.priority.routine",
};

export default function LabOrdersQueuePage() {
  const { t } = useI18n();
  const router = useRouter();
  const [filters, setFilters, resetFilters] = useUrlState({
    q: "",
    status: "all",
    priority: "all",
    panel: "all",
    from: "",
    to: "",
    critical: "all", // "all" | "yes" | "ack"
  });
  const debouncedSearch = useDebounce(filters.q, 200);
  const [page, setPage] = useState(1);
  const [cancelTarget, setCancelTarget] = useState<LabOrder | null>(null);
  const ordersQuery = useLabOrders({ page: 1, pageSize: LAB_WORKLIST_LIMIT });
  const catalogQuery = useLabCatalog({ page: 1, pageSize: LAB_LIST_MAX_LIMIT, isActive: true });
  const collectSpecimen = useCollectLabSpecimen();
  const receiveSpecimen = useReceiveLabSpecimen();
  const cancelLabOrder = useCancelLabOrder();
  const orders = useMemo(
    () => ordersQuery.data?.data ?? [],
    [ordersQuery.data?.data],
  );
  const statusOptions = Object.entries(STATUS_KEYS).map(([value, key]) => ({
    value: value as LabOrderStatus,
    label: t(key),
  }));
  const priorityOptions = Object.entries(PRIORITY_KEYS).map(([value, key]) => ({
    value: value as LabPriority,
    label: t(key),
  }));

  useKeyboardShortcut("/", (e) => {
    e.preventDefault();
    const input = document.querySelector<HTMLInputElement>(
      'input[aria-label^="Search"]',
    );
    input?.focus();
    input?.select();
  });
  useKeyboardShortcut("n", (e) => {
    e.preventDefault();
    router.push(routes.laboratory.orders + "?status=requested");
  });

  const filtered = useMemo(() => {
    const fromT = filters.from ? Date.parse(filters.from) : null;
    const toT = filters.to ? Date.parse(filters.to) + 24 * 3600_000 - 1 : null;
    const q = debouncedSearch.trim().toLowerCase();
    return orders.filter((o) => {
      const hay = `${o.orderNumber} ${o.patientName} ${o.patientMrn} ${o.panelCode} ${o.panelName} ${o.orderedByName}`.toLowerCase();
      if (q && !hay.includes(q)) return false;
      if (filters.status !== "all" && o.status !== filters.status) return false;
      if (filters.priority !== "all" && o.priority !== filters.priority) return false;
      if (filters.panel !== "all" && o.panelCode !== filters.panel) return false;
      if (filters.critical === "yes" && !o.hasCriticalResult) return false;
      if (
        filters.critical === "ack" &&
        !(
          o.hasCriticalResult &&
          o.results.some((r) =>
            (r.flag === "critical_low" || r.flag === "critical_high") &&
            !r.criticalAck,
          )
        )
      )
        return false;
      const t = Date.parse(o.requestedAt);
      if (fromT != null && t < fromT) return false;
      if (toT != null && t > toT) return false;
      return true;
    });
  }, [orders, debouncedSearch, filters]);

  const panelOptions = useMemo(() => {
    const set = new Map<string, string>();
    for (const item of catalogQuery.data?.data ?? []) set.set(item.panelCode, item.panelName);
    for (const o of orders) set.set(o.panelCode, o.panelName);
    return Array.from(set.entries()).map(([value, label]) => ({ value, label }));
  }, [catalogQuery.data?.data, orders]);

  async function cancelOrder() {
    if (!cancelTarget) return;
    try {
      await cancelLabOrder.mutateAsync({
        id: cancelTarget.id,
        reason: "Cancelled from laboratory order queue",
      });
      toastSaved(t("pages.laboratory.orders.toastCancelled", { order: cancelTarget.orderNumber }));
      setCancelTarget(null);
    } catch (error) {
      toastError(t("pages.laboratory.orders.toastCancelFailed"), getApiErrorMessage(error));
    }
  }

  const columns: Column<LabOrder>[] = [
    {
      key: "priority",
      header: t("common.priorityShort"),
      width: "80px",
      sortAccessor: (o) => priorityWeight(o.priority),
      cell: (o) => <LabPriorityBadge priority={o.priority} />,
    },
    {
      key: "order",
      header: t("common.order"),
      cell: (o) => (
        <Link
          href={routes.laboratory.orderDetail(o.id)}
          className="flex flex-col hover:underline"
        >
          <span className="font-mono text-sm">{o.orderNumber}</span>
          <span className="text-[11px] text-muted-foreground">
            {formatRelative(o.requestedAt)}
          </span>
        </Link>
      ),
      sortAccessor: (o) => o.requestedAt,
    },
    {
      key: "patient",
      header: t("common.patient"),
      cell: (o) => (
        <div className="flex flex-col">
          <span className="font-medium">{o.patientName}</span>
          <span className="text-[11px] text-muted-foreground">
            MRN {o.patientMrn}
            {o.encounterNumber ? ` · ${o.encounterNumber}` : ""}
          </span>
        </div>
      ),
    },
    {
      key: "panel",
      header: t("pages.laboratory.orders.panel"),
      cell: (o) => (
        <div className="flex flex-col">
          <span className="text-sm font-medium">{o.panelCode}</span>
          <span className="text-[11px] text-muted-foreground">
            {o.panelName}
          </span>
        </div>
      ),
      responsive: "md",
    },
    {
      key: "provider",
      header: t("common.orderedBy"),
      cell: (o) => (
        <span className="text-xs text-muted-foreground">{o.orderedByName}</span>
      ),
      responsive: "lg",
    },
    {
      key: "specimen",
      header: t("common.specimen"),
      cell: (o) => (
        <span className="text-xs text-muted-foreground">
          {o.specimen?.accessionNumber ?? <span className="italic">{t("pages.laboratory.orders.notCollected")}</span>}
        </span>
      ),
      responsive: "lg",
    },
    {
      key: "status",
      header: t("common.status"),
      cell: (o) => (
        <div className="flex flex-col items-start gap-1">
          <LabOrderStatusBadge status={o.status} />
          {o.hasCriticalResult ? (
            <ResultFlagChip flag="critical_high" compact />
          ) : null}
        </div>
      ),
      width: "150px",
    },
    {
      key: "actions",
      header: "",
      width: "48px",
      className: "text-right",
      cell: (o) => {
        const actions: (RowAction | "separator")[] = [
          {
            id: "open",
            label: t("pages.laboratory.orders.openOrder"),
            icon: Eye,
            shortcut: "↵",
            onSelect: () => router.push(routes.laboratory.orderDetail(o.id)),
          },
        ];
        if (o.status === "requested") {
          actions.push({
            id: "collect",
            label: t("pages.laboratory.orders.markCollected"),
            icon: PackagePlus,
            onSelect: async () => {
              try {
                await collectSpecimen.mutateAsync({
                  id: o.id,
                  payload: { specimenType: o.specimen?.type ?? "blood" },
                });
                toastSaved(t("pages.laboratory.orders.toastCollected", { order: o.orderNumber }));
              } catch (error) {
                toastError(t("pages.laboratory.orders.toastCollectFailed"), getApiErrorMessage(error));
              }
            },
          });
        }
        if (o.status === "collected") {
          actions.push({
            id: "receive",
            label: t("pages.laboratory.orders.receiveInLab"),
            icon: Send,
            onSelect: async () => {
              try {
                await receiveSpecimen.mutateAsync({ id: o.id });
                toastSaved(t("pages.laboratory.orders.toastReceived", { order: o.orderNumber }));
              } catch (error) {
                toastError(t("pages.laboratory.orders.toastReceiveFailed"), getApiErrorMessage(error));
              }
            },
          });
        }
        if (o.status !== "resulted" && o.status !== "cancelled") {
          actions.push("separator", {
            id: "cancel",
            label: t("pages.laboratory.orders.cancelOrderEllipsis"),
            icon: Ban,
            destructive: true,
            onSelect: () => setCancelTarget(o),
          });
        }
        return <RowActions actions={actions} />;
      },
    },
  ];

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
          value: t(STATUS_KEYS[filters.status as LabOrderStatus]),
          onClear: () => setFilters({ status: "all" }),
        }
      : null,
    filters.priority !== "all"
      ? {
          id: "priority",
          label: t("common.priority"),
          value: t(PRIORITY_KEYS[filters.priority as LabPriority]),
          onClear: () => setFilters({ priority: "all" }),
        }
      : null,
    filters.panel !== "all"
      ? {
          id: "panel",
          label: t("pages.laboratory.orders.panel"),
          value:
            panelOptions.find((p) => p.value === filters.panel)?.label ??
            filters.panel,
          onClear: () => setFilters({ panel: "all" }),
        }
      : null,
    filters.critical !== "all"
      ? {
          id: "critical",
          label: t("common.critical"),
          value: filters.critical === "yes" ? t("pages.laboratory.orders.hasCritical") : t("pages.laboratory.orders.unacknowledgedOnly"),
          onClear: () => setFilters({ critical: "all" }),
        }
      : null,
    filters.from || filters.to
      ? {
          id: "range",
          label: t("lab.status.requested"),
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
          { label: t("pages.laboratory.title"), href: routes.laboratory.list },
          { label: t("nav.orders") },
        ]}
      />
      <PageHeader
        title={t("pages.laboratory.orders.title")}
        description={t("pages.laboratory.orders.description")}
        actions={
          <Button onClick={() => router.push(routes.laboratory.orders + "?status=requested")}>
            <Plus className="h-4 w-4" /> {t("pages.laboratory.orders.newOrder")}
            <span className="ml-1 hidden text-[10px] font-mono text-primary-foreground/70 sm:inline">
              N
            </span>
          </Button>
        }
      />

      <FilterBar
        sticky
        search={filters.q}
        onSearchChange={(value) => {
          setFilters({ q: value });
          setPage(1);
        }}
        searchPlaceholder={t("pages.laboratory.orders.searchPlaceholder")}
        values={{
          status: filters.status,
          priority: filters.priority,
          panel: filters.panel,
          critical: filters.critical,
        }}
        onChange={(id, value) => {
          setFilters({ [id]: value } as never);
          setPage(1);
        }}
        onReset={() => {
          resetFilters();
          setPage(1);
        }}
        filters={[
          { id: "status", label: t("common.status"), options: statusOptions },
          { id: "priority", label: t("common.priority"), options: priorityOptions },
          {
            id: "panel",
            label: t("pages.laboratory.orders.panel"),
            width: "w-[160px]",
            options: panelOptions,
          },
          {
            id: "critical",
            label: t("common.critical"),
            options: [
              { value: "yes", label: t("pages.laboratory.orders.hasCriticalResult") },
              { value: "ack", label: t("pages.laboratory.orders.criticalUnacknowledged") },
            ],
          },
        ]}
        trailing={
          <div className="grid w-full min-w-0 grid-cols-[minmax(0,1fr)_auto_minmax(0,1fr)] items-center gap-1.5 sm:flex sm:w-auto">
            <span className="col-span-3 text-[10px] uppercase tracking-widest text-muted-foreground sm:col-span-1">
              {t("lab.status.requested")}
            </span>
            <Input
              type="date"
              aria-label={t("pages.laboratory.orders.requestedFrom")}
              value={filters.from}
              onChange={(e) => {
                setFilters({ from: e.target.value });
                setPage(1);
              }}
              className="h-8 min-w-0 w-full sm:w-[140px]"
            />
            <span className="text-muted-foreground">–</span>
            <Input
              type="date"
              aria-label={t("pages.laboratory.orders.requestedTo")}
              value={filters.to}
              min={filters.from || undefined}
              onChange={(e) => {
                setFilters({ to: e.target.value });
                setPage(1);
              }}
              className="h-8 min-w-0 w-full sm:w-[140px]"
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
        rows={filtered.slice((page - 1) * 50, page * 50)}
        rowKey={(o) => o.id}
        stickyHeader
        density="compact"
        isLoading={ordersQuery.isLoading}
        error={
          ordersQuery.isError
            ? { message: getApiErrorMessage(ordersQuery.error), onRetry: () => ordersQuery.refetch() }
            : null
        }
        onRowClick={(o) => router.push(routes.laboratory.orderDetail(o.id))}
        page={page}
        pageSize={50}
        total={filtered.length}
        onPageChange={setPage}
        emptyTitle={
          chips.some(Boolean)
            ? t("pages.laboratory.orders.emptyFiltered")
            : t("pages.laboratory.orders.empty")
        }
        emptyDescription={
          chips.some(Boolean)
            ? t("pages.laboratory.orders.emptyFilteredDesc")
            : t("pages.laboratory.orders.emptyDesc")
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
              {t("common.resetFilters")}
            </Button>
          ) : (
            <Button size="sm" asChild>
              <Link href={routes.patients.list}>
                <FlaskConical className="h-4 w-4" /> {t("pages.laboratory.orders.findPatient")}
              </Link>
            </Button>
          )
        }
      />

      <ConfirmDialog
        open={Boolean(cancelTarget)}
        onOpenChange={(open) => !open && setCancelTarget(null)}
        title={t("pages.laboratory.orders.cancelTitle", { order: cancelTarget?.orderNumber ?? t("pages.laboratory.orders.orderFallback") })}
        description={
          cancelTarget ? (
            <span className="block space-y-1">
              <span className="block">
                {t("pages.laboratory.orders.cancelFor")}{" "}
                <span className="font-medium text-foreground">
                  {cancelTarget.patientName}
                </span>{" "}
                · {cancelTarget.panelName}.
              </span>
              <span className="block">
                {t("pages.laboratory.orders.collectedSpecimenPrefix")}{" "}
                <strong>
                  {t("pages.laboratory.orders.collectedSpecimenRule")}
                </strong>
                {t("pages.laboratory.orders.actionLogged")}
              </span>
            </span>
          ) : null
        }
        confirmLabel={t("pages.laboratory.orders.cancelOrder")}
        cancelLabel={t("pages.laboratory.orders.keepOrder")}
        destructive
        onConfirm={cancelOrder}
      />
    </>
  );
}

function priorityWeight(p: LabPriority): number {
  return p === "stat" ? 0 : p === "urgent" ? 1 : 2;
}
