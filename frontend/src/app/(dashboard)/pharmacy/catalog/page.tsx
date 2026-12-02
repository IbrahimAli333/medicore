"use client";

import { Pill, Plus, Trash2 } from "lucide-react";
import * as React from "react";

import {
  ControlledSubstanceBadge,
  HighAlertMedicationBadge,
} from "@/components/pharmacy/pharmacy-badges";
import { MedicationCatalogDialog } from "@/components/pharmacy/medication-catalog-dialog";
import { Breadcrumbs } from "@/components/layout/breadcrumbs";
import { ActiveFilterChips } from "@/components/shared/active-filter-chips";
import { ConfirmDialog } from "@/components/shared/confirm-dialog";
import { DataTable, type Column } from "@/components/shared/data-table";
import { FilterBar } from "@/components/shared/filter-bar";
import { PageHeader } from "@/components/shared/page-header";
import { RowActions, type RowAction } from "@/components/shared/row-actions";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { routes } from "@/config/routes";
import { getApiErrorMessage } from "@/lib/api/errors";
import { hasCapability } from "@/lib/auth/permissions";
import {
  useCreateMedicationCatalogItem,
  useDeactivateMedicationCatalogItem,
  useMedicationCatalog,
} from "@/lib/hooks/use-pharmacy";
import { useUrlState } from "@/lib/hooks/use-url-state";
import { toastError, toastSaved } from "@/lib/utils/toast";
import { useAuthStore } from "@/store/auth-store";
import { type MedicationCatalogItem, type MedicationCatalogPayload } from "@/types/pharmacy";

export default function PharmacyCatalogPage() {
  const userRole = useAuthStore((state) => state.user?.role);
  const canManage = hasCapability(userRole, "PHARMACY_MANAGE");
  const [filters, setFilters, resetFilters] = useUrlState({
    q: "",
    active: "true",
    controlled: "all",
  });
  const [page, setPage] = React.useState(1);
  const [createOpen, setCreateOpen] = React.useState(false);
  const [deactivateTarget, setDeactivateTarget] = React.useState<MedicationCatalogItem | null>(null);
  const catalogQuery = useMedicationCatalog({
    page,
    pageSize: 25,
    q: filters.q,
    isActive: filters.active === "all" ? undefined : filters.active === "true",
    controlledSubstance: filters.controlled === "all" ? undefined : filters.controlled === "yes",
  });
  const createCatalogItem = useCreateMedicationCatalogItem();
  const deactivate = useDeactivateMedicationCatalogItem();
  const rows = catalogQuery.data?.data ?? [];

  async function createMedication(payload: MedicationCatalogPayload) {
    try {
      await createCatalogItem.mutateAsync(payload);
      toastSaved(`Created ${payload.name}`);
      setCreateOpen(false);
    } catch (error) {
      toastError("Couldn't create medication", getApiErrorMessage(error));
    }
  }

  async function confirmDeactivate() {
    if (!deactivateTarget) return;
    try {
      await deactivate.mutateAsync(deactivateTarget.id);
      toastSaved(`Deactivated ${deactivateTarget.name}`);
      setDeactivateTarget(null);
    } catch (error) {
      toastError("Couldn't deactivate medication", getApiErrorMessage(error));
    }
  }

  const columns = React.useMemo<Column<MedicationCatalogItem>[]>(
    () => [
      {
        key: "name",
        header: "Medication",
        cell: (item) => (
          <div className="min-w-0">
            <p className="truncate text-sm font-medium">{item.name}</p>
            <p className="text-[11px] text-muted-foreground">{item.genericName ?? item.brandName ?? item.code}</p>
          </div>
        ),
      },
      { key: "strength", header: "Strength", cell: (item) => <span className="text-sm">{item.strength}</span> },
      { key: "form", header: "Form", responsive: "md", cell: (item) => <span className="text-sm">{item.form}</span> },
      { key: "route", header: "Route", responsive: "md", cell: (item) => <span className="text-sm">{item.route}</span> },
      {
        key: "class",
        header: "Class",
        responsive: "lg",
        cell: (item) => <span className="text-sm">{item.therapeuticClass ?? "—"}</span>,
      },
      {
        key: "flags",
        header: "Flags",
        cell: (item) => (
          <div className="flex flex-wrap gap-1">
            {item.controlledSubstance ? <ControlledSubstanceBadge schedule={item.controlledSchedule} /> : null}
            {item.highAlert ? <HighAlertMedicationBadge /> : null}
            {!item.controlledSubstance && !item.highAlert ? <Badge variant="muted">Standard</Badge> : null}
          </div>
        ),
      },
      {
        key: "status",
        header: "Status",
        width: "100px",
        cell: (item) => <Badge variant={item.isActive ? "success" : "muted"}>{item.isActive ? "Active" : "Inactive"}</Badge>,
      },
      {
        key: "actions",
        header: "",
        width: "48px",
        className: "text-right",
        cell: (item) => {
          const actions: (RowAction | "separator")[] = [];
          if (canManage && item.isActive) {
            actions.push({
              id: "deactivate",
              label: "Deactivate",
              icon: Trash2,
              destructive: true,
              onSelect: () => setDeactivateTarget(item),
            });
          }
          return <RowActions actions={actions} />;
        },
      },
    ],
    [canManage],
  );

  const chips = [
    filters.q ? { id: "q", label: "Search", value: `"${filters.q}"`, onClear: () => setFilters({ q: "" }) } : null,
    filters.active !== "all" ? { id: "active", label: "Status", value: filters.active === "true" ? "Active" : "Inactive", onClear: () => setFilters({ active: "all" }) } : null,
    filters.controlled !== "all" ? { id: "controlled", label: "Controlled", value: "Controlled", onClear: () => setFilters({ controlled: "all" }) } : null,
  ].filter(Boolean);

  return (
    <>
      <Breadcrumbs items={[{ label: "Home", href: routes.dashboard }, { label: "Pharmacy", href: routes.pharmacy.list }, { label: "Catalog" }]} />
      <PageHeader
        title="Medication catalog"
        description="Medication master data used by pharmacy orders, warnings, controlled flags, and allergy checks."
        actions={
          canManage ? (
            <Button onClick={() => setCreateOpen(true)}>
              <Plus className="h-4 w-4" />
              New medication
            </Button>
          ) : undefined
        }
      />
      <FilterBar
        sticky
        search={filters.q}
        onSearchChange={(value) => setFilters({ q: value })}
        searchPlaceholder="Search code, name, generic, RxNorm, class"
        values={{ active: filters.active, controlled: filters.controlled }}
        onChange={(id, value) => setFilters({ [id]: value })}
        onReset={() => resetFilters()}
        filters={[
          {
            id: "active",
            label: "Status",
            width: "w-[140px]",
            options: [
              { value: "true", label: "Active" },
              { value: "false", label: "Inactive" },
            ],
          },
          { id: "controlled", label: "Controlled", width: "w-[150px]", options: [{ value: "yes", label: "Controlled" }] },
        ]}
      />
      <ActiveFilterChips chips={chips} onClearAll={() => resetFilters()} />
      <DataTable
        columns={columns}
        rows={rows}
        rowKey={(item) => item.id}
        density="compact"
        stickyHeader
        isLoading={catalogQuery.isLoading}
        error={catalogQuery.isError ? { message: getApiErrorMessage(catalogQuery.error), onRetry: () => catalogQuery.refetch() } : null}
        page={catalogQuery.data?.page ?? page}
        pageSize={catalogQuery.data?.pageSize ?? 25}
        total={catalogQuery.data?.total ?? 0}
        onPageChange={setPage}
        emptyTitle="No medications found"
        emptyDescription="Medication catalog entries are created through the pharmacy API."
        footerLeft={
          <span className="inline-flex items-center gap-1">
            <Pill className="h-3.5 w-3.5" />
            Catalog
          </span>
        }
      />
      <ConfirmDialog
        open={Boolean(deactivateTarget)}
        onOpenChange={(open) => !open && setDeactivateTarget(null)}
        title="Deactivate medication?"
        description={deactivateTarget ? `${deactivateTarget.name} will no longer be selectable for new orders.` : undefined}
        confirmLabel="Deactivate"
        destructive
        onConfirm={confirmDeactivate}
      />
      <MedicationCatalogDialog
        open={createOpen}
        onOpenChange={setCreateOpen}
        loading={createCatalogItem.isPending}
        onConfirm={createMedication}
      />
    </>
  );
}
