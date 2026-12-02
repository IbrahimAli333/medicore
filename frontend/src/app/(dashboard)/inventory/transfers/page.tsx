"use client";

import { ArrowLeftRight, Eye, Plus, Send } from "lucide-react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import * as React from "react";

import { CapabilityGate } from "@/components/auth/capability-gate";
import { TransferStatusBadge } from "@/components/inventory/inventory-badges";
import { Breadcrumbs } from "@/components/layout/breadcrumbs";
import { ActiveFilterChips } from "@/components/shared/active-filter-chips";
import { DataTable, type Column } from "@/components/shared/data-table";
import { ErrorState } from "@/components/shared/error-state";
import { FilterBar } from "@/components/shared/filter-bar";
import { PageHeader } from "@/components/shared/page-header";
import { RowActions, type RowAction } from "@/components/shared/row-actions";
import { Button } from "@/components/ui/button";
import { Checkbox } from "@/components/ui/checkbox";
import { Dialog, DialogContent, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Textarea } from "@/components/ui/textarea";
import { routes } from "@/config/routes";
import { useI18n, type TranslationKey } from "@/i18n";
import { getApiErrorMessage } from "@/lib/api/errors";
import { hasCapability } from "@/lib/auth/permissions";
import {
  useCreateInventoryStockTransfer,
  useInventoryItems,
  useInventoryLocations,
  useInventoryStock,
  useInventoryTransfers,
} from "@/lib/hooks/use-inventory";
import { useUrlState } from "@/lib/hooks/use-url-state";
import { formatDate, formatDateTime } from "@/lib/utils/format";
import { toastError, toastSaved } from "@/lib/utils/toast";
import { useAuthStore } from "@/store/auth-store";
import {
  type InventoryStockLocation,
  type InventoryStockLot,
  type InventoryStockTransfer,
  type InventoryStockTransferPayload,
  type InventoryTransferStatus,
} from "@/types/inventory";

const TRANSFER_STATUSES: InventoryTransferStatus[] = [
  "draft",
  "requested",
  "approved",
  "in_transit",
  "completed",
  "rejected",
  "cancelled",
];

function transferStatusLabel(value: string, t: (key: TranslationKey) => string) {
  return t(`inventory.transferStatus.${value}` as TranslationKey);
}

function defaultPayload(toLocationId?: string | null): InventoryStockTransferPayload {
  return {
    fromLocationId: "",
    toLocationId: toLocationId ?? "",
    itemId: "",
    quantity: 1,
    reason: "",
    submit: true,
  };
}

function TransferDialog({
  open,
  onOpenChange,
  onConfirm,
  loading,
  locations,
  lots,
  items,
  initialToLocationId,
}: {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  onConfirm: (payload: InventoryStockTransferPayload) => void | Promise<void>;
  loading?: boolean;
  locations: InventoryStockLocation[];
  lots: InventoryStockLot[];
  items: Array<{ id: string; name: string; itemCode: string }>;
  initialToLocationId?: string | null;
}) {
  const { t } = useI18n();
  const [payload, setPayload] = React.useState<InventoryStockTransferPayload>(defaultPayload(initialToLocationId));

  React.useEffect(() => {
    if (open) setPayload(defaultPayload(initialToLocationId));
  }, [initialToLocationId, open]);

  const sourceLots = lots.filter((lot) => {
    if (payload.fromLocationId && lot.locationId !== payload.fromLocationId) return false;
    if (payload.itemId && lot.itemId !== payload.itemId) return false;
    return lot.quantityAvailable > 0;
  });

  function selectLot(value: string) {
    if (value === "none") {
      setPayload((current) => ({ ...current, stockLotId: undefined, lotNumber: undefined, batchNumber: undefined }));
      return;
    }
    const lot = lots.find((item) => item.id === value);
    setPayload((current) => ({
      ...current,
      stockLotId: value,
      itemId: lot?.itemId ?? current.itemId,
      lotNumber: lot?.lotNumber,
      batchNumber: lot?.batchNumber,
      quantity: Math.min(current.quantity, lot?.quantityAvailable ?? current.quantity),
    }));
  }

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="sm:max-w-2xl">
        <DialogHeader><DialogTitle>{t("pages.inventory.newTransfer")}</DialogTitle></DialogHeader>
        <div className="grid gap-3 md:grid-cols-2">
          <div className="space-y-1.5">
            <Label>{t("pages.inventory.fromLocation")}</Label>
            <Select value={payload.fromLocationId} onValueChange={(value) => setPayload((current) => ({ ...current, fromLocationId: value, stockLotId: undefined }))}>
              <SelectTrigger><SelectValue placeholder={t("pages.inventory.selectLocation")} /></SelectTrigger>
              <SelectContent>
                {locations.map((location) => <SelectItem key={location.id} value={location.id}>{location.name}</SelectItem>)}
              </SelectContent>
            </Select>
          </div>
          <div className="space-y-1.5">
            <Label>{t("pages.inventory.toLocation")}</Label>
            <Select value={payload.toLocationId} onValueChange={(value) => setPayload((current) => ({ ...current, toLocationId: value }))}>
              <SelectTrigger><SelectValue placeholder={t("pages.inventory.selectLocation")} /></SelectTrigger>
              <SelectContent>
                {locations.map((location) => <SelectItem key={location.id} value={location.id}>{location.name}</SelectItem>)}
              </SelectContent>
            </Select>
          </div>
          <div className="space-y-1.5">
            <Label>{t("pages.inventory.item")}</Label>
            <Select value={payload.itemId} onValueChange={(value) => setPayload((current) => ({ ...current, itemId: value, stockLotId: undefined }))}>
              <SelectTrigger><SelectValue placeholder={t("pages.inventory.selectItem")} /></SelectTrigger>
              <SelectContent>
                {items.map((item) => <SelectItem key={item.id} value={item.id}>{item.name} - {item.itemCode}</SelectItem>)}
              </SelectContent>
            </Select>
          </div>
          <div className="space-y-1.5">
            <Label>{t("pages.inventory.sourceLot")}</Label>
            <Select value={payload.stockLotId ?? "none"} onValueChange={selectLot}>
              <SelectTrigger><SelectValue /></SelectTrigger>
              <SelectContent>
                <SelectItem value="none">{t("pages.inventory.autoSelectLot")}</SelectItem>
                {sourceLots.map((lot) => (
                  <SelectItem key={lot.id} value={lot.id}>
                    {(lot.lotNumber ?? lot.batchNumber ?? lot.id.slice(0, 8))} - {lot.quantityAvailable} - {lot.expirationDate ? formatDate(lot.expirationDate) : t("common.noData")}
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>
          </div>
          <div className="space-y-1.5">
            <Label>{t("pages.inventory.quantity")}</Label>
            <Input type="number" min={0.01} step="0.01" value={payload.quantity} onChange={(event) => setPayload((current) => ({ ...current, quantity: Number(event.target.value) }))} />
          </div>
          <div className="flex items-end gap-2 rounded-md border border-border px-3 py-2">
            <Checkbox checked={payload.submit ?? false} onCheckedChange={(checked) => setPayload((current) => ({ ...current, submit: checked === true }))} />
            <div>
              <p className="text-sm font-medium">{t("pages.inventory.submitForApproval")}</p>
              <p className="text-xs text-muted-foreground">{t("pages.inventory.submitForApprovalDesc")}</p>
            </div>
          </div>
          <div className="space-y-1.5 md:col-span-2">
            <Label>{t("pages.inventory.reason")}</Label>
            <Textarea value={payload.reason} onChange={(event) => setPayload((current) => ({ ...current, reason: event.target.value }))} />
          </div>
          <div className="space-y-1.5 md:col-span-2">
            <Label>{t("pages.inventory.comments")}</Label>
            <Textarea value={payload.comments ?? ""} onChange={(event) => setPayload((current) => ({ ...current, comments: event.target.value }))} />
          </div>
        </div>
        <DialogFooter>
          <Button variant="ghost" onClick={() => onOpenChange(false)}>{t("common.cancel")}</Button>
          <Button
            disabled={!payload.fromLocationId || !payload.toLocationId || payload.fromLocationId === payload.toLocationId || !payload.itemId || payload.quantity <= 0 || !payload.reason.trim() || loading}
            loading={loading}
            onClick={() => onConfirm(payload)}
          >
            {payload.submit ? t("pages.inventory.requestTransfer") : t("common.save")}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}

export default function InventoryTransfersPage() {
  const { t } = useI18n();
  const router = useRouter();
  const role = useAuthStore((state) => state.user?.role);
  const canManage = hasCapability(role, "INVENTORY_MANAGE");
  const [filters, setFilters, resetFilters] = useUrlState({ status: "all", to: "all" });
  const [page, setPage] = React.useState(1);
  const [dialogOpen, setDialogOpen] = React.useState(false);
  const transfersQuery = useInventoryTransfers({
    page,
    pageSize: 25,
    status: filters.status === "all" ? undefined : (filters.status as InventoryTransferStatus),
    toLocationId: filters.to === "all" ? undefined : filters.to,
  });
  const locationsQuery = useInventoryLocations({ pageSize: 200, isActive: true });
  const itemsQuery = useInventoryItems({ pageSize: 200, isActive: true });
  const stockQuery = useInventoryStock({ pageSize: 200, availableOnly: true });
  const createTransfer = useCreateInventoryStockTransfer();

  async function submitTransfer(payload: InventoryStockTransferPayload) {
    try {
      const transfer = await createTransfer.mutateAsync(payload);
      toastSaved(payload.submit ? t("pages.inventory.transferRequested") : t("pages.inventory.transferCreated"));
      setDialogOpen(false);
      router.push(routes.inventory.transferDetail(transfer.id));
    } catch (error) {
      toastError(t("pages.inventory.transferSaveError"), getApiErrorMessage(error));
    }
  }

  const columns = React.useMemo<Column<InventoryStockTransfer>[]>(
    () => [
      {
        key: "transfer",
        header: t("pages.inventory.transfer"),
        cell: (transfer) => (
          <Link href={routes.inventory.transferDetail(transfer.id)} className="block min-w-0 hover:underline">
            <p className="font-mono text-xs font-medium">{transfer.transferNumber}</p>
            <p className="truncate text-xs text-muted-foreground">{transfer.itemName}</p>
          </Link>
        ),
      },
      { key: "status", header: t("common.status"), cell: (transfer) => <TransferStatusBadge status={transfer.status} /> },
      { key: "from", header: t("pages.inventory.fromLocation"), responsive: "md", cell: (transfer) => transfer.fromLocationName },
      { key: "to", header: t("pages.inventory.toLocation"), responsive: "md", cell: (transfer) => transfer.toLocationName },
      { key: "qty", header: t("pages.inventory.quantity"), cell: (transfer) => <span className="tabular-nums">{transfer.quantity}</span> },
      { key: "requested", header: t("pages.inventory.requested"), responsive: "lg", cell: (transfer) => transfer.requestedAt ? <span className="tabular-nums">{formatDateTime(transfer.requestedAt)}</span> : "-" },
      {
        key: "actions",
        header: "",
        width: "48px",
        className: "text-right",
        cell: (transfer) => {
          const actions: RowAction[] = [
            { id: "open", label: t("common.open"), icon: Eye, onSelect: () => router.push(routes.inventory.transferDetail(transfer.id)) },
          ];
          return <RowActions actions={actions} />;
        },
      },
    ],
    [router, t],
  );

  const chips = [
    filters.status !== "all" ? { id: "status", label: t("common.status"), value: transferStatusLabel(filters.status, t), onClear: () => setFilters({ status: "all" }) } : null,
    filters.to !== "all" ? { id: "to", label: t("pages.inventory.toLocation"), value: locationsQuery.data?.data.find((location) => location.id === filters.to)?.name ?? filters.to, onClear: () => setFilters({ to: "all" }) } : null,
  ].filter(Boolean);

  if (transfersQuery.isError) {
    return <ErrorState description={getApiErrorMessage(transfersQuery.error)} onRetry={() => transfersQuery.refetch()} />;
  }

  return (
    <CapabilityGate capability="INVENTORY_VIEW">
      <Breadcrumbs items={[{ label: t("common.home"), href: routes.dashboard }, { label: t("pages.inventory.title"), href: routes.inventory.list }, { label: t("pages.inventory.transfers") }]} />
      <PageHeader
        title={t("pages.inventory.transferRequests")}
        description={t("pages.inventory.transferRequestsDesc")}
        actions={
          canManage ? (
            <Button onClick={() => setDialogOpen(true)}><Plus className="h-4 w-4" /> {t("pages.inventory.newTransfer")}</Button>
          ) : (
            <Button onClick={() => setDialogOpen(true)} variant="outline"><Send className="h-4 w-4" /> {t("pages.inventory.requestTransfer")}</Button>
          )
        }
      />
      <FilterBar
        sticky
        values={{ status: filters.status, to: filters.to }}
        onChange={(id, value) => setFilters({ [id]: value })}
        onReset={() => resetFilters()}
        filters={[
          { id: "status", label: t("common.status"), options: TRANSFER_STATUSES.map((status) => ({ value: status, label: transferStatusLabel(status, t) })) },
          { id: "to", label: t("pages.inventory.toLocation"), options: (locationsQuery.data?.data ?? []).map((location) => ({ value: location.id, label: location.name })) },
        ]}
        trailing={<Button variant="ghost" size="sm" asChild><Link href={routes.inventory.locations}><ArrowLeftRight className="h-4 w-4" /> {t("pages.inventory.locations")}</Link></Button>}
      />
      <ActiveFilterChips chips={chips} onClearAll={() => resetFilters()} />
      <DataTable
        columns={columns}
        rows={transfersQuery.data?.data ?? []}
        rowKey={(transfer) => transfer.id}
        density="compact"
        stickyHeader
        isLoading={transfersQuery.isLoading}
        page={transfersQuery.data?.page ?? page}
        pageSize={transfersQuery.data?.pageSize ?? 25}
        total={transfersQuery.data?.total ?? 0}
        onPageChange={setPage}
        emptyTitle={t("pages.inventory.noTransfers")}
        emptyDescription={t("pages.inventory.noTransfersDesc")}
      />
      <TransferDialog
        open={dialogOpen}
        onOpenChange={setDialogOpen}
        onConfirm={submitTransfer}
        loading={createTransfer.isPending}
        locations={locationsQuery.data?.data ?? []}
        items={(itemsQuery.data?.data ?? []).map((item) => ({ id: item.id, name: item.name, itemCode: item.itemCode }))}
        lots={stockQuery.data?.data ?? []}
        initialToLocationId={filters.to === "all" ? undefined : filters.to}
      />
    </CapabilityGate>
  );
}
