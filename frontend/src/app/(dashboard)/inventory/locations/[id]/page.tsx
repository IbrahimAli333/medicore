"use client";

import { ArrowLeftRight, Boxes, CalendarClock, MapPin } from "lucide-react";
import Link from "next/link";
import { useParams } from "next/navigation";
import * as React from "react";

import { CapabilityGate } from "@/components/auth/capability-gate";
import { StatCard } from "@/components/dashboard/stat-card";
import { MovementTypeBadge, StockStatusBadge } from "@/components/inventory/inventory-badges";
import { Breadcrumbs } from "@/components/layout/breadcrumbs";
import { DataTable, type Column } from "@/components/shared/data-table";
import { ErrorState } from "@/components/shared/error-state";
import { FilterBar } from "@/components/shared/filter-bar";
import { PageHeader } from "@/components/shared/page-header";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { routes } from "@/config/routes";
import { useI18n, type TranslationKey } from "@/i18n";
import { getApiErrorMessage } from "@/lib/api/errors";
import {
  useInventoryLocation,
  useInventoryLocationStock,
  useInventoryMovements,
} from "@/lib/hooks/use-inventory";
import { useUrlState } from "@/lib/hooks/use-url-state";
import { formatCurrency, formatDate, formatDateTime } from "@/lib/utils/format";
import { type InventoryMovement, type InventoryStockLot, type InventoryStockStatus } from "@/types/inventory";

const STOCK_STATUS_OPTIONS: InventoryStockStatus[] = ["available", "quarantined", "expired", "depleted"];

function careSettingLabel(value: string, t: (key: TranslationKey) => string) {
  return t(`careSetting.${value}` as TranslationKey);
}

function locationTypeLabel(value: string, t: (key: TranslationKey) => string) {
  return t(`inventory.locationType.${value}` as TranslationKey);
}

export default function InventoryLocationDetailPage() {
  const { t } = useI18n();
  const params = useParams<{ id: string }>();
  const [filters, setFilters, resetFilters] = useUrlState({ status: "all", available: "true" });
  const [page, setPage] = React.useState(1);
  const locationQuery = useInventoryLocation(params.id);
  const stockQuery = useInventoryLocationStock(params.id, {
    page,
    pageSize: 25,
    status: filters.status === "all" ? undefined : (filters.status as InventoryStockStatus),
    availableOnly: filters.available === "all" ? undefined : filters.available === "true",
  });
  const movementsQuery = useInventoryMovements({ locationId: params.id, pageSize: 30 });
  const location = locationQuery.data;

  const stockColumns = React.useMemo<Column<InventoryStockLot>[]>(
    () => [
      {
        key: "item",
        header: t("pages.inventory.item"),
        cell: (lot) => (
          <Link href={routes.inventory.stockDetail(lot.id)} className="block min-w-0 hover:underline">
            <p className="truncate font-medium">{lot.itemName}</p>
            <p className="font-mono text-[11px] text-muted-foreground">{lot.itemCode}</p>
          </Link>
        ),
      },
      { key: "status", header: t("common.status"), cell: (lot) => <StockStatusBadge status={lot.status} /> },
      { key: "lot", header: t("pages.inventory.lotBatch"), responsive: "md", cell: (lot) => <span className="font-mono text-xs">{lot.lotNumber ?? lot.batchNumber ?? "-"}</span> },
      { key: "expiry", header: t("pages.inventory.expiration"), responsive: "lg", cell: (lot) => lot.expirationDate ? <span className="tabular-nums">{formatDate(lot.expirationDate)}</span> : "-" },
      { key: "qty", header: t("pages.inventory.available"), cell: (lot) => <span className="tabular-nums">{lot.quantityAvailable}</span> },
      { key: "value", header: t("pages.inventory.unitCost"), responsive: "lg", cell: (lot) => <span className="tabular-nums">{formatCurrency(lot.unitCost)}</span> },
    ],
    [t],
  );

  const movementColumns = React.useMemo<Column<InventoryMovement>[]>(
    () => [
      { key: "type", header: t("pages.inventory.movement"), cell: (movement) => <MovementTypeBadge type={movement.movementType} /> },
      { key: "qty", header: t("pages.inventory.quantity"), cell: (movement) => <span className="tabular-nums">{movement.quantity}</span> },
      { key: "source", header: t("pages.inventory.source"), responsive: "md", cell: (movement) => movement.sourceLocationName ?? movement.sourceDepartmentName ?? "-" },
      { key: "destination", header: t("pages.inventory.destination"), responsive: "md", cell: (movement) => movement.destinationLocationName ?? movement.destinationDepartmentName ?? "-" },
      { key: "reason", header: t("pages.inventory.reason"), responsive: "lg", cell: (movement) => movement.reason ?? movement.referenceType ?? "-" },
      { key: "at", header: t("pages.inventory.performedAt"), cell: (movement) => <span className="tabular-nums">{formatDateTime(movement.performedAt)}</span> },
    ],
    [t],
  );

  if (locationQuery.isError) {
    return <ErrorState description={getApiErrorMessage(locationQuery.error)} onRetry={() => locationQuery.refetch()} />;
  }

  return (
    <CapabilityGate capability="INVENTORY_VIEW">
      <Breadcrumbs
        items={[
          { label: t("common.home"), href: routes.dashboard },
          { label: t("pages.inventory.title"), href: routes.inventory.list },
          { label: t("pages.inventory.locations"), href: routes.inventory.locations },
          { label: location?.name ?? t("pages.inventory.location") },
        ]}
      />
      <PageHeader
        title={location?.name ?? t("pages.inventory.location")}
        description={
          location
            ? `${location.code} - ${location.departmentName ?? t("pages.inventory.centralStock")} - ${careSettingLabel(location.careSetting, t)}`
            : t("pages.inventory.locationDetailDesc")
        }
        actions={
          <div className="flex flex-wrap gap-2">
            <Button asChild variant="outline"><Link href={routes.inventory.locations}><MapPin className="h-4 w-4" /> {t("pages.inventory.locations")}</Link></Button>
            <Button asChild><Link href={`${routes.inventory.transfers}?to=${params.id}`}><ArrowLeftRight className="h-4 w-4" /> {t("pages.inventory.requestTransfer")}</Link></Button>
          </div>
        }
      />

      {location ? (
        <>
          <div className="grid gap-3 md:grid-cols-2 xl:grid-cols-4">
            <StatCard label={t("pages.inventory.locationType")} value={locationTypeLabel(location.locationType, t)} icon={MapPin} />
            <StatCard label={t("pages.inventory.available")} value={String(location.availableQuantity)} icon={Boxes} />
            <StatCard label={t("pages.inventory.stockValue")} value={formatCurrency(location.stockValue)} icon={Boxes} />
            <StatCard label={t("pages.inventory.lowExpiring")} value={`${location.lowStockCount} / ${location.expiringCount}`} icon={CalendarClock} />
          </div>

          <FilterBar
            sticky
            values={{ status: filters.status, available: filters.available }}
            onChange={(id, value) => setFilters({ [id]: value })}
            onReset={() => resetFilters()}
            filters={[
              { id: "status", label: t("common.status"), options: STOCK_STATUS_OPTIONS.map((status) => ({ value: status, label: status.replaceAll("_", " ") })) },
              { id: "available", label: t("pages.inventory.availableOnly"), options: [{ value: "true", label: t("pages.inventory.availableOnly") }, { value: "false", label: t("pages.inventory.allLots") }] },
            ]}
          />

          <Card>
            <CardHeader><CardTitle>{t("pages.inventory.stockByLocation")}</CardTitle></CardHeader>
            <CardContent>
              <DataTable
                columns={stockColumns}
                rows={stockQuery.data?.data ?? []}
                rowKey={(lot) => lot.id}
                density="compact"
                stickyHeader
                isLoading={stockQuery.isLoading}
                error={stockQuery.isError ? { message: getApiErrorMessage(stockQuery.error), onRetry: () => stockQuery.refetch() } : null}
                page={stockQuery.data?.page ?? page}
                pageSize={stockQuery.data?.pageSize ?? 25}
                total={stockQuery.data?.total ?? 0}
                onPageChange={setPage}
                emptyTitle={t("pages.inventory.noLocationStock")}
                emptyDescription={t("pages.inventory.noLocationStockDesc")}
              />
            </CardContent>
          </Card>

          <Card>
            <CardHeader><CardTitle>{t("pages.inventory.movementHistory")}</CardTitle></CardHeader>
            <CardContent>
              <DataTable
                columns={movementColumns}
                rows={movementsQuery.data?.data ?? []}
                rowKey={(movement) => movement.id}
                density="compact"
                stickyHeader
                isLoading={movementsQuery.isLoading}
                error={movementsQuery.isError ? { message: getApiErrorMessage(movementsQuery.error), onRetry: () => movementsQuery.refetch() } : null}
                emptyTitle={t("pages.inventory.noMovements")}
                emptyDescription={t("pages.inventory.noMovementsDesc")}
              />
            </CardContent>
          </Card>
        </>
      ) : null}
    </CapabilityGate>
  );
}
