"use client";

import { ArrowLeftRight, MinusCircle, PencilLine } from "lucide-react";
import Link from "next/link";
import { useParams } from "next/navigation";
import * as React from "react";

import { CapabilityGate } from "@/components/auth/capability-gate";
import { Breadcrumbs } from "@/components/layout/breadcrumbs";
import { MovementTypeBadge, StockStatusBadge } from "@/components/inventory/inventory-badges";
import { AdjustStockDialog, ConsumeStockDialog, TransferStockDialog } from "@/components/inventory/stock-workflow-dialogs";
import { DataTable, type Column } from "@/components/shared/data-table";
import { ErrorState } from "@/components/shared/error-state";
import { PageHeader } from "@/components/shared/page-header";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { routes } from "@/config/routes";
import { getApiErrorMessage } from "@/lib/api/errors";
import { hasCapability } from "@/lib/auth/permissions";
import { useDepartments } from "@/lib/hooks/use-departments";
import {
  useAdjustInventory,
  useConsumeInventory,
  useInventoryMovements,
  useInventoryStockLot,
  useTransferInventory,
} from "@/lib/hooks/use-inventory";
import { formatCurrency, formatDate, formatDateTime } from "@/lib/utils/format";
import { toastError, toastSaved } from "@/lib/utils/toast";
import { useAuthStore } from "@/store/auth-store";
import { type InventoryAdjustPayload, type InventoryConsumePayload, type InventoryMovement, type InventoryTransferPayload } from "@/types/inventory";

const movementColumns: Column<InventoryMovement>[] = [
  { key: "type", header: "Type", cell: (movement) => <MovementTypeBadge type={movement.movementType} /> },
  { key: "qty", header: "Qty", cell: (movement) => <span className="tabular-nums">{movement.quantity}</span> },
  { key: "dept", header: "Department", responsive: "md", cell: (movement) => movement.departmentName ?? movement.destinationDepartmentName ?? movement.sourceDepartmentName ?? "Central stock" },
  { key: "ref", header: "Reference", responsive: "lg", cell: (movement) => movement.referenceType ? `${movement.referenceType}:${movement.referenceId ?? "-"}` : "—" },
  { key: "by", header: "By", responsive: "lg", cell: (movement) => movement.performedByName ?? "—" },
  { key: "at", header: "At", cell: (movement) => <span className="tabular-nums">{formatDateTime(movement.performedAt)}</span> },
];

export default function InventoryStockDetailPage() {
  const params = useParams<{ id: string }>();
  const role = useAuthStore((state) => state.user?.role);
  const canManage = hasCapability(role, "INVENTORY_MANAGE");
  const stockQuery = useInventoryStockLot(params.id);
  const movementsQuery = useInventoryMovements({ stockLotId: params.id, pageSize: 50 });
  const departmentsQuery = useDepartments({ pageSize: 200, status: "active" });
  const adjustInventory = useAdjustInventory();
  const transferInventory = useTransferInventory();
  const consumeInventory = useConsumeInventory();
  const [adjustOpen, setAdjustOpen] = React.useState(false);
  const [transferOpen, setTransferOpen] = React.useState(false);
  const [consumeOpen, setConsumeOpen] = React.useState(false);
  const stockLot = stockQuery.data;

  async function submitAdjust(payload: InventoryAdjustPayload) {
    try {
      await adjustInventory.mutateAsync(payload);
      toastSaved("Stock adjusted");
      setAdjustOpen(false);
    } catch (error) {
      toastError("Couldn't adjust stock", getApiErrorMessage(error));
    }
  }

  async function submitTransfer(payload: InventoryTransferPayload) {
    try {
      await transferInventory.mutateAsync(payload);
      toastSaved("Stock transferred");
      setTransferOpen(false);
    } catch (error) {
      toastError("Couldn't transfer stock", getApiErrorMessage(error));
    }
  }

  async function submitConsume(payload: InventoryConsumePayload) {
    try {
      await consumeInventory.mutateAsync(payload);
      toastSaved("Inventory consumed");
      setConsumeOpen(false);
    } catch (error) {
      toastError("Couldn't consume inventory", getApiErrorMessage(error));
    }
  }

  if (stockQuery.isError) {
    return <ErrorState description={getApiErrorMessage(stockQuery.error)} onRetry={() => stockQuery.refetch()} />;
  }

  return (
    <CapabilityGate capability="INVENTORY_VIEW">
      <Breadcrumbs items={[{ label: "Home", href: routes.dashboard }, { label: "Inventory", href: routes.inventory.list }, { label: "Stock lot" }]} />
      <PageHeader
        title={stockLot?.itemName ?? "Stock lot"}
        description={stockLot ? `${stockLot.itemCode} · ${stockLot.departmentName ?? "Central stock"}` : "Inventory stock lot and movement history."}
        actions={
          canManage && stockLot ? (
            <div className="flex flex-wrap gap-2">
              <Button variant="outline" onClick={() => setAdjustOpen(true)}><PencilLine className="h-4 w-4" /> Adjust</Button>
              <Button variant="outline" onClick={() => setTransferOpen(true)}><ArrowLeftRight className="h-4 w-4" /> Transfer</Button>
              <Button onClick={() => setConsumeOpen(true)}><MinusCircle className="h-4 w-4" /> Consume</Button>
            </div>
          ) : undefined
        }
      />
      {stockLot ? (
        <div className="grid gap-4 lg:grid-cols-[1fr_360px]">
          <Card>
            <CardHeader><CardTitle>Movement history</CardTitle></CardHeader>
            <CardContent>
              <DataTable
                columns={movementColumns}
                rows={movementsQuery.data?.data ?? []}
                rowKey={(movement) => movement.id}
                density="compact"
                stickyHeader
                isLoading={movementsQuery.isLoading}
                error={movementsQuery.isError ? { message: getApiErrorMessage(movementsQuery.error), onRetry: () => movementsQuery.refetch() } : null}
                emptyTitle="No movement history"
                emptyDescription="Receipts, transfers, consumption, returns, and adjustments appear here."
              />
            </CardContent>
          </Card>
          <div className="space-y-4">
            <Card>
              <CardHeader><CardTitle>Lot Detail</CardTitle></CardHeader>
              <CardContent className="space-y-3 text-sm">
                <div className="flex items-center justify-between"><span className="text-muted-foreground">Status</span><StockStatusBadge status={stockLot.status} /></div>
                <div className="flex items-center justify-between"><span className="text-muted-foreground">Available</span><span className="tabular-nums">{stockLot.quantityAvailable}</span></div>
                <div className="flex items-center justify-between"><span className="text-muted-foreground">On hand</span><span className="tabular-nums">{stockLot.quantityOnHand}</span></div>
                <div className="flex items-center justify-between"><span className="text-muted-foreground">Reserved</span><span className="tabular-nums">{stockLot.quantityReserved}</span></div>
                <div className="flex items-center justify-between"><span className="text-muted-foreground">Unit cost</span><span className="tabular-nums">{formatCurrency(stockLot.unitCost)}</span></div>
                <div className="flex items-center justify-between"><span className="text-muted-foreground">Lot</span><span className="font-mono">{stockLot.lotNumber ?? "-"}</span></div>
                <div className="flex items-center justify-between"><span className="text-muted-foreground">Batch</span><span className="font-mono">{stockLot.batchNumber ?? "-"}</span></div>
                <div className="flex items-center justify-between"><span className="text-muted-foreground">Expires</span><span>{stockLot.expirationDate ? formatDate(stockLot.expirationDate) : "—"}</span></div>
                <div className="flex items-center justify-between"><span className="text-muted-foreground">Vendor</span><span>{stockLot.vendorName ?? "—"}</span></div>
                {stockLot.purchaseOrderId ? <Button variant="outline" asChild className="w-full"><Link href={routes.inventory.purchaseOrders}>Open purchase orders</Link></Button> : null}
              </CardContent>
            </Card>
          </div>
        </div>
      ) : null}
      <AdjustStockDialog open={adjustOpen} onOpenChange={setAdjustOpen} onConfirm={submitAdjust} loading={adjustInventory.isPending} stockLot={stockLot} />
      <TransferStockDialog open={transferOpen} onOpenChange={setTransferOpen} onConfirm={submitTransfer} loading={transferInventory.isPending} stockLot={stockLot} departments={departmentsQuery.data?.data ?? []} />
      <ConsumeStockDialog open={consumeOpen} onOpenChange={setConsumeOpen} onConfirm={submitConsume} loading={consumeInventory.isPending} stockLot={stockLot} />
    </CapabilityGate>
  );
}
