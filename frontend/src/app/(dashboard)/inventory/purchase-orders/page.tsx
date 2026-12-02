"use client";

import { CheckCircle2, PackageCheck, Plus, Send, XCircle } from "lucide-react";
import * as React from "react";

import { CapabilityGate } from "@/components/auth/capability-gate";
import { Breadcrumbs } from "@/components/layout/breadcrumbs";
import { PurchaseOrderDialog } from "@/components/inventory/purchase-order-dialog";
import { PurchaseOrderReceiveDialog } from "@/components/inventory/purchase-order-receive-dialog";
import { PurchaseOrderStatusBadge } from "@/components/inventory/inventory-badges";
import { ActiveFilterChips } from "@/components/shared/active-filter-chips";
import { ConfirmDialog } from "@/components/shared/confirm-dialog";
import { DataTable, type Column } from "@/components/shared/data-table";
import { FilterBar } from "@/components/shared/filter-bar";
import { PageHeader } from "@/components/shared/page-header";
import { RowActions, type RowAction } from "@/components/shared/row-actions";
import { Button } from "@/components/ui/button";
import { routes } from "@/config/routes";
import { getApiErrorMessage } from "@/lib/api/errors";
import { hasCapability } from "@/lib/auth/permissions";
import { useDepartments } from "@/lib/hooks/use-departments";
import {
  useApprovePurchaseOrder,
  useCancelPurchaseOrder,
  useCreatePurchaseOrder,
  useInventoryItems,
  useInventoryVendors,
  usePurchaseOrders,
  useReceivePurchaseOrder,
  useSubmitPurchaseOrder,
} from "@/lib/hooks/use-inventory";
import { useUrlState } from "@/lib/hooks/use-url-state";
import { formatCurrency, formatDateTime } from "@/lib/utils/format";
import { toastError, toastSaved } from "@/lib/utils/toast";
import { useAuthStore } from "@/store/auth-store";
import { type PurchaseOrder, type PurchaseOrderPayload, type PurchaseOrderReceivePayload, type PurchaseOrderStatus } from "@/types/inventory";

const STATUS_OPTIONS: Array<{ value: PurchaseOrderStatus; label: string }> = [
  { value: "draft", label: "Draft" },
  { value: "submitted", label: "Submitted" },
  { value: "approved", label: "Approved" },
  { value: "partially_received", label: "Partially received" },
  { value: "completed", label: "Completed" },
  { value: "cancelled", label: "Cancelled" },
];

export default function PurchaseOrdersPage() {
  const role = useAuthStore((state) => state.user?.role);
  const canManage = hasCapability(role, "INVENTORY_MANAGE");
  const [filters, setFilters, resetFilters] = useUrlState({ q: "", status: "all" });
  const [page, setPage] = React.useState(1);
  const [createOpen, setCreateOpen] = React.useState(false);
  const [receiveTarget, setReceiveTarget] = React.useState<PurchaseOrder | null>(null);
  const [cancelTarget, setCancelTarget] = React.useState<PurchaseOrder | null>(null);
  const ordersQuery = usePurchaseOrders({
    page,
    pageSize: 25,
    q: filters.q,
    status: filters.status === "all" ? undefined : (filters.status as PurchaseOrderStatus),
  });
  const vendorsQuery = useInventoryVendors({ pageSize: 200, isActive: true });
  const itemsQuery = useInventoryItems({ pageSize: 200, isActive: true });
  const departmentsQuery = useDepartments({ pageSize: 200, status: "active" });
  const createOrder = useCreatePurchaseOrder();
  const submitOrder = useSubmitPurchaseOrder();
  const approveOrder = useApprovePurchaseOrder();
  const receiveOrder = useReceivePurchaseOrder();
  const cancelOrder = useCancelPurchaseOrder();

  async function submitCreate(payload: PurchaseOrderPayload) {
    try {
      await createOrder.mutateAsync(payload);
      toastSaved("Purchase order created");
      setCreateOpen(false);
    } catch (error) {
      toastError("Couldn't create purchase order", getApiErrorMessage(error));
    }
  }

  const mutateStatus = React.useCallback(async (action: "submit" | "approve", order: PurchaseOrder) => {
    try {
      if (action === "submit") await submitOrder.mutateAsync(order.id);
      if (action === "approve") await approveOrder.mutateAsync(order.id);
      toastSaved(`Updated ${order.poNumber}`);
    } catch (error) {
      toastError("Couldn't update purchase order", getApiErrorMessage(error));
    }
  }, [approveOrder, submitOrder]);

  async function submitReceive(payload: PurchaseOrderReceivePayload) {
    if (!receiveTarget) return;
    try {
      await receiveOrder.mutateAsync({ id: receiveTarget.id, payload });
      toastSaved(`Received ${receiveTarget.poNumber}`);
      setReceiveTarget(null);
    } catch (error) {
      toastError("Couldn't receive purchase order", getApiErrorMessage(error));
    }
  }

  async function confirmCancel() {
    if (!cancelTarget) return;
    try {
      await cancelOrder.mutateAsync({ id: cancelTarget.id, reason: "Cancelled from purchase order worklist" });
      toastSaved(`Cancelled ${cancelTarget.poNumber}`);
      setCancelTarget(null);
    } catch (error) {
      toastError("Couldn't cancel purchase order", getApiErrorMessage(error));
    }
  }

  const columns = React.useMemo<Column<PurchaseOrder>[]>(
    () => [
      {
        key: "po",
        header: "PO",
        cell: (order) => (
          <div>
            <p className="font-mono text-sm">{order.poNumber}</p>
            <p className="text-[11px] text-muted-foreground">{order.lines.length} line{order.lines.length === 1 ? "" : "s"}</p>
          </div>
        ),
      },
      { key: "vendor", header: "Vendor", cell: (order) => <span className="font-medium">{order.vendorName}</span> },
      { key: "status", header: "Status", cell: (order) => <PurchaseOrderStatusBadge status={order.status} /> },
      { key: "total", header: "Total", cell: (order) => <span className="tabular-nums">{formatCurrency(order.subtotalAmount)}</span> },
      { key: "expected", header: "Expected", responsive: "md", cell: (order) => order.expectedAt ? formatDateTime(order.expectedAt) : "—" },
      {
        key: "actions",
        header: "",
        width: "48px",
        className: "text-right",
        cell: (order) => {
          const actions: (RowAction | "separator")[] = [];
          if (canManage && order.status === "draft") actions.push({ id: "submit", label: "Submit", icon: Send, onSelect: () => mutateStatus("submit", order) });
          if (canManage && order.status === "submitted") actions.push({ id: "approve", label: "Approve", icon: CheckCircle2, onSelect: () => mutateStatus("approve", order) });
          if (canManage && ["approved", "partially_received"].includes(order.status)) actions.push({ id: "receive", label: "Receive", icon: PackageCheck, onSelect: () => setReceiveTarget(order) });
          if (canManage && !["completed", "cancelled"].includes(order.status)) actions.push("separator", { id: "cancel", label: "Cancel", icon: XCircle, destructive: true, onSelect: () => setCancelTarget(order) });
          return <RowActions actions={actions} />;
        },
      },
    ],
    [canManage, mutateStatus],
  );

  const chips = [
    filters.q ? { id: "q", label: "Search", value: `"${filters.q}"`, onClear: () => setFilters({ q: "" }) } : null,
    filters.status !== "all" ? { id: "status", label: "Status", value: filters.status, onClear: () => setFilters({ status: "all" }) } : null,
  ].filter(Boolean);

  return (
    <CapabilityGate capability="INVENTORY_VIEW">
      <Breadcrumbs items={[{ label: "Home", href: routes.dashboard }, { label: "Inventory", href: routes.inventory.list }, { label: "Purchase orders" }]} />
      <PageHeader
        title="Purchase orders"
        description="Draft, submit, approve, receive, complete, and cancel vendor purchase orders."
        actions={canManage ? <Button onClick={() => setCreateOpen(true)}><Plus className="h-4 w-4" /> New PO</Button> : undefined}
      />
      <FilterBar
        sticky
        search={filters.q}
        onSearchChange={(value) => setFilters({ q: value })}
        searchPlaceholder="Search PO number or vendor"
        values={{ status: filters.status }}
        onChange={(id, value) => setFilters({ [id]: value })}
        onReset={() => resetFilters()}
        filters={[{ id: "status", label: "Status", options: STATUS_OPTIONS }]}
      />
      <ActiveFilterChips chips={chips} onClearAll={() => resetFilters()} />
      <DataTable
        columns={columns}
        rows={ordersQuery.data?.data ?? []}
        rowKey={(order) => order.id}
        density="compact"
        stickyHeader
        isLoading={ordersQuery.isLoading}
        error={ordersQuery.isError ? { message: getApiErrorMessage(ordersQuery.error), onRetry: () => ordersQuery.refetch() } : null}
        page={ordersQuery.data?.page ?? page}
        pageSize={ordersQuery.data?.pageSize ?? 25}
        total={ordersQuery.data?.total ?? 0}
        onPageChange={setPage}
        emptyTitle="No purchase orders found"
        emptyDescription="Create draft purchase orders from the inventory catalog and receive them into stock."
      />
      <PurchaseOrderDialog
        open={createOpen}
        onOpenChange={setCreateOpen}
        onConfirm={submitCreate}
        loading={createOrder.isPending}
        items={itemsQuery.data?.data ?? []}
        vendors={vendorsQuery.data?.data ?? []}
        departments={departmentsQuery.data?.data ?? []}
      />
      <PurchaseOrderReceiveDialog
        open={Boolean(receiveTarget)}
        onOpenChange={(open) => !open && setReceiveTarget(null)}
        onConfirm={submitReceive}
        loading={receiveOrder.isPending}
        order={receiveTarget}
        departments={departmentsQuery.data?.data ?? []}
      />
      <ConfirmDialog
        open={Boolean(cancelTarget)}
        onOpenChange={(open) => !open && setCancelTarget(null)}
        title="Cancel purchase order?"
        description={cancelTarget ? `${cancelTarget.poNumber} will leave the receiving queue.` : undefined}
        confirmLabel="Cancel PO"
        destructive
        onConfirm={confirmCancel}
      />
    </CapabilityGate>
  );
}
