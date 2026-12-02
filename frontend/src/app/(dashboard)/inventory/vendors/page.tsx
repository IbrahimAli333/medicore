"use client";

import { Plus, Truck } from "lucide-react";
import * as React from "react";

import { CapabilityGate } from "@/components/auth/capability-gate";
import { Breadcrumbs } from "@/components/layout/breadcrumbs";
import { VendorDialog } from "@/components/inventory/vendor-dialog";
import { ActiveFilterChips } from "@/components/shared/active-filter-chips";
import { DataTable, type Column } from "@/components/shared/data-table";
import { FilterBar } from "@/components/shared/filter-bar";
import { PageHeader } from "@/components/shared/page-header";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { routes } from "@/config/routes";
import { getApiErrorMessage } from "@/lib/api/errors";
import { hasCapability } from "@/lib/auth/permissions";
import { useCreateInventoryVendor, useInventoryVendors } from "@/lib/hooks/use-inventory";
import { useUrlState } from "@/lib/hooks/use-url-state";
import { toastError, toastSaved } from "@/lib/utils/toast";
import { useAuthStore } from "@/store/auth-store";
import { type InventoryVendor, type InventoryVendorPayload } from "@/types/inventory";

export default function InventoryVendorsPage() {
  const role = useAuthStore((state) => state.user?.role);
  const canManage = hasCapability(role, "INVENTORY_MANAGE");
  const [filters, setFilters, resetFilters] = useUrlState({ q: "", active: "true" });
  const [page, setPage] = React.useState(1);
  const [createOpen, setCreateOpen] = React.useState(false);
  const vendorsQuery = useInventoryVendors({
    page,
    pageSize: 25,
    q: filters.q,
    isActive: filters.active === "all" ? undefined : filters.active === "true",
  });
  const createVendor = useCreateInventoryVendor();

  async function submitVendor(payload: InventoryVendorPayload) {
    try {
      await createVendor.mutateAsync(payload);
      toastSaved(`Created ${payload.name}`);
      setCreateOpen(false);
    } catch (error) {
      toastError("Couldn't create vendor", getApiErrorMessage(error));
    }
  }

  const columns: Column<InventoryVendor>[] = [
    {
      key: "vendor",
      header: "Vendor",
      cell: (vendor) => (
        <div>
          <p className="font-medium">{vendor.name}</p>
          <p className="font-mono text-[11px] text-muted-foreground">{vendor.code}</p>
        </div>
      ),
    },
    { key: "contact", header: "Contact", cell: (vendor) => vendor.contactName ?? "—" },
    { key: "email", header: "Email", responsive: "md", cell: (vendor) => vendor.email ?? "—" },
    { key: "phone", header: "Phone", responsive: "md", cell: (vendor) => vendor.phone ?? "—" },
    { key: "lead", header: "Lead", responsive: "lg", cell: (vendor) => <span className="tabular-nums">{vendor.leadTimeDays}d</span> },
    { key: "status", header: "Status", cell: (vendor) => <Badge variant={vendor.isActive ? "success" : "muted"}>{vendor.isActive ? "Active" : "Inactive"}</Badge> },
  ];

  const chips = [
    filters.q ? { id: "q", label: "Search", value: `"${filters.q}"`, onClear: () => setFilters({ q: "" }) } : null,
    filters.active !== "all" ? { id: "active", label: "Status", value: filters.active === "true" ? "Active" : "Inactive", onClear: () => setFilters({ active: "all" }) } : null,
  ].filter(Boolean);

  return (
    <CapabilityGate capability="INVENTORY_VIEW">
      <Breadcrumbs items={[{ label: "Home", href: routes.dashboard }, { label: "Inventory", href: routes.inventory.list }, { label: "Vendors" }]} />
      <PageHeader
        title="Vendors"
        description="Supply-chain vendor directory for purchasing, receiving, lead-time, and quality tracking."
        actions={canManage ? <Button onClick={() => setCreateOpen(true)}><Plus className="h-4 w-4" /> New vendor</Button> : undefined}
      />
      <FilterBar
        sticky
        search={filters.q}
        onSearchChange={(value) => setFilters({ q: value })}
        searchPlaceholder="Search vendor, code, email, phone"
        values={{ active: filters.active }}
        onChange={(id, value) => setFilters({ [id]: value })}
        onReset={() => resetFilters()}
        filters={[{ id: "active", label: "Status", options: [{ value: "true", label: "Active" }, { value: "false", label: "Inactive" }] }]}
      />
      <ActiveFilterChips chips={chips} onClearAll={() => resetFilters()} />
      <DataTable
        columns={columns}
        rows={vendorsQuery.data?.data ?? []}
        rowKey={(vendor) => vendor.id}
        density="compact"
        stickyHeader
        isLoading={vendorsQuery.isLoading}
        error={vendorsQuery.isError ? { message: getApiErrorMessage(vendorsQuery.error), onRetry: () => vendorsQuery.refetch() } : null}
        page={vendorsQuery.data?.page ?? page}
        pageSize={vendorsQuery.data?.pageSize ?? 25}
        total={vendorsQuery.data?.total ?? 0}
        onPageChange={setPage}
        emptyTitle="No vendors found"
        emptyDescription="Create a vendor before building purchase orders."
        footerLeft={<span className="inline-flex items-center gap-1"><Truck className="h-3.5 w-3.5" /> Vendor metrics feed the inventory dashboard.</span>}
      />
      <VendorDialog open={createOpen} onOpenChange={setCreateOpen} onConfirm={submitVendor} loading={createVendor.isPending} />
    </CapabilityGate>
  );
}
