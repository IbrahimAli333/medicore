"use client";

import {
  AlertTriangle,
  ClipboardCheck,
  ClipboardList,
  FlaskConical,
  History,
  Microscope,
  PackageCheck,
  Play,
  Search,
  ShieldCheck,
  TestTube2,
} from "lucide-react";
import Link from "next/link";
import * as React from "react";
import { toast } from "sonner";

import {
  LabOrderStatusBadge,
  LabPriorityBadge,
  ResultFlagBadge,
  SpecimenStatusBadge,
} from "@/components/laboratory/lab-status-badge";
import {
  ResultEntryGrid,
  type ResultEntryRow,
} from "@/components/laboratory/result-entry-grid";
import { SpecimenTimeline } from "@/components/laboratory/specimen-timeline";
import { StatCard } from "@/components/dashboard/stat-card";
import { Breadcrumbs } from "@/components/layout/breadcrumbs";
import { ConfirmDialog } from "@/components/shared/confirm-dialog";
import { DataTable, type Column, type SortState } from "@/components/shared/data-table";
import { EmptyState } from "@/components/shared/empty-state";
import { ErrorState } from "@/components/shared/error-state";
import { FilterBar } from "@/components/shared/filter-bar";
import { PageHeader } from "@/components/shared/page-header";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import {
  Tabs,
  TabsContent,
  TabsList,
  TabsTrigger,
} from "@/components/ui/tabs";
import { routes } from "@/config/routes";
import { getApiErrorMessage } from "@/lib/api/errors";
import { LAB_WORKLIST_LIMIT } from "@/lib/api/laboratory";
import { hasCapability } from "@/lib/auth/permissions";
import {
  useAcknowledgeCriticalResult,
  useCancelLabOrder,
  useCollectLabSpecimen,
  useCriticalLabResults,
  useEnterLabResults,
  useLabDashboard,
  useLabOrders,
  usePatientLabHistory,
  useProcessLabOrder,
  useReceiveLabSpecimen,
  useVerifyLabOrder,
} from "@/lib/hooks/use-laboratory";
import { useI18n, type TranslationKey } from "@/i18n";
import { useKeyboardShortcut } from "@/lib/hooks/use-keyboard-shortcut";
import { cn } from "@/lib/utils/cn";
import { formatDateTime, formatRelative } from "@/lib/utils/format";
import { useAuthStore } from "@/store/auth-store";
import {
  type CriticalResultSummary,
  type LabOrder,
  type LabOrderStatus,
  type LabPriority,
  type LabResult,
  type SpecimenStatus,
} from "@/types/laboratory";

type LabTab = "queue" | "specimens" | "results" | "critical" | "history";
type QueueMode = "all" | "open" | "collection" | "verification" | "critical";

const STATUS_OPTIONS: Array<{ value: LabOrderStatus; label: string }> = [
  { value: "requested", label: "Awaiting collection" },
  { value: "collected", label: "Collected" },
  { value: "in_lab", label: "In lab" },
  { value: "processing", label: "Processing" },
  { value: "result_pending", label: "Verify results" },
  { value: "resulted", label: "Released" },
  { value: "cancelled", label: "Cancelled" },
];

const PRIORITY_OPTIONS: Array<{ value: LabPriority; label: string }> = [
  { value: "stat", label: "STAT" },
  { value: "urgent", label: "Urgent" },
  { value: "routine", label: "Routine" },
];

const LAB_STATUS_LABEL_KEY: Record<LabOrderStatus, TranslationKey> = {
  requested: "pages.laboratory.awaitingCollection",
  collected: "lab.status.collected",
  in_lab: "lab.status.in_lab",
  processing: "lab.status.processing",
  result_pending: "lab.status.result_pending",
  resulted: "lab.status.resulted",
  cancelled: "lab.status.cancelled",
};

const LAB_PRIORITY_LABEL_KEY: Record<LabPriority, TranslationKey> = {
  stat: "lab.priority.stat",
  urgent: "lab.priority.urgent",
  routine: "lab.priority.routine",
};

const emptyDashboard = {
  ordersOpen: 0,
  ordersStat: 0,
  awaitingCollection: 0,
  awaitingResult: 0,
  awaitingVerification: 0,
  criticalUnacknowledged: 0,
  avgTurnaroundMinutes: 0,
  pipeline: [],
};

export default function LaboratoryPage() {
  const { t } = useI18n();
  const [tab, setTab] = React.useState<LabTab>("queue");
  const [search, setSearch] = React.useState("");
  const [status, setStatus] = React.useState("all");
  const [priority, setPriority] = React.useState("all");
  const [department, setDepartment] = React.useState("all");
  const [queueMode, setQueueMode] = React.useState<QueueMode>("open");
  const [sort, setSort] = React.useState<SortState | null>({
    key: "requestedAt",
    dir: "desc",
  });
  const [page, setPage] = React.useState(1);
  const [pageSize, setPageSize] = React.useState(25);
  const [activeOrderId, setActiveOrderId] = React.useState("");
  const [selectedPatientId, setSelectedPatientId] = React.useState("");
  const [cancelTarget, setCancelTarget] = React.useState<LabOrder | null>(null);
  const userRole = useAuthStore((state) => state.user?.role);
  const canManageLab = hasCapability(userRole, "LABORATORY_MANAGE");
  const dashboardQuery = useLabDashboard();
  const ordersQuery = useLabOrders({ page: 1, pageSize: LAB_WORKLIST_LIMIT });
  const criticalResultsQuery = useCriticalLabResults();
  const collectSpecimen = useCollectLabSpecimen();
  const receiveSpecimen = useReceiveLabSpecimen();
  const processOrder = useProcessLabOrder();
  const enterResults = useEnterLabResults();
  const verifyOrder = useVerifyLabOrder();
  const acknowledgeCriticalResult = useAcknowledgeCriticalResult();
  const cancelOrder = useCancelLabOrder();
  const orders = React.useMemo(
    () => ordersQuery.data?.data ?? [],
    [ordersQuery.data?.data],
  );
  const dashboard = dashboardQuery.data ?? emptyDashboard;

  const activeOrder = orders.find((order) => order.id === activeOrderId) ?? orders[0];
  const departments = React.useMemo(
    () =>
      Array.from(new Set(orders.map((order) => order.departmentName).filter(Boolean))).sort() as string[],
    [orders],
  );
  const patients = React.useMemo(
    () =>
      Array.from(
        new Map(
          orders.map((order) => [
            order.patientId,
            {
              id: order.patientId,
              name: order.patientName,
              mrn: order.patientMrn,
            },
          ]),
        ).values(),
      ).sort((a, b) => a.name.localeCompare(b.name)),
    [orders],
  );

  const filteredOrders = React.useMemo(() => {
    const q = search.trim().toLowerCase();
    return orders.filter((order) => {
      const matchesSearch =
        !q ||
        [
          order.orderNumber,
          order.patientName,
          order.patientMrn,
          order.panelCode,
          order.panelName,
          order.specimen?.accessionNumber,
          order.orderedByName,
        ]
          .filter(Boolean)
          .some((value) => String(value).toLowerCase().includes(q));
      const matchesStatus = status === "all" || order.status === status;
      const matchesPriority = priority === "all" || order.priority === priority;
      const matchesDepartment = department === "all" || order.departmentName === department;
      const matchesMode =
        queueMode === "all" ||
        (queueMode === "open" && isOpenOrder(order)) ||
        (queueMode === "collection" && order.status === "requested") ||
        (queueMode === "verification" && order.status === "result_pending") ||
        (queueMode === "critical" && hasCritical(order));

      return matchesSearch && matchesStatus && matchesPriority && matchesDepartment && matchesMode;
    });
  }, [department, orders, priority, queueMode, search, status]);

  const sortedOrders = React.useMemo(
    () => sortLabOrders(filteredOrders, sort),
    [filteredOrders, sort],
  );
  const pagedOrders = React.useMemo(() => {
    const start = (page - 1) * pageSize;
    return sortedOrders.slice(start, start + pageSize);
  }, [page, pageSize, sortedOrders]);

  const criticalResults = criticalResultsQuery.data ?? [];
  const selectedPatientOrders = React.useMemo(
    () => orders.filter((order) => order.patientId === selectedPatientId),
    [orders, selectedPatientId],
  );
  const patientHistoryQuery = usePatientLabHistory(selectedPatientId);
  const patientHistoryOrders = patientHistoryQuery.data ?? selectedPatientOrders;
  const historyRows = React.useMemo(
    () =>
      patientHistoryOrders.flatMap((order) =>
        order.results.map((result) => ({
          ...result,
          order,
        })),
      ),
    [patientHistoryOrders],
  );

  React.useEffect(() => {
    setPage(1);
  }, [department, priority, queueMode, search, status]);

  React.useEffect(() => {
    if (!activeOrderId && orders[0]) {
      setActiveOrderId(orders[0].id);
      setSelectedPatientId(orders[0].patientId);
    }
  }, [activeOrderId, orders]);

  useKeyboardShortcut("/", (event) => {
    event.preventDefault();
    document
      .querySelector<HTMLInputElement>('input[aria-label="Search order, patient, MRN, accession, or panel"]')
      ?.focus();
  });
  useKeyboardShortcut("alt+q", (event) => {
    event.preventDefault();
    setTab("queue");
  });
  useKeyboardShortcut("alt+r", (event) => {
    event.preventDefault();
    setTab("results");
  });
  useKeyboardShortcut("alt+c", (event) => {
    event.preventDefault();
    setTab("critical");
  });

  function selectOrder(order: LabOrder, nextTab?: LabTab) {
    setActiveOrderId(order.id);
    setSelectedPatientId(order.patientId);
    if (nextTab) setTab(nextTab);
  }

  async function updateSpecimen(order: LabOrder, nextStatus: SpecimenStatus) {
    if (!canManageLab) return;
    try {
      if (nextStatus === "collected") {
        await collectSpecimen.mutateAsync({
          id: order.id,
          payload: {
            specimenType: order.specimen?.type ?? "blood",
            container: order.specimen?.container,
            source: order.specimen?.source,
          },
        });
      } else if (nextStatus === "received") {
        await receiveSpecimen.mutateAsync({ id: order.id });
      } else if (nextStatus === "processing") {
        await processOrder.mutateAsync(order.id);
      }
      toast.success(`Specimen ${nextStatus.replace("_", " ")} for ${order.orderNumber}`);
    } catch (error) {
      toast.error("Could not update specimen", { description: getApiErrorMessage(error) });
    }
  }

  async function saveDraft(order: LabOrder, rows: ResultEntryRow[], notes: string) {
    if (!canManageLab) return;
    try {
      await enterResults.mutateAsync({
        id: order.id,
        results: rows
          .filter((row) => row.value.trim().length > 0)
          .map((row) => ({
            testCode: row.testCode,
            value: row.value,
            methodology: notes || undefined,
          })),
      });
      toast.success(`Draft results saved for ${order.orderNumber}`);
    } catch (error) {
      toast.error("Could not save lab results", { description: getApiErrorMessage(error) });
    }
  }

  async function verifyResults(order: LabOrder, rows: ResultEntryRow[], notes: string) {
    if (!canManageLab) return;
    try {
      await enterResults.mutateAsync({
        id: order.id,
        results: rows
          .filter((row) => row.value.trim().length > 0)
          .map((row) => ({
            testCode: row.testCode,
            value: row.value,
            methodology: notes || undefined,
          })),
      });
      await verifyOrder.mutateAsync(order.id);
      toast.success(`Results verified for ${order.orderNumber}`);
    } catch (error) {
      toast.error("Could not verify lab order", { description: getApiErrorMessage(error) });
    }
  }

  async function acknowledgeCritical(summary: CriticalResultSummary) {
    if (!canManageLab) return;
    try {
      await acknowledgeCriticalResult.mutateAsync({
        id: summary.resultId,
        payload: {
          notifiedTo: summary.orderingProviderName,
          notes: "Critical result notification documented from LIS work queue.",
        },
      });
      toast.success(`Critical result documented for ${summary.orderNumber}`);
    } catch (error) {
      toast.error("Could not document critical result", { description: getApiErrorMessage(error) });
    }
  }

  async function confirmCancel() {
    if (!cancelTarget || !canManageLab) return;
    try {
      await cancelOrder.mutateAsync({
        id: cancelTarget.id,
        reason: "Cancelled from laboratory work queue",
      });
      toast.success(`Cancelled ${cancelTarget.orderNumber}`);
      setCancelTarget(null);
    } catch (error) {
      toast.error("Could not cancel lab order", { description: getApiErrorMessage(error) });
    }
  }

  const queueColumns = React.useMemo<Column<LabOrder>[]>(
    () => [
      {
        key: "order",
        header: t("common.order"),
        sortAccessor: (order) => order.orderNumber,
        cell: (order) => (
          <button
            type="button"
            className="flex max-w-[260px] flex-col text-left hover:underline"
            onClick={() => selectOrder(order)}
          >
            <span className="font-mono text-xs font-semibold">{order.orderNumber}</span>
            <span className="truncate text-sm font-medium">{order.panelName}</span>
            <span className="truncate text-xs text-muted-foreground">{order.clinicalNote ?? t("lab.noClinicalNote")}</span>
          </button>
        ),
      },
      {
        key: "patient",
        header: t("common.patient"),
        sortAccessor: (order) => order.patientName,
        cell: (order) => (
          <Link href={routes.patients.chart(order.patientId, { tab: "labs", returnTo: routes.laboratory.list })} className="flex flex-col hover:underline">
            <span className="text-sm font-medium">{order.patientName}</span>
            <span className="text-xs text-muted-foreground">{t("common.mrn")} {order.patientMrn}</span>
          </Link>
        ),
      },
      {
        key: "priority",
        header: t("common.priority"),
        sortAccessor: (order) => priorityRank(order.priority),
        cell: (order) => <LabPriorityBadge priority={order.priority} />,
      },
      {
        key: "status",
        header: t("common.status"),
        sortAccessor: (order) => order.status,
        cell: (order) => <LabOrderStatusBadge status={order.status} />,
      },
      {
        key: "specimen",
        header: t("common.specimen"),
        responsive: "md",
        cell: (order) => (
          <div className="flex flex-col gap-1">
            <span className="font-mono text-xs">
              {order.specimen?.accessionNumber ?? t("lab.noAccession")}
            </span>
            {order.specimen ? <SpecimenStatusBadge status={order.specimen.status} /> : null}
          </div>
        ),
      },
      {
        key: "requestedAt",
        header: t("common.ordered"),
        sortAccessor: (order) => new Date(order.requestedAt),
        responsive: "lg",
        cell: (order) => (
          <div className="flex flex-col">
            <span className="text-xs">{formatRelative(order.requestedAt)}</span>
            <span className="text-[11px] text-muted-foreground">
              {formatDateTime(order.requestedAt, "MMM d, h:mm a")}
            </span>
          </div>
        ),
      },
      {
        key: "actions",
        header: "",
        className: "text-right",
        cell: (order) => (
          <div className="flex justify-end gap-1">
            <Button
              variant="outline"
              size="sm"
              onClick={() => selectOrder(order, "specimens")}
            >
              {t("common.track")}
            </Button>
            <Button
              variant="outline"
              size="sm"
              onClick={() => selectOrder(order, "results")}
              disabled={order.status === "cancelled"}
            >
              {t("common.result")}
            </Button>
            {canManageLab && order.status !== "cancelled" && order.status !== "resulted" ? (
              <Button
                variant="ghost"
                size="sm"
                className="text-destructive hover:text-destructive"
                onClick={() => setCancelTarget(order)}
              >
                {t("common.cancel")}
              </Button>
            ) : null}
          </div>
        ),
      },
    ],
    [canManageLab, t],
  );

  if (ordersQuery.isError) {
    return (
      <ErrorState
        description={getApiErrorMessage(ordersQuery.error)}
        onRetry={() => ordersQuery.refetch()}
      />
    );
  }

  return (
    <>
      <Breadcrumbs items={[{ label: t("common.home"), href: routes.dashboard }, { label: t("pages.laboratory.title") }]} />
      <PageHeader
        title={t("pages.laboratory.title")}
        description={t("pages.laboratory.description")}
        actions={
          <Button variant="outline" onClick={() => setTab("queue")}>
            <Search className="h-4 w-4" />
            {t("pages.laboratory.focusQueue")}
            <span className="hidden font-mono text-[10px] text-muted-foreground sm:inline">/</span>
          </Button>
        }
      />

      <section className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-6">
        <StatCard label={t("pages.laboratory.openOrders")} value={`${dashboard.ordersOpen}`} icon={ClipboardList} hint={t("pages.laboratory.activeQueue")} />
        <StatCard label={t("pages.laboratory.stat")} value={`${dashboard.ordersStat}`} icon={AlertTriangle} hint={t("pages.laboratory.priorityHandling")} />
        <StatCard label={t("pages.laboratory.collection")} value={`${dashboard.awaitingCollection}`} icon={TestTube2} hint={t("pages.laboratory.notDrawn")} />
        <StatCard label={t("pages.laboratory.processing")} value={`${dashboard.awaitingResult}`} icon={Microscope} hint={t("pages.laboratory.inAnalyzer")} />
        <StatCard label={t("pages.laboratory.verify")} value={`${dashboard.awaitingVerification}`} icon={ShieldCheck} hint={t("pages.laboratory.techReview")} />
        <StatCard label={t("common.critical")} value={`${dashboard.criticalUnacknowledged}`} icon={AlertTriangle} hint={t("pages.laboratory.notDocumented")} />
      </section>

      <div className="grid gap-4 xl:grid-cols-[minmax(0,1fr)_360px]">
        <Card>
          <CardHeader className="pb-3">
            <CardTitle>{t("pages.laboratory.pipeline")}</CardTitle>
            <CardDescription>{t("pages.laboratory.pipelineDesc")}</CardDescription>
          </CardHeader>
          <CardContent>
            <PipelineBar orders={orders} />
          </CardContent>
        </Card>
        <Card>
          <CardHeader className="pb-3">
            <CardTitle>{t("pages.laboratory.keyboard")}</CardTitle>
            <CardDescription>{t("pages.laboratory.keyboardDesc")}</CardDescription>
          </CardHeader>
          <CardContent className="grid grid-cols-2 gap-2 text-xs">
            <Shortcut label={t("common.search")} keys="/" />
            <Shortcut label={t("pages.laboratory.ordersQueue")} keys="Alt+Q" />
            <Shortcut label={t("pages.laboratory.resultEntry")} keys="Alt+R" />
            <Shortcut label={t("pages.laboratory.criticalReview")} keys="Alt+C" />
          </CardContent>
        </Card>
      </div>

      <Tabs value={tab} onValueChange={(value) => setTab(value as LabTab)}>
        <TabsList className="sticky top-14 z-20 flex h-auto flex-wrap justify-start">
          <TabsTrigger value="queue">
            <ClipboardList className="mr-1 h-3.5 w-3.5" />
            {t("pages.laboratory.ordersQueue")}
          </TabsTrigger>
          <TabsTrigger value="specimens">
            <PackageCheck className="mr-1 h-3.5 w-3.5" />
            {t("pages.laboratory.specimens")}
          </TabsTrigger>
          <TabsTrigger value="results">
            <Microscope className="mr-1 h-3.5 w-3.5" />
            {t("pages.laboratory.resultEntry")}
          </TabsTrigger>
          <TabsTrigger value="critical">
            <AlertTriangle className="mr-1 h-3.5 w-3.5" />
            {t("pages.laboratory.criticalReview")}
          </TabsTrigger>
          <TabsTrigger value="history">
            <History className="mr-1 h-3.5 w-3.5" />
            {t("pages.laboratory.patientHistory")}
          </TabsTrigger>
        </TabsList>

        <TabsContent value="queue" className="space-y-4">
          <FilterBar
            sticky
            search={search}
            onSearchChange={setSearch}
            searchPlaceholder={t("pages.laboratory.search")}
            values={{ queueMode, status, priority, department }}
            onChange={(id, value) => {
              if (id === "queueMode") setQueueMode(value as QueueMode);
              if (id === "status") setStatus(value);
              if (id === "priority") setPriority(value);
              if (id === "department") setDepartment(value);
            }}
            onReset={() => {
              setSearch("");
              setQueueMode("open");
              setStatus("all");
              setPriority("all");
              setDepartment("all");
            }}
            filters={[
              {
                id: "queueMode",
                label: t("common.queue"),
                width: "w-[180px]",
                options: [
                  { value: "open", label: t("pages.laboratory.openWork") },
                  { value: "collection", label: t("pages.laboratory.awaitingCollection") },
                  { value: "verification", label: t("pages.laboratory.needsVerification") },
                  { value: "critical", label: t("pages.laboratory.criticalResults") },
                  { value: "all", label: t("pages.laboratory.allOrders") },
                ],
              },
              {
                id: "status",
                label: t("common.status"),
                width: "w-[180px]",
                options: STATUS_OPTIONS.map((option) => ({
                  value: option.value,
                  label: t(LAB_STATUS_LABEL_KEY[option.value]),
                })),
              },
              {
                id: "priority",
                label: t("common.priority"),
                width: "w-[140px]",
                options: PRIORITY_OPTIONS.map((option) => ({
                  value: option.value,
                  label: t(LAB_PRIORITY_LABEL_KEY[option.value]),
                })),
              },
              {
                id: "department",
                label: t("common.department"),
                width: "w-[180px]",
                options: departments.map((name) => ({ value: name, label: name })),
              },
            ]}
          />

          <DataTable
            columns={queueColumns}
            rows={pagedOrders}
            rowKey={(order) => order.id}
            density="compact"
            stickyHeader
            isLoading={ordersQuery.isLoading}
            page={page}
            pageSize={pageSize}
            total={filteredOrders.length}
            onPageChange={setPage}
            onPageSizeChange={setPageSize}
            sort={sort}
            onSortChange={setSort}
            emptyTitle={search || status !== "all" || priority !== "all" ? t("pages.laboratory.noMatchingOrders") : t("pages.laboratory.noOrders")}
            emptyDescription={t("pages.laboratory.noOrdersDesc")}
            footerLeft={
              <span>
                {t("common.visibleTotal", { visible: filteredOrders.length, total: orders.length })}
              </span>
            }
          />
        </TabsContent>

        <TabsContent value="specimens" className="space-y-4">
          {activeOrder ? (
            <>
              <OrderContextCard order={activeOrder} onOpenResults={() => setTab("results")} />
              <SpecimenTimeline order={activeOrder} />
              <Card>
                <CardHeader>
                  <CardTitle>Specimen workflow</CardTitle>
                  <CardDescription>
                    Advance the accession only after the physical specimen is verified.
                  </CardDescription>
                </CardHeader>
                <CardContent className="grid gap-3 md:grid-cols-4">
                  <WorkflowButton
                    icon={TestTube2}
                    title="Collect"
                    description="Drawn and labelled"
                    disabled={!canManageLab || activeOrder.status !== "requested"}
                    onClick={() => updateSpecimen(activeOrder, "collected")}
                  />
                  <WorkflowButton
                    icon={PackageCheck}
                    title="Receive"
                    description="Accessioned in lab"
                    disabled={!canManageLab || !["collected"].includes(activeOrder.status)}
                    onClick={() => updateSpecimen(activeOrder, "received")}
                  />
                  <WorkflowButton
                    icon={Play}
                    title="Start processing"
                    description="Analyzer run begins"
                    disabled={!canManageLab || !["in_lab"].includes(activeOrder.status)}
                    onClick={() => updateSpecimen(activeOrder, "processing")}
                  />
                  <WorkflowButton
                    icon={Microscope}
                    title="Enter results"
                    description="Open keyboard grid"
                    disabled={activeOrder.status === "cancelled"}
                    onClick={() => setTab("results")}
                  />
                </CardContent>
              </Card>
            </>
          ) : (
            <EmptyState
              icon={FlaskConical}
              title="No specimen selected"
              description="Choose an order from the queue to track collection and accessioning."
            />
          )}
        </TabsContent>

        <TabsContent value="results" className="space-y-4">
          {activeOrder ? (
            <>
              <OrderContextCard order={activeOrder} onOpenResults={() => setTab("specimens")} />
              <ResultEntryGrid
                order={activeOrder}
                canVerify={canManageLab && activeOrder.status !== "cancelled"}
                onSaveDraft={(rows, notes) => saveDraft(activeOrder, rows, notes)}
                onVerify={(rows, notes) => verifyResults(activeOrder, rows, notes)}
              />
            </>
          ) : (
            <EmptyState
              icon={Microscope}
              title="No order selected"
              description="Select a lab order before entering results."
            />
          )}
        </TabsContent>

        <TabsContent value="critical" className="space-y-4">
          <CriticalResultsPanel
            results={criticalResults}
            canAcknowledge={canManageLab}
            onOpenOrder={(summary) => {
              const order = orders.find((item) => item.id === summary.orderId);
              if (order) selectOrder(order, "results");
            }}
            onAcknowledge={acknowledgeCritical}
          />
        </TabsContent>

        <TabsContent value="history" className="space-y-4">
          <PatientHistoryPanel
            patients={patients}
            selectedPatientId={selectedPatientId}
            onPatientChange={setSelectedPatientId}
            orders={patientHistoryOrders}
            rows={historyRows}
            onOpenOrder={(order) => selectOrder(order, "results")}
          />
        </TabsContent>
      </Tabs>

      <ConfirmDialog
        open={Boolean(cancelTarget)}
        onOpenChange={(open) => {
          if (!open) setCancelTarget(null);
        }}
        title="Cancel laboratory order?"
        description={
          cancelTarget
            ? `${cancelTarget.orderNumber} for ${cancelTarget.patientName} will be removed from active LIS work queues. This should only be used for duplicate, incorrect, or clinically withdrawn orders.`
            : undefined
        }
        confirmLabel="Cancel order"
        destructive
        onConfirm={confirmCancel}
      />
    </>
  );
}

function PipelineBar({ orders }: { orders: LabOrder[] }) {
  const { t } = useI18n();
  const total = Math.max(1, orders.length);
  const segments = STATUS_OPTIONS.map((status) => ({
    ...status,
    count: orders.filter((order) => order.status === status.value).length,
  })).filter((segment) => segment.count > 0);

  return (
    <div className="space-y-3">
      <div className="flex h-3 overflow-hidden rounded-full bg-muted">
        {segments.map((segment) => (
          <div
            key={segment.value}
            className={cn(
              "h-full",
              segment.value === "requested" && "bg-warning",
              segment.value === "collected" && "bg-primary/60",
              segment.value === "in_lab" && "bg-primary",
              segment.value === "processing" && "bg-primary/80",
              segment.value === "result_pending" && "bg-warning/80",
              segment.value === "resulted" && "bg-success",
              segment.value === "cancelled" && "bg-muted-foreground/40",
            )}
            style={{ width: `${(segment.count / total) * 100}%` }}
            aria-label={`${t(LAB_STATUS_LABEL_KEY[segment.value])}: ${segment.count}`}
          />
        ))}
      </div>
      <div className="grid gap-2 sm:grid-cols-2 lg:grid-cols-4">
        {segments.map((segment) => (
          <div
            key={segment.value}
            className="flex items-center justify-between rounded-md border border-border px-3 py-2 text-xs"
          >
            <span className="text-muted-foreground">{t(LAB_STATUS_LABEL_KEY[segment.value])}</span>
            <span className="font-mono font-semibold">{segment.count}</span>
          </div>
        ))}
      </div>
    </div>
  );
}

function OrderContextCard({
  order,
  onOpenResults,
}: {
  order: LabOrder;
  onOpenResults: () => void;
}) {
  return (
    <Card>
      <CardContent className="grid gap-4 p-4 lg:grid-cols-[1.3fr_1fr_auto] lg:items-center">
        <div>
          <div className="flex flex-wrap items-center gap-2">
            <span className="font-mono text-xs font-semibold">{order.orderNumber}</span>
            <LabPriorityBadge priority={order.priority} />
            <LabOrderStatusBadge status={order.status} />
          </div>
          <p className="mt-2 text-sm font-semibold">{order.panelName}</p>
          <p className="text-xs text-muted-foreground">{order.clinicalNote ?? "No clinical note"}</p>
        </div>
        <div className="grid grid-cols-2 gap-3 text-xs">
          <Info label="Patient" value={`${order.patientName} / MRN ${order.patientMrn}`} />
          <Info label="Ordered by" value={order.orderedByName} />
          <Info label="Department" value={order.departmentName ?? "Unassigned"} />
          <Info label="Ordered" value={formatDateTime(order.requestedAt, "MMM d, h:mm a")} />
        </div>
        <Button variant="outline" onClick={onOpenResults}>
          Open linked view
        </Button>
      </CardContent>
    </Card>
  );
}

function WorkflowButton({
  icon: Icon,
  title,
  description,
  disabled,
  onClick,
}: {
  icon: typeof TestTube2;
  title: string;
  description: string;
  disabled?: boolean;
  onClick: () => void;
}) {
  return (
    <Button
      type="button"
      variant="outline"
      className="h-auto justify-start p-3 text-left"
      disabled={disabled}
      onClick={onClick}
    >
      <span className="flex h-9 w-9 items-center justify-center rounded-md bg-muted">
        <Icon className="h-4 w-4" />
      </span>
      <span className="flex flex-col">
        <span className="text-sm font-semibold">{title}</span>
        <span className="text-xs font-normal text-muted-foreground">{description}</span>
      </span>
    </Button>
  );
}

function CriticalResultsPanel({
  results,
  canAcknowledge,
  onOpenOrder,
  onAcknowledge,
}: {
  results: CriticalResultSummary[];
  canAcknowledge?: boolean;
  onOpenOrder: (summary: CriticalResultSummary) => void;
  onAcknowledge: (summary: CriticalResultSummary) => void;
}) {
  const columns = React.useMemo<Column<CriticalResultSummary>[]>(
    () => [
      {
        key: "patient",
        header: "Patient",
        cell: (summary) => (
          <button
            type="button"
            className="flex flex-col text-left hover:underline"
            onClick={() => onOpenOrder(summary)}
          >
            <span className="text-sm font-semibold">{summary.patientName}</span>
            <span className="text-xs text-muted-foreground">MRN {summary.patientMrn}</span>
          </button>
        ),
      },
      {
        key: "result",
        header: "Critical result",
        cell: (summary) => (
          <div className="flex flex-col gap-1">
            <span className="text-sm font-semibold">
              {summary.testName}: <span className="font-mono">{summary.value} {summary.unit ?? ""}</span>
            </span>
            <ResultFlagBadge flag={summary.flag} />
          </div>
        ),
      },
      {
        key: "provider",
        header: "Provider",
        responsive: "md",
        cell: (summary) => summary.orderingProviderName,
      },
      {
        key: "time",
        header: "Resulted",
        responsive: "lg",
        sortAccessor: (summary) => new Date(summary.resultedAt),
        cell: (summary) => (
          <span className="text-xs">{formatDateTime(summary.resultedAt, "MMM d, h:mm a")}</span>
        ),
      },
      {
        key: "status",
        header: "Review",
        cell: (summary) =>
          summary.acknowledged ? (
            <span className="inline-flex items-center gap-1 rounded-full border border-success/30 bg-success/10 px-2 py-1 text-xs text-success">
              <ClipboardCheck className="h-3 w-3" />
              Documented
            </span>
          ) : (
            <span className="inline-flex items-center gap-1 rounded-full border border-destructive/60 bg-destructive/10 px-2 py-1 text-xs font-semibold uppercase tracking-wide text-destructive ring-2 ring-destructive/20">
              <AlertTriangle className="h-3 w-3" />
              Call required
            </span>
          ),
      },
      {
        key: "actions",
        header: "",
        className: "text-right",
        cell: (summary) => (
          <div className="flex justify-end gap-1">
            <Button variant="outline" size="sm" onClick={() => onOpenOrder(summary)}>
              Open
            </Button>
            {!summary.acknowledged && canAcknowledge ? (
              <Button size="sm" onClick={() => onAcknowledge(summary)}>
                Document call
              </Button>
            ) : null}
          </div>
        ),
      },
    ],
    [canAcknowledge, onAcknowledge, onOpenOrder],
  );

  return (
    <Card>
      <CardHeader>
        <CardTitle>Critical-result review</CardTitle>
        <CardDescription>
          Critical values use icon, label, border weight, and text treatment so risk is not conveyed by color alone.
        </CardDescription>
      </CardHeader>
      <CardContent>
        <DataTable
          columns={columns}
          rows={results}
          rowKey={(summary) => `${summary.orderId}-${summary.testCode}`}
          density="compact"
          stickyHeader
          emptyTitle="No critical results awaiting review"
          emptyDescription="Critical results will remain here until provider notification is documented."
        />
      </CardContent>
    </Card>
  );
}

function PatientHistoryPanel({
  patients,
  selectedPatientId,
  onPatientChange,
  orders,
  rows,
  onOpenOrder,
}: {
  patients: Array<{ id: string; name: string; mrn: string }>;
  selectedPatientId: string;
  onPatientChange: (patientId: string) => void;
  orders: LabOrder[];
  rows: Array<LabResult & { order: LabOrder }>;
  onOpenOrder: (order: LabOrder) => void;
}) {
  const columns = React.useMemo<Column<LabResult & { order: LabOrder }>[]>(
    () => [
      {
        key: "date",
        header: "Date",
        sortAccessor: (row) => new Date(row.verifiedAt ?? row.enteredAt ?? row.order.requestedAt),
        cell: (row) => (
          <button
            type="button"
            className="flex flex-col text-left hover:underline"
            onClick={() => onOpenOrder(row.order)}
          >
            <span className="text-xs">{formatDateTime(row.verifiedAt ?? row.enteredAt ?? row.order.requestedAt, "MMM d, h:mm a")}</span>
            <span className="font-mono text-[11px] text-muted-foreground">{row.order.orderNumber}</span>
          </button>
        ),
      },
      {
        key: "panel",
        header: "Panel / test",
        cell: (row) => (
          <div className="flex flex-col">
            <span className="text-sm font-medium">{row.order.panelName}</span>
            <span className="text-xs text-muted-foreground">{row.testCode} - {row.testName}</span>
          </div>
        ),
      },
      {
        key: "value",
        header: "Value",
        cell: (row) => (
          <span className="font-mono text-sm">
            {row.value} {row.unit ?? ""}
          </span>
        ),
      },
      {
        key: "flag",
        header: "Flag",
        cell: (row) => <ResultFlagBadge flag={row.flag} />,
      },
      {
        key: "provider",
        header: "Ordered by",
        responsive: "md",
        cell: (row) => row.order.orderedByName,
      },
    ],
    [onOpenOrder],
  );

  return (
    <div className="grid gap-4 xl:grid-cols-[320px_minmax(0,1fr)]">
      <Card>
        <CardHeader>
          <CardTitle>Patient result history</CardTitle>
          <CardDescription>Longitudinal lab view for a selected patient.</CardDescription>
        </CardHeader>
        <CardContent className="space-y-3">
          <Select value={selectedPatientId} onValueChange={onPatientChange}>
            <SelectTrigger>
              <SelectValue placeholder="Select patient" />
            </SelectTrigger>
            <SelectContent>
              {patients.map((patient) => (
                <SelectItem key={patient.id} value={patient.id}>
                  {patient.name} - MRN {patient.mrn}
                </SelectItem>
              ))}
            </SelectContent>
          </Select>
          <div className="grid gap-2">
            {orders.map((order) => (
              <button
                key={order.id}
                type="button"
                className="rounded-md border border-border px-3 py-2 text-left text-xs hover:bg-accent"
                onClick={() => onOpenOrder(order)}
              >
                <div className="flex items-center justify-between gap-2">
                  <span className="font-mono font-semibold">{order.orderNumber}</span>
                  <LabOrderStatusBadge status={order.status} />
                </div>
                <p className="mt-1 font-medium">{order.panelName}</p>
                <p className="text-muted-foreground">{formatDateTime(order.requestedAt, "MMM d, h:mm a")}</p>
              </button>
            ))}
          </div>
        </CardContent>
      </Card>
      <DataTable
        columns={columns}
        rows={rows}
        rowKey={(row) => row.id}
        density="compact"
        stickyHeader
        emptyTitle="No released results for selected patient"
        emptyDescription="Verified results will appear here as soon as the LIS releases them."
      />
    </div>
  );
}

function Shortcut({ label, keys }: { label: string; keys: string }) {
  return (
    <div className="flex items-center justify-between rounded-md border border-border px-3 py-2">
      <span className="text-muted-foreground">{label}</span>
      <span className="font-mono font-semibold">{keys}</span>
    </div>
  );
}

function Info({ label, value }: { label: string; value: string }) {
  return (
    <div>
      <p className="text-[11px] uppercase tracking-wide text-muted-foreground">{label}</p>
      <p className="truncate font-medium">{value}</p>
    </div>
  );
}

function isOpenOrder(order: LabOrder): boolean {
  return order.status !== "resulted" && order.status !== "cancelled";
}

function hasCritical(order: LabOrder): boolean {
  return order.results.some((result) => result.flag === "critical_low" || result.flag === "critical_high");
}

function priorityRank(priority: LabPriority): number {
  if (priority === "stat") return 0;
  if (priority === "urgent") return 1;
  return 2;
}

function sortLabOrders(rows: LabOrder[], sort: SortState | null): LabOrder[] {
  if (!sort) return rows;
  const direction = sort.dir === "asc" ? 1 : -1;
  return [...rows].sort((a, b) => {
    const av = labOrderSortValue(a, sort.key);
    const bv = labOrderSortValue(b, sort.key);
    if (av < bv) return -1 * direction;
    if (av > bv) return 1 * direction;
    return 0;
  });
}

function labOrderSortValue(order: LabOrder, key: string): string | number {
  if (key === "order") return order.orderNumber;
  if (key === "patient") return order.patientName.toLowerCase();
  if (key === "priority") return priorityRank(order.priority);
  if (key === "status") return order.status;
  if (key === "requestedAt") return Date.parse(order.requestedAt);
  return order.orderNumber;
}
