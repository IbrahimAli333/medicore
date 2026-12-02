"use client";

import {
  Ban,
  CheckCircle2,
  Eye,
  PackageCheck,
  Pill,
  RotateCcw,
  ShieldCheck,
  Syringe,
} from "lucide-react";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import * as React from "react";

import { AdministrationDialog } from "@/components/pharmacy/administration-dialog";
import { CancelOrderDialog } from "@/components/pharmacy/cancel-order-dialog";
import { DispenseDialog } from "@/components/pharmacy/dispense-dialog";
import {
  AllergyChip,
  ControlledSubstanceBadge,
  HighAlertMedicationBadge,
  MedicationOrderStatusBadge,
  MedicationPriorityBadge,
  MedicationWarningBadge,
} from "@/components/pharmacy/pharmacy-badges";
import { Breadcrumbs } from "@/components/layout/breadcrumbs";
import { ActiveFilterChips } from "@/components/shared/active-filter-chips";
import { DataTable, type Column } from "@/components/shared/data-table";
import { FilterBar } from "@/components/shared/filter-bar";
import { PageHeader } from "@/components/shared/page-header";
import { RowActions, type RowAction } from "@/components/shared/row-actions";
import { Button } from "@/components/ui/button";
import { routes } from "@/config/routes";
import { useI18n, type TranslationKey } from "@/i18n";
import { getApiErrorMessage } from "@/lib/api/errors";
import { hasCapability } from "@/lib/auth/permissions";
import { useDebounce } from "@/lib/hooks/use-debounce";
import { useKeyboardShortcut } from "@/lib/hooks/use-keyboard-shortcut";
import {
  useAdministerPharmacyOrder,
  useCancelPharmacyOrder,
  useDispensePharmacyOrder,
  usePharmacyOrders,
  useRefillPharmacyOrder,
  useStartPharmacyDispense,
  useVerifyPharmacyOrder,
} from "@/lib/hooks/use-pharmacy";
import { useUrlState } from "@/lib/hooks/use-url-state";
import { cn } from "@/lib/utils/cn";
import { formatDateTime, formatRelative } from "@/lib/utils/format";
import { toastError, toastSaved } from "@/lib/utils/toast";
import { useAuthStore } from "@/store/auth-store";
import {
  type MedicationOrder,
  type MedicationOrderStatus,
  type MedicationPriority,
  type PharmacyAdministrationPayload,
  type PharmacyDispensePayload,
} from "@/types/pharmacy";

const PAGE_SIZE = 25;

const STATUS_KEYS: Record<MedicationOrderStatus, TranslationKey> = {
  ordered: "pharmacy.status.ordered",
  verified: "pharmacy.status.verified",
  dispensing: "pharmacy.status.dispensing",
  dispensed: "pharmacy.status.dispensed",
  administered: "pharmacy.status.administered",
  cancelled: "pharmacy.status.cancelled",
  expired: "pharmacy.status.expired",
};
const PRIORITY_KEYS: Record<MedicationPriority, TranslationKey> = {
  stat: "pharmacy.priority.stat",
  urgent: "pharmacy.priority.urgent",
  routine: "pharmacy.priority.routine",
};
const QUEUE_KEYS: Record<string, TranslationKey> = {
  open: "pages.pharmacy.orders.openWork",
  verify: "pages.pharmacy.orders.awaitingVerify",
  dispense: "pages.pharmacy.orders.awaitingDispense",
  refill: "pages.pharmacy.refillsAvailable",
  warning: "pages.pharmacy.orders.hasOpenWarning",
  controlled: "pages.pharmacy.orders.controlledOnly",
  all: "pages.pharmacy.orders.allOrders",
};

export default function PharmacyOrdersPage() {
  const { t } = useI18n();
  const router = useRouter();
  const searchParams = useSearchParams();
  const patientIdFromUrl = searchParams.get("patientId") ?? "";
  const userRole = useAuthStore((state) => state.user?.role);
  const canManage = hasCapability(userRole, "PHARMACY_MANAGE");
  const [filters, setFilters, resetFilters] = useUrlState({
    q: "",
    status: "all",
    priority: "all",
    queue: "open",
    patientId: patientIdFromUrl,
  });
  const debouncedSearch = useDebounce(filters.q, 200);
  const [page, setPage] = React.useState(1);
  const [cancelTarget, setCancelTarget] = React.useState<MedicationOrder | null>(null);
  const [dispenseTarget, setDispenseTarget] = React.useState<{ order: MedicationOrder; refill?: boolean } | null>(null);
  const [adminTarget, setAdminTarget] = React.useState<MedicationOrder | null>(null);
  const ordersQuery = usePharmacyOrders({ page: 1, pageSize: 200 });
  const verifyOrder = useVerifyPharmacyOrder();
  const startDispense = useStartPharmacyDispense();
  const dispenseOrder = useDispensePharmacyOrder();
  const refillOrder = useRefillPharmacyOrder();
  const administerOrder = useAdministerPharmacyOrder();
  const cancelOrder = useCancelPharmacyOrder();
  const orders = React.useMemo(() => ordersQuery.data?.data ?? [], [ordersQuery.data?.data]);
  const statusOptions = Object.entries(STATUS_KEYS).map(([value, key]) => ({ value: value as MedicationOrderStatus, label: t(key) }));
  const priorityOptions = Object.entries(PRIORITY_KEYS).map(([value, key]) => ({ value: value as MedicationPriority, label: t(key) }));
  const queueOptions = Object.entries(QUEUE_KEYS).map(([value, key]) => ({ value, label: t(key) }));

  useKeyboardShortcut("/", (event) => {
    event.preventDefault();
    const input = document.querySelector<HTMLInputElement>('input[aria-label^="Search"]');
    input?.focus();
    input?.select();
  });
  useKeyboardShortcut("v", (event) => {
    event.preventDefault();
    setFilters({ queue: "verify" });
  });
  useKeyboardShortcut("d", (event) => {
    event.preventDefault();
    setFilters({ queue: "dispense" });
  });

  const filtered = React.useMemo(() => {
    const q = debouncedSearch.trim().toLowerCase();
    return orders.filter((order) => {
      if (filters.patientId && order.patientId !== filters.patientId) return false;
      const hay = `${order.orderNumber} ${order.patientName} ${order.patientMrn} ${order.medicationName} ${order.genericName ?? ""} ${order.dose} ${order.frequency} ${order.prescribingProviderName}`.toLowerCase();
      if (q && !hay.includes(q)) return false;
      if (filters.status !== "all" && order.status !== filters.status) return false;
      if (filters.priority !== "all" && order.priority !== filters.priority) return false;

      switch (filters.queue) {
        case "open":
          if (["administered", "cancelled", "expired"].includes(order.status)) return false;
          break;
        case "verify":
          if (order.status !== "ordered") return false;
          break;
        case "dispense":
          if (!["verified", "dispensing"].includes(order.status)) return false;
          break;
        case "refill":
          if (order.refillsRemaining <= 0) return false;
          if (["cancelled", "expired"].includes(order.status)) return false;
          break;
        case "warning":
          if (!order.warnings.some((warning) => !warning.acknowledgedAt)) return false;
          break;
        case "controlled":
          if (!order.controlledSubstance) return false;
          break;
        default:
          break;
      }
      return true;
    });
  }, [debouncedSearch, filters, orders]);

  const sorted = React.useMemo(
    () =>
      [...filtered].sort((a, b) => {
        const pa = priorityWeight(a.priority);
        const pb = priorityWeight(b.priority);
        if (pa !== pb) return pa - pb;
        return (a.nextDueAt ?? a.orderedAt).localeCompare(b.nextDueAt ?? b.orderedAt);
      }),
    [filtered],
  );

  const pagedOrders = React.useMemo(() => {
    const start = (page - 1) * PAGE_SIZE;
    return sorted.slice(start, start + PAGE_SIZE);
  }, [page, sorted]);

  React.useEffect(() => {
    setPage(1);
  }, [debouncedSearch, filters.status, filters.priority, filters.queue, filters.patientId]);

  const mutateOrder = React.useCallback(
    async (action: "verify" | "start_dispense", order: MedicationOrder) => {
      try {
        if (action === "verify") await verifyOrder.mutateAsync({ id: order.id });
        if (action === "start_dispense") await startDispense.mutateAsync({ id: order.id });
        toastSaved(t("pages.pharmacy.orders.toastUpdated", { order: order.orderNumber }));
      } catch (error) {
        toastError(t("pages.pharmacy.orders.toastUpdateFailed"), getApiErrorMessage(error));
      }
    },
    [startDispense, t, verifyOrder],
  );

  async function submitDispense(payload: PharmacyDispensePayload) {
    if (!dispenseTarget) return;
    try {
      if (dispenseTarget.refill) {
        await refillOrder.mutateAsync({ id: dispenseTarget.order.id, payload });
      } else {
        await dispenseOrder.mutateAsync({ id: dispenseTarget.order.id, payload });
      }
      toastSaved(
        dispenseTarget.refill
          ? t("pages.pharmacy.orders.toastRefilled", { order: dispenseTarget.order.orderNumber })
          : t("pages.pharmacy.orders.toastDispensed", { order: dispenseTarget.order.orderNumber }),
      );
      setDispenseTarget(null);
    } catch (error) {
      toastError(t("pages.pharmacy.orders.toastDispenseFailed"), getApiErrorMessage(error));
    }
  }

  async function submitAdministration(payload: PharmacyAdministrationPayload) {
    if (!adminTarget) return;
    try {
      await administerOrder.mutateAsync({ id: adminTarget.id, payload });
      toastSaved(t("pages.pharmacy.orders.toastMarRecorded", { order: adminTarget.orderNumber }));
      setAdminTarget(null);
    } catch (error) {
      toastError(t("pages.pharmacy.orders.toastMarFailed"), getApiErrorMessage(error));
    }
  }

  async function confirmCancel(reason: string) {
    if (!cancelTarget) return;
    try {
      await cancelOrder.mutateAsync({ id: cancelTarget.id, reason });
      toastSaved(t("pages.pharmacy.orders.toastCancelled", { order: cancelTarget.orderNumber }));
      setCancelTarget(null);
    } catch (error) {
      toastError(t("pages.pharmacy.orders.toastCancelFailed"), getApiErrorMessage(error));
    }
  }

  const columns = React.useMemo<Column<MedicationOrder>[]>(
    () => [
      {
        key: "priority",
        header: t("common.priorityShort"),
        width: "80px",
        sortAccessor: (order) => priorityWeight(order.priority),
        cell: (order) => <MedicationPriorityBadge priority={order.priority} />,
      },
      {
        key: "order",
        header: t("common.order"),
        cell: (order) => (
          <Link href={routes.pharmacy.orderDetail(order.id)} className="flex flex-col hover:underline">
            <span className="font-mono text-sm">{order.orderNumber}</span>
            <span className="text-[11px] text-muted-foreground">{formatRelative(order.orderedAt)}</span>
          </Link>
        ),
      },
      {
        key: "patient",
        header: t("common.patient"),
        cell: (order) => (
          <Link href={routes.patients.chart(order.patientId, { tab: "medications", returnTo: routes.pharmacy.orders })} className="flex flex-col hover:underline">
            <span className="font-medium">{order.patientName}</span>
            <span className="text-[11px] text-muted-foreground">MRN {order.patientMrn}</span>
          </Link>
        ),
      },
      {
        key: "medication",
        header: t("common.medication"),
        cell: (order) => (
          <div className="min-w-0">
            <p className="truncate text-sm font-medium">{order.medicationName}</p>
            <p className="truncate text-[11px] text-muted-foreground">
              {order.dose}
              {order.doseUnit ? ` ${order.doseUnit}` : ""} · {order.frequency} · {order.route}
            </p>
          </div>
        ),
      },
      {
        key: "risk",
        header: t("common.risk"),
        responsive: "md",
        cell: (order) => {
          const openWarning = order.warnings.find((warning) => !warning.acknowledgedAt);
          const allergyTerms = (order.patientAllergies ?? "")
            .split(/[,;]/)
            .map((t) => t.trim().toLowerCase())
            .filter(Boolean);
          const medTerms = (order.medication?.allergyTerms ?? []).map((t) => t.toLowerCase());
          const allergyHit =
            allergyTerms.length > 0 &&
            medTerms.length > 0 &&
            medTerms.some((m) => allergyTerms.some((a) => m.includes(a) || a.includes(m)));
          return (
            <div className="flex flex-wrap gap-1">
              {order.controlledSubstance ? <ControlledSubstanceBadge schedule={order.controlledSchedule} /> : null}
              {order.highAlert ? <HighAlertMedicationBadge /> : null}
              {openWarning ? (
                <MedicationWarningBadge severity={openWarning.severity} type={openWarning.warningType} compact />
              ) : null}
              {allergyHit ? <AllergyChip allergies={order.patientAllergies} /> : null}
              {!order.controlledSubstance && !order.highAlert && !openWarning && !allergyHit ? (
                <span className="text-[11px] text-muted-foreground">—</span>
              ) : null}
            </div>
          );
        },
      },
      {
        key: "status",
        header: t("common.status"),
        cell: (order) => <MedicationOrderStatusBadge status={order.status} />,
      },
      {
        key: "due",
        header: t("common.due"),
        responsive: "lg",
        cell: (order) => {
          const due = order.nextDueAt ?? order.startAt;
          if (!due) return <span className="text-xs text-muted-foreground">—</span>;
          const dueTs = Date.parse(due);
          const now = Date.now();
          const overdue = dueTs < now && !["administered", "cancelled", "expired"].includes(order.status);
          return (
            <span
              className={cn(
                "text-xs tabular-nums",
                overdue ? "font-semibold text-destructive" : "text-muted-foreground",
              )}
              title={formatDateTime(due)}
            >
              {formatRelative(due)}
            </span>
          );
        },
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
              label: t("pages.pharmacy.orders.openOrder"),
              icon: Eye,
              shortcut: "↵",
              onSelect: () => router.push(routes.pharmacy.orderDetail(order.id)),
            },
          ];
          if (canManage && order.status === "ordered") {
            actions.push({ id: "verify", label: t("pages.laboratory.verify"), icon: ShieldCheck, onSelect: () => mutateOrder("verify", order) });
          }
          if (canManage && order.status === "verified") {
            actions.push({
              id: "start-dispense",
              label: t("pages.pharmacy.orders.startDispense"),
              icon: PackageCheck,
              onSelect: () => mutateOrder("start_dispense", order),
            });
          }
          if (canManage && (order.status === "verified" || order.status === "dispensing")) {
            actions.push({ id: "dispense", label: t("pages.pharmacy.orders.dispenseEllipsis"), icon: CheckCircle2, onSelect: () => setDispenseTarget({ order }) });
          }
          if (canManage && order.refillsRemaining > 0 && order.status !== "cancelled" && order.status !== "expired") {
            actions.push({
              id: "refill",
              label: t("pages.pharmacy.orders.refillEllipsis"),
              icon: RotateCcw,
              onSelect: () => setDispenseTarget({ order, refill: true }),
            });
          }
          if (canManage && order.status === "dispensed") {
            actions.push({ id: "administer", label: t("pages.pharmacy.orders.recordMarEllipsis"), icon: Syringe, onSelect: () => setAdminTarget(order) });
          }
          if (canManage && !["administered", "cancelled", "expired"].includes(order.status)) {
            actions.push("separator", {
              id: "cancel",
              label: t("pages.pharmacy.orders.cancelOrderEllipsis"),
              icon: Ban,
              destructive: true,
              onSelect: () => setCancelTarget(order),
            });
          }
          return <RowActions actions={actions} />;
        },
      },
    ],
    [canManage, mutateOrder, router, t],
  );

  const chips = [
    filters.q ? { id: "q", label: t("common.search"), value: `"${filters.q}"`, onClear: () => setFilters({ q: "" }) } : null,
    filters.queue !== "open"
      ? {
          id: "queue",
          label: t("common.queue"),
          value: t(QUEUE_KEYS[filters.queue] ?? "common.queue"),
          onClear: () => setFilters({ queue: "open" }),
        }
      : null,
    filters.status !== "all"
      ? {
          id: "status",
          label: t("common.status"),
          value: t(STATUS_KEYS[filters.status as MedicationOrderStatus]),
          onClear: () => setFilters({ status: "all" }),
        }
      : null,
    filters.priority !== "all"
      ? {
          id: "priority",
          label: t("common.priority"),
          value: t(PRIORITY_KEYS[filters.priority as MedicationPriority]),
          onClear: () => setFilters({ priority: "all" }),
        }
      : null,
    filters.patientId
      ? {
          id: "patientId",
          label: t("common.patient"),
          value:
            orders.find((order) => order.patientId === filters.patientId)?.patientName ?? filters.patientId,
          onClear: () => setFilters({ patientId: "" }),
        }
      : null,
  ];

  const hasActiveFilters = chips.some(Boolean);

  return (
    <>
      <Breadcrumbs
        items={[
          { label: t("common.home"), href: routes.dashboard },
          { label: t("pages.pharmacy.title"), href: routes.pharmacy.list },
          { label: t("nav.orders") },
        ]}
      />
      <PageHeader
        title={t("pages.pharmacy.medicationQueue")}
        description={t("pages.pharmacy.orders.description")}
        actions={
          <Button asChild variant="outline">
            <Link href={routes.pharmacy.mar}>
              <Syringe className="h-4 w-4" /> {t("pages.pharmacy.orders.openMar")}
            </Link>
          </Button>
        }
      />

      <FilterBar
        sticky
        search={filters.q}
        onSearchChange={(value) => setFilters({ q: value })}
        searchPlaceholder={t("pages.pharmacy.orders.searchPlaceholder")}
        values={{
          queue: filters.queue,
          status: filters.status,
          priority: filters.priority,
        }}
        onChange={(id, value) => setFilters({ [id]: value })}
        onReset={() => resetFilters()}
        filters={[
          { id: "queue", label: t("common.queue"), width: "w-[180px]", options: queueOptions },
          { id: "status", label: t("common.status"), width: "w-[160px]", options: statusOptions },
          { id: "priority", label: t("common.priority"), width: "w-[140px]", options: priorityOptions },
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
        error={
          ordersQuery.isError
            ? { message: getApiErrorMessage(ordersQuery.error), onRetry: () => ordersQuery.refetch() }
            : null
        }
        onRowClick={(order) => router.push(routes.pharmacy.orderDetail(order.id))}
        page={page}
        pageSize={PAGE_SIZE}
        total={sorted.length}
        onPageChange={setPage}
        emptyTitle={
          hasActiveFilters ? t("pages.pharmacy.orders.emptyFiltered") : t("pages.pharmacy.orders.empty")
        }
        emptyDescription={
          hasActiveFilters
            ? t("pages.pharmacy.orders.emptyFilteredDesc")
            : t("pages.pharmacy.orders.emptyDesc")
        }
        emptyAction={
          hasActiveFilters ? (
            <Button variant="outline" size="sm" onClick={() => resetFilters()}>
              {t("common.resetFilters")}
            </Button>
          ) : (
            <Button size="sm" asChild>
              <Link href={routes.patients.list}>
                <Pill className="h-4 w-4" /> {t("pages.pharmacy.orders.findPatient")}
              </Link>
            </Button>
          )
        }
        footerLeft={
          <span>
            {t("common.visibleTotal", { visible: sorted.length, total: orders.length })}
            <span className="ml-3 hidden text-[10px] text-muted-foreground sm:inline">
              <span className="font-mono">/</span> {t("pages.pharmacy.orders.shortcutSearch")} · <span className="font-mono">V</span> {t("pages.pharmacy.orders.shortcutVerify")} · <span className="font-mono">D</span> {t("pages.pharmacy.orders.shortcutDispense")}
            </span>
          </span>
        }
      />

      <DispenseDialog
        open={Boolean(dispenseTarget)}
        onOpenChange={(open) => !open && setDispenseTarget(null)}
        order={dispenseTarget?.order}
        refill={dispenseTarget?.refill}
        loading={dispenseOrder.isPending || refillOrder.isPending}
        onConfirm={submitDispense}
      />
      <AdministrationDialog
        open={Boolean(adminTarget)}
        onOpenChange={(open) => !open && setAdminTarget(null)}
        order={adminTarget ?? undefined}
        loading={administerOrder.isPending}
        onConfirm={submitAdministration}
      />
      <CancelOrderDialog
        open={Boolean(cancelTarget)}
        onOpenChange={(open) => !open && setCancelTarget(null)}
        order={cancelTarget}
        loading={cancelOrder.isPending}
        onConfirm={confirmCancel}
      />
    </>
  );
}

function priorityWeight(priority: MedicationPriority) {
  if (priority === "stat") return 0;
  if (priority === "urgent") return 1;
  return 2;
}
