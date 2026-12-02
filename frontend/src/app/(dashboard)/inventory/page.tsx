"use client";

import { AlertTriangle, ArrowLeftRight, Boxes, MapPin, PackageSearch, ShoppingCart, Truck } from "lucide-react";
import Link from "next/link";

import { CapabilityGate } from "@/components/auth/capability-gate";
import { StatCard } from "@/components/dashboard/stat-card";
import { Breadcrumbs } from "@/components/layout/breadcrumbs";
import { StockStatusBadge } from "@/components/inventory/inventory-badges";
import { DataTable, type Column } from "@/components/shared/data-table";
import { ErrorState } from "@/components/shared/error-state";
import { PageHeader } from "@/components/shared/page-header";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { routes } from "@/config/routes";
import { useI18n } from "@/i18n";
import { getApiErrorMessage } from "@/lib/api/errors";
import { useInventoryDashboard, useInventoryStock } from "@/lib/hooks/use-inventory";
import { formatCurrency, formatDate } from "@/lib/utils/format";
import { type ExpiringInventoryAlert, type LowStockAlert } from "@/types/inventory";

const lowStockColumns: Column<LowStockAlert>[] = [
  {
    key: "item",
    header: "Item",
    cell: (item) => (
      <div>
        <p className="font-medium">{item.itemName}</p>
        <p className="font-mono text-[11px] text-muted-foreground">{item.itemCode}</p>
      </div>
    ),
  },
  {
    key: "stock",
    header: "Stock",
    cell: (item) => (
      <span className="tabular-nums">
        {item.currentStock} / {item.lowStockThreshold} {item.unit ?? ""}
      </span>
    ),
  },
  { key: "reorder", header: "Reorder", responsive: "md", cell: (item) => <span className="tabular-nums">{item.reorderQuantity}</span> },
];

const expiringColumns: Column<ExpiringInventoryAlert>[] = [
  {
    key: "item",
    header: "Item",
    cell: (item) => (
      <Link href={routes.inventory.stockDetail(item.stockLotId)} className="hover:underline">
        <p className="font-medium">{item.itemName}</p>
        <p className="text-[11px] text-muted-foreground">{item.departmentName ?? "Central stock"}</p>
      </Link>
    ),
  },
  { key: "lot", header: "Lot", cell: (item) => <span className="font-mono text-xs">{item.lotNumber ?? item.batchNumber ?? "-"}</span> },
  { key: "expires", header: "Expires", cell: (item) => <span className="tabular-nums">{formatDate(item.expirationDate)}</span> },
  { key: "qty", header: "Available", cell: (item) => <span className="tabular-nums">{item.quantityAvailable}</span> },
];

export default function InventoryPage() {
  const { t } = useI18n();
  const dashboardQuery = useInventoryDashboard();
  const stockQuery = useInventoryStock({ page: 1, pageSize: 8, availableOnly: true });
  const dashboard = dashboardQuery.data;

  if (dashboardQuery.isError) {
    return <ErrorState description={getApiErrorMessage(dashboardQuery.error)} onRetry={() => dashboardQuery.refetch()} />;
  }

  return (
    <CapabilityGate capability="INVENTORY_VIEW">
      <Breadcrumbs items={[{ label: t("common.home"), href: routes.dashboard }, { label: t("pages.inventory.title") }]} />
      <PageHeader
        title={t("pages.inventory.title")}
        description={t("pages.inventory.description")}
        actions={
          <div className="flex flex-wrap gap-2">
            <Button asChild variant="outline"><Link href={routes.inventory.vendors}><Truck className="h-4 w-4" /> {t("common.vendors")}</Link></Button>
            <Button asChild variant="outline"><Link href={routes.inventory.locations}><MapPin className="h-4 w-4" /> {t("pages.inventory.locations")}</Link></Button>
            <Button asChild variant="outline"><Link href={routes.inventory.transfers}><ArrowLeftRight className="h-4 w-4" /> {t("pages.inventory.transfers")}</Link></Button>
            <Button asChild variant="outline"><Link href={routes.inventory.purchaseOrders}><ShoppingCart className="h-4 w-4" /> {t("common.purchaseOrders")}</Link></Button>
            <Button asChild><Link href={routes.inventory.catalog}><Boxes className="h-4 w-4" /> {t("common.catalog")}</Link></Button>
          </div>
        }
      />

      <div className="grid gap-3 md:grid-cols-2 xl:grid-cols-5">
        <StatCard label={t("pages.inventory.value")} value={formatCurrency(dashboard?.inventoryValue ?? 0)} icon={Boxes} />
        <StatCard label={t("pages.inventory.lowStock")} value={String(dashboard?.lowStockCount ?? 0)} icon={AlertTriangle} />
        <StatCard label={t("pages.inventory.expiring")} value={String(dashboard?.expiringCount ?? 0)} icon={PackageSearch} />
        <StatCard label={t("pages.inventory.openPOs")} value={String(dashboard?.openPurchaseOrders ?? 0)} icon={ShoppingCart} />
        <StatCard label={t("pages.inventory.usage30d")} value={String(dashboard?.usage30d ?? 0)} icon={Truck} />
      </div>

      {dashboard && dashboard.lowStockCount > 0 ? (
        <Card className="border-2 border-warning/50 bg-warning/5">
          <CardContent className="flex items-center gap-3 p-4">
            <AlertTriangle className="h-5 w-5 text-warning" />
            <div>
              <p className="text-sm font-semibold">{dashboard.lowStockCount} inventory item{dashboard.lowStockCount === 1 ? "" : "s"} below threshold</p>
              <p className="text-xs text-muted-foreground">Review reorder quantities before department allocation or clinical consumption is blocked.</p>
            </div>
            <Button asChild size="sm" className="ml-auto"><Link href={routes.inventory.catalog + "?low=true"}>{t("common.review")}</Link></Button>
          </CardContent>
        </Card>
      ) : null}

      <div className="grid gap-4 xl:grid-cols-2">
        <Card>
          <CardHeader><CardTitle>{t("pages.inventory.lowStockAlerts")}</CardTitle></CardHeader>
          <CardContent>
            <DataTable
              columns={lowStockColumns}
              rows={dashboard?.lowStockAlerts ?? []}
              rowKey={(row) => row.itemId}
              density="compact"
              isLoading={dashboardQuery.isLoading}
              emptyTitle={t("pages.inventory.noLowStock")}
              emptyDescription={t("pages.inventory.noLowStockDesc")}
            />
          </CardContent>
        </Card>
        <Card>
          <CardHeader><CardTitle>{t("pages.inventory.expiringInventory")}</CardTitle></CardHeader>
          <CardContent>
            <DataTable
              columns={expiringColumns}
              rows={dashboard?.expiringInventory ?? []}
              rowKey={(row) => row.stockLotId}
              density="compact"
              isLoading={dashboardQuery.isLoading}
              emptyTitle={t("pages.inventory.noExpiring")}
              emptyDescription={t("pages.inventory.noExpiringDesc")}
            />
          </CardContent>
        </Card>
      </div>

      <Card>
        <CardHeader><CardTitle>{t("pages.inventory.currentLots")}</CardTitle></CardHeader>
        <CardContent>
          <DataTable
            columns={[
              { key: "item", header: "Item", cell: (lot) => <Link href={routes.inventory.stockDetail(lot.id)} className="font-medium hover:underline">{lot.itemName}</Link> },
              { key: "status", header: "Status", cell: (lot) => <StockStatusBadge status={lot.status} /> },
              { key: "lot", header: "Lot", responsive: "md", cell: (lot) => <span className="font-mono text-xs">{lot.lotNumber ?? lot.batchNumber ?? "-"}</span> },
              { key: "location", header: "Location", responsive: "lg", cell: (lot) => lot.locationName ?? lot.departmentName ?? "Central stock" },
              { key: "qty", header: "Available", cell: (lot) => <span className="tabular-nums">{lot.quantityAvailable}</span> },
            ]}
            rows={stockQuery.data?.data ?? []}
            rowKey={(row) => row.id}
            density="compact"
            isLoading={stockQuery.isLoading}
            error={stockQuery.isError ? { message: getApiErrorMessage(stockQuery.error), onRetry: () => stockQuery.refetch() } : null}
          />
        </CardContent>
      </Card>
    </CapabilityGate>
  );
}
