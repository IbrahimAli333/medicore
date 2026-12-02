"use client";

import { PackagePlus, SlidersHorizontal, Trash2 } from "lucide-react";
import Link from "next/link";
import * as React from "react";

import { CapabilityGate } from "@/components/auth/capability-gate";
import { Breadcrumbs } from "@/components/layout/breadcrumbs";
import { InventoryItemDialog } from "@/components/inventory/inventory-item-dialog";
import { InventoryItemTypeBadge } from "@/components/inventory/inventory-badges";
import { ReceiveInventoryDialog } from "@/components/inventory/stock-workflow-dialogs";
import { ActiveFilterChips } from "@/components/shared/active-filter-chips";
import { ConfirmDialog } from "@/components/shared/confirm-dialog";
import { DataTable, type Column } from "@/components/shared/data-table";
import { FilterBar } from "@/components/shared/filter-bar";
import { PageHeader } from "@/components/shared/page-header";
import { RowActions, type RowAction } from "@/components/shared/row-actions";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { routes } from "@/config/routes";
import { getApiErrorMessage } from "@/lib/api/errors";
import { hasCapability } from "@/lib/auth/permissions";
import {
  useCreateInventoryItem,
  useDeactivateInventoryItem,
  useInventoryCategories,
  useInventoryDepartmentOptions,
  useInventoryItems,
  useInventoryUnits,
  useInventoryVendors,
  useReceiveInventory,
} from "@/lib/hooks/use-inventory";
import { useUrlState } from "@/lib/hooks/use-url-state";
import { toastError, toastSaved } from "@/lib/utils/toast";
import { useAuthStore } from "@/store/auth-store";
import { type InventoryItem, type InventoryItemPayload, type InventoryItemType, type InventoryReceivePayload } from "@/types/inventory";

const TYPE_OPTIONS: Array<{ value: InventoryItemType; label: string }> = [
  { value: "medication", label: "Medication" },
  { value: "consumable", label: "Consumable" },
  { value: "equipment", label: "Equipment" },
  { value: "supply", label: "Supply" },
];

export default function InventoryCatalogPage() {
  const role = useAuthStore((state) => state.user?.role);
  const canManage = hasCapability(role, "INVENTORY_MANAGE");
  const [filters, setFilters, resetFilters] = useUrlState({ q: "", type: "all", active: "true", low: "all" });
  const [page, setPage] = React.useState(1);
  const [createOpen, setCreateOpen] = React.useState(false);
  const [receiveTarget, setReceiveTarget] = React.useState<InventoryItem | null>(null);
  const [deactivateTarget, setDeactivateTarget] = React.useState<InventoryItem | null>(null);
  const itemsQuery = useInventoryItems({
    page,
    pageSize: 25,
    q: filters.q,
    itemType: filters.type === "all" ? undefined : (filters.type as InventoryItemType),
    isActive: filters.active === "all" ? undefined : filters.active === "true",
    lowStock: filters.low === "all" ? undefined : filters.low === "true",
  });
  const categoriesQuery = useInventoryCategories();
  const unitsQuery = useInventoryUnits();
  const vendorsQuery = useInventoryVendors({ pageSize: 200, isActive: true });
  const departmentsQuery = useInventoryDepartmentOptions();
  const createItem = useCreateInventoryItem();
  const deactivateItem = useDeactivateInventoryItem();
  const receiveInventory = useReceiveInventory();
  const rows = itemsQuery.data?.data ?? [];

  async function submitCreate(payload: InventoryItemPayload) {
    try {
      await createItem.mutateAsync(payload);
      toastSaved(`Created ${payload.name}`);
      setCreateOpen(false);
    } catch (error) {
      toastError("Couldn't create item", getApiErrorMessage(error));
    }
  }

  async function submitReceive(payload: InventoryReceivePayload) {
    try {
      await receiveInventory.mutateAsync(payload);
      toastSaved("Inventory received");
      setReceiveTarget(null);
    } catch (error) {
      toastError("Couldn't receive inventory", getApiErrorMessage(error));
    }
  }

  async function confirmDeactivate() {
    if (!deactivateTarget) return;
    try {
      await deactivateItem.mutateAsync(deactivateTarget.id);
      toastSaved(`Deactivated ${deactivateTarget.name}`);
      setDeactivateTarget(null);
    } catch (error) {
      toastError("Couldn't deactivate item", getApiErrorMessage(error));
    }
  }

  const columns = React.useMemo<Column<InventoryItem>[]>(
    () => [
      {
        key: "item",
        header: "Item",
        cell: (item) => (
          <div className="min-w-0">
            <p className="truncate font-medium">{item.name}</p>
            <p className="font-mono text-[11px] text-muted-foreground">{item.itemCode}</p>
          </div>
        ),
      },
      { key: "type", header: "Type", cell: (item) => <InventoryItemTypeBadge type={item.itemType} /> },
      { key: "stock", header: "Stock", cell: (item) => <span className="tabular-nums">{item.currentStock - item.reservedStock}</span> },
      {
        key: "threshold",
        header: "Threshold",
        responsive: "md",
        cell: (item) => (
          <span className={item.currentStock <= item.lowStockThreshold ? "font-semibold text-warning" : "tabular-nums"}>
            {item.lowStockThreshold}
          </span>
        ),
      },
      { key: "vendor", header: "Vendor", responsive: "lg", cell: (item) => item.preferredVendorName ?? "—" },
      {
        key: "flags",
        header: "Flags",
        cell: (item) => (
          <div className="flex flex-wrap gap-1">
            {item.trackExpiration ? <Badge variant="warning">Expires</Badge> : null}
            {item.chargeable ? <Badge variant="default">Billable</Badge> : null}
            {!item.trackExpiration && !item.chargeable ? <Badge variant="muted">Standard</Badge> : null}
          </div>
        ),
      },
      {
        key: "actions",
        header: "",
        width: "48px",
        className: "text-right",
        cell: (item) => {
          const actions: (RowAction | "separator")[] = [
            { id: "receive", label: "Receive stock", icon: PackagePlus, disabled: !canManage, onSelect: () => setReceiveTarget(item) },
          ];
          if (canManage && item.isActive) {
            actions.push("separator", { id: "deactivate", label: "Deactivate", icon: Trash2, destructive: true, onSelect: () => setDeactivateTarget(item) });
          }
          return <RowActions actions={actions} />;
        },
      },
    ],
    [canManage],
  );

  const chips = [
    filters.q ? { id: "q", label: "Search", value: `"${filters.q}"`, onClear: () => setFilters({ q: "" }) } : null,
    filters.type !== "all" ? { id: "type", label: "Type", value: filters.type, onClear: () => setFilters({ type: "all" }) } : null,
    filters.low !== "all" ? { id: "low", label: "Low stock", value: "Yes", onClear: () => setFilters({ low: "all" }) } : null,
  ].filter(Boolean);

  return (
    <CapabilityGate capability="INVENTORY_VIEW">
      <Breadcrumbs items={[{ label: "Home", href: routes.dashboard }, { label: "Inventory", href: routes.inventory.list }, { label: "Catalog" }]} />
      <PageHeader
        title="Inventory catalog"
        description="Supplies, medications, consumables, equipment, SKU/barcode metadata, thresholds, units, and vendors."
        actions={
          canManage ? (
            <Button onClick={() => setCreateOpen(true)}><PackagePlus className="h-4 w-4" /> New item</Button>
          ) : undefined
        }
      />
      <FilterBar
        sticky
        search={filters.q}
        onSearchChange={(value) => setFilters({ q: value })}
        searchPlaceholder="Search item, SKU, barcode, vendor, billing code"
        values={{ type: filters.type, active: filters.active, low: filters.low }}
        onChange={(id, value) => setFilters({ [id]: value })}
        onReset={() => resetFilters()}
        filters={[
          { id: "type", label: "Type", options: TYPE_OPTIONS },
          { id: "active", label: "Status", options: [{ value: "true", label: "Active" }, { value: "false", label: "Inactive" }] },
          { id: "low", label: "Low stock", options: [{ value: "true", label: "Low stock" }] },
        ]}
        trailing={<Button variant="ghost" size="sm" asChild><Link href={routes.inventory.list}><SlidersHorizontal className="h-4 w-4" /> Dashboard</Link></Button>}
      />
      <ActiveFilterChips chips={chips} onClearAll={() => resetFilters()} />
      <DataTable
        columns={columns}
        rows={rows}
        rowKey={(item) => item.id}
        density="compact"
        stickyHeader
        isLoading={itemsQuery.isLoading}
        error={itemsQuery.isError ? { message: getApiErrorMessage(itemsQuery.error), onRetry: () => itemsQuery.refetch() } : null}
        page={itemsQuery.data?.page ?? page}
        pageSize={itemsQuery.data?.pageSize ?? 25}
        total={itemsQuery.data?.total ?? 0}
        onPageChange={setPage}
        emptyTitle="No inventory items found"
        emptyDescription="Create supply, medication, consumable, or equipment catalog rows before receiving stock."
      />
      <InventoryItemDialog
        open={createOpen}
        onOpenChange={setCreateOpen}
        onConfirm={submitCreate}
        loading={createItem.isPending}
        categories={categoriesQuery.data?.data ?? []}
        units={unitsQuery.data?.data ?? []}
        vendors={vendorsQuery.data?.data ?? []}
      />
      <ReceiveInventoryDialog
        open={Boolean(receiveTarget)}
        onOpenChange={(open) => !open && setReceiveTarget(null)}
        onConfirm={submitReceive}
        loading={receiveInventory.isPending}
        itemId={receiveTarget?.id}
        items={receiveTarget ? [receiveTarget] : rows}
        vendors={vendorsQuery.data?.data ?? []}
        departments={departmentsQuery.data ?? []}
      />
      <ConfirmDialog
        open={Boolean(deactivateTarget)}
        onOpenChange={(open) => !open && setDeactivateTarget(null)}
        title="Deactivate inventory item?"
        description={deactivateTarget ? `${deactivateTarget.name} will no longer be used for new inventory workflows.` : undefined}
        confirmLabel="Deactivate"
        destructive
        onConfirm={confirmDeactivate}
      />
    </CapabilityGate>
  );
}
