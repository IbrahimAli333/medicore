"use client";

import { Edit3, MapPin, Plus, RotateCcw } from "lucide-react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import * as React from "react";

import { CapabilityGate } from "@/components/auth/capability-gate";
import { LocationTypeBadge } from "@/components/inventory/inventory-badges";
import { Breadcrumbs } from "@/components/layout/breadcrumbs";
import { ActiveFilterChips } from "@/components/shared/active-filter-chips";
import { DataTable, type Column } from "@/components/shared/data-table";
import { ErrorState } from "@/components/shared/error-state";
import { FilterBar } from "@/components/shared/filter-bar";
import { PageHeader } from "@/components/shared/page-header";
import { RowActions, type RowAction } from "@/components/shared/row-actions";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Textarea } from "@/components/ui/textarea";
import { routes } from "@/config/routes";
import { useI18n, type TranslationKey } from "@/i18n";
import { getApiErrorMessage } from "@/lib/api/errors";
import { hasCapability } from "@/lib/auth/permissions";
import { useDepartments } from "@/lib/hooks/use-departments";
import {
  useCreateInventoryLocation,
  useInventoryLocations,
  useUpdateInventoryLocation,
} from "@/lib/hooks/use-inventory";
import { useStaff } from "@/lib/hooks/use-staff";
import { useUrlState } from "@/lib/hooks/use-url-state";
import { formatCurrency } from "@/lib/utils/format";
import { toastError, toastSaved } from "@/lib/utils/toast";
import { useAuthStore } from "@/store/auth-store";
import {
  type CareSetting,
  type InventoryLocationType,
  type InventoryStockLocation,
  type InventoryStockLocationPayload,
} from "@/types/inventory";

const CARE_SETTINGS: CareSetting[] = [
  "ambulator",
  "stasionar",
  "emergency",
  "operating_room",
  "icu",
  "ward",
  "pharmacy",
  "laboratory",
  "radiology",
  "dentistry",
  "traumatology",
  "cardiology",
  "billing",
  "administration",
];

const LOCATION_TYPES: InventoryLocationType[] = [
  "central_warehouse",
  "pharmacy",
  "department_depot",
  "operating_room",
  "ward_stock",
  "emergency_stock",
  "lab_stock",
  "radiology_stock",
];

function enumLabel(prefix: "careSetting" | "inventory.locationType", value: string, t: (key: TranslationKey) => string) {
  return t(`${prefix}.${value}` as TranslationKey);
}

function defaultPayload(): InventoryStockLocationPayload {
  return {
    name: "",
    code: "",
    careSetting: "administration",
    locationType: "department_depot",
    isActive: true,
  };
}

function LocationDialog({
  open,
  onOpenChange,
  onConfirm,
  loading,
  location,
  departments,
  staff,
}: {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  onConfirm: (payload: InventoryStockLocationPayload) => void | Promise<void>;
  loading?: boolean;
  location?: InventoryStockLocation | null;
  departments: Array<{ id: string; name: string; code: string; careSetting?: CareSetting }>;
  staff: Array<{ id: string; firstName: string; lastName: string; departmentId?: string }>;
}) {
  const { t } = useI18n();
  const [payload, setPayload] = React.useState<InventoryStockLocationPayload>(defaultPayload());

  React.useEffect(() => {
    if (!open) return;
    setPayload(
      location
        ? {
            name: location.name,
            code: location.code,
            departmentId: location.departmentId,
            careSetting: location.careSetting,
            locationType: location.locationType,
            managerStaffId: location.managerStaffId,
            isActive: location.isActive,
            notes: location.notes,
          }
        : defaultPayload(),
    );
  }, [location, open]);

  function updateDepartment(value: string) {
    const departmentId = value === "none" ? undefined : value;
    const department = departments.find((item) => item.id === departmentId);
    setPayload((current) => ({
      ...current,
      departmentId,
      careSetting: department?.careSetting ?? current.careSetting,
    }));
  }

  const managerOptions = payload.departmentId
    ? staff.filter((member) => member.departmentId === payload.departmentId)
    : staff;

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="sm:max-w-2xl">
        <DialogHeader>
          <DialogTitle>{location ? t("pages.inventory.editLocation") : t("pages.inventory.newLocation")}</DialogTitle>
        </DialogHeader>
        <div className="grid gap-3 md:grid-cols-2">
          <div className="space-y-1.5">
            <Label>{t("pages.inventory.locationName")}</Label>
            <Input value={payload.name} onChange={(event) => setPayload((current) => ({ ...current, name: event.target.value }))} />
          </div>
          <div className="space-y-1.5">
            <Label>{t("pages.inventory.locationCode")}</Label>
            <Input value={payload.code} onChange={(event) => setPayload((current) => ({ ...current, code: event.target.value.toUpperCase() }))} />
          </div>
          <div className="space-y-1.5">
            <Label>{t("common.department")}</Label>
            <Select value={payload.departmentId ?? "none"} onValueChange={updateDepartment}>
              <SelectTrigger><SelectValue /></SelectTrigger>
              <SelectContent>
                <SelectItem value="none">{t("pages.inventory.centralStock")}</SelectItem>
                {departments.map((department) => (
                  <SelectItem key={department.id} value={department.id}>{department.name} - {department.code}</SelectItem>
                ))}
              </SelectContent>
            </Select>
          </div>
          <div className="space-y-1.5">
            <Label>{t("pages.inventory.careSetting")}</Label>
            <Select value={payload.careSetting} onValueChange={(value) => setPayload((current) => ({ ...current, careSetting: value as CareSetting }))}>
              <SelectTrigger><SelectValue /></SelectTrigger>
              <SelectContent>
                {CARE_SETTINGS.map((setting) => (
                  <SelectItem key={setting} value={setting}>{enumLabel("careSetting", setting, t)}</SelectItem>
                ))}
              </SelectContent>
            </Select>
          </div>
          <div className="space-y-1.5">
            <Label>{t("pages.inventory.locationType")}</Label>
            <Select value={payload.locationType} onValueChange={(value) => setPayload((current) => ({ ...current, locationType: value as InventoryLocationType }))}>
              <SelectTrigger><SelectValue /></SelectTrigger>
              <SelectContent>
                {LOCATION_TYPES.map((type) => (
                  <SelectItem key={type} value={type}>{enumLabel("inventory.locationType", type, t)}</SelectItem>
                ))}
              </SelectContent>
            </Select>
          </div>
          <div className="space-y-1.5">
            <Label>{t("pages.inventory.responsibleStaff")}</Label>
            <Select value={payload.managerStaffId ?? "none"} onValueChange={(value) => setPayload((current) => ({ ...current, managerStaffId: value === "none" ? undefined : value }))}>
              <SelectTrigger><SelectValue /></SelectTrigger>
              <SelectContent>
                <SelectItem value="none">{t("common.none")}</SelectItem>
                {managerOptions.map((member) => (
                  <SelectItem key={member.id} value={member.id}>{member.firstName} {member.lastName}</SelectItem>
                ))}
              </SelectContent>
            </Select>
          </div>
          <div className="space-y-1.5">
            <Label>{t("common.status")}</Label>
            <Select value={payload.isActive === false ? "inactive" : "active"} onValueChange={(value) => setPayload((current) => ({ ...current, isActive: value === "active" }))}>
              <SelectTrigger><SelectValue /></SelectTrigger>
              <SelectContent>
                <SelectItem value="active">{t("common.active")}</SelectItem>
                <SelectItem value="inactive">{t("common.inactive")}</SelectItem>
              </SelectContent>
            </Select>
          </div>
          <div className="space-y-1.5 md:col-span-2">
            <Label>{t("pages.inventory.notes")}</Label>
            <Textarea value={payload.notes ?? ""} onChange={(event) => setPayload((current) => ({ ...current, notes: event.target.value }))} />
          </div>
        </div>
        <DialogFooter>
          <Button variant="ghost" onClick={() => onOpenChange(false)}>{t("common.cancel")}</Button>
          <Button disabled={!payload.name.trim() || !payload.code.trim() || loading} loading={loading} onClick={() => onConfirm(payload)}>
            {location ? t("common.save") : t("common.create")}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}

export default function InventoryLocationsPage() {
  const { t } = useI18n();
  const router = useRouter();
  const role = useAuthStore((state) => state.user?.role);
  const canManage = hasCapability(role, "INVENTORY_MANAGE");
  const [filters, setFilters, resetFilters] = useUrlState({ q: "", department: "all", care: "all", type: "all", active: "true" });
  const [page, setPage] = React.useState(1);
  const [dialogOpen, setDialogOpen] = React.useState(false);
  const [editing, setEditing] = React.useState<InventoryStockLocation | null>(null);

  const locationsQuery = useInventoryLocations({
    page,
    pageSize: 25,
    q: filters.q,
    departmentId: filters.department === "all" ? undefined : filters.department,
    careSetting: filters.care === "all" ? undefined : (filters.care as CareSetting),
    locationType: filters.type === "all" ? undefined : (filters.type as InventoryLocationType),
    isActive: filters.active === "all" ? undefined : filters.active === "true",
  });
  const departmentsQuery = useDepartments({ pageSize: 200, status: "active" });
  const staffQuery = useStaff({ pageSize: 200, status: "active" });
  const createLocation = useCreateInventoryLocation();
  const updateLocation = useUpdateInventoryLocation();

  async function submitLocation(payload: InventoryStockLocationPayload) {
    try {
      if (editing) {
        await updateLocation.mutateAsync({ id: editing.id, payload });
        toastSaved(t("pages.inventory.locationUpdated"));
      } else {
        await createLocation.mutateAsync(payload);
        toastSaved(t("pages.inventory.locationCreated"));
      }
      setDialogOpen(false);
      setEditing(null);
    } catch (error) {
      toastError(t("pages.inventory.locationSaveError"), getApiErrorMessage(error));
    }
  }

  const columns = React.useMemo<Column<InventoryStockLocation>[]>(
    () => [
      {
        key: "location",
        header: t("pages.inventory.location"),
        cell: (location) => (
          <Link href={routes.inventory.locationStock(location.id)} className="block min-w-0 hover:underline">
            <p className="truncate font-medium">{location.name}</p>
            <p className="font-mono text-[11px] text-muted-foreground">{location.code}</p>
          </Link>
        ),
      },
      { key: "type", header: t("pages.inventory.locationType"), cell: (location) => <LocationTypeBadge type={location.locationType} /> },
      { key: "care", header: t("pages.inventory.careSetting"), responsive: "md", cell: (location) => enumLabel("careSetting", location.careSetting, t) },
      { key: "department", header: t("common.department"), responsive: "md", cell: (location) => location.departmentName ?? t("pages.inventory.centralStock") },
      { key: "value", header: t("pages.inventory.stockValue"), responsive: "lg", cell: (location) => <span className="tabular-nums">{formatCurrency(location.stockValue)}</span> },
      { key: "available", header: t("pages.inventory.available"), cell: (location) => <span className="tabular-nums">{location.availableQuantity}</span> },
      { key: "low", header: t("pages.inventory.lowExpiring"), responsive: "lg", cell: (location) => `${location.lowStockCount} / ${location.expiringCount}` },
      {
        key: "actions",
        header: "",
        width: "48px",
        className: "text-right",
        cell: (location) => {
          const actions: (RowAction | "separator")[] = [
            { id: "open", label: t("common.open"), icon: MapPin, onSelect: () => router.push(routes.inventory.locationStock(location.id)) },
          ];
          if (canManage) {
            actions.push({ id: "edit", label: t("common.edit"), icon: Edit3, onSelect: () => { setEditing(location); setDialogOpen(true); } });
          }
          return <RowActions actions={actions} />;
        },
      },
    ],
    [canManage, router, t],
  );

  const chips = [
    filters.q ? { id: "q", label: t("common.search"), value: `"${filters.q}"`, onClear: () => setFilters({ q: "" }) } : null,
    filters.department !== "all" ? { id: "department", label: t("common.department"), value: departmentsQuery.data?.data.find((item) => item.id === filters.department)?.name ?? filters.department, onClear: () => setFilters({ department: "all" }) } : null,
    filters.care !== "all" ? { id: "care", label: t("pages.inventory.careSetting"), value: enumLabel("careSetting", filters.care, t), onClear: () => setFilters({ care: "all" }) } : null,
    filters.type !== "all" ? { id: "type", label: t("pages.inventory.locationType"), value: enumLabel("inventory.locationType", filters.type, t), onClear: () => setFilters({ type: "all" }) } : null,
  ].filter(Boolean);

  if (locationsQuery.isError) {
    return <ErrorState description={getApiErrorMessage(locationsQuery.error)} onRetry={() => locationsQuery.refetch()} />;
  }

  return (
    <CapabilityGate capability="INVENTORY_VIEW">
      <Breadcrumbs items={[{ label: t("common.home"), href: routes.dashboard }, { label: t("pages.inventory.title"), href: routes.inventory.list }, { label: t("pages.inventory.locations") }]} />
      <PageHeader
        title={t("pages.inventory.stockLocations")}
        description={t("pages.inventory.stockLocationsDesc")}
        actions={
          canManage ? (
            <Button onClick={() => { setEditing(null); setDialogOpen(true); }}><Plus className="h-4 w-4" /> {t("pages.inventory.newLocation")}</Button>
          ) : undefined
        }
      />
      <FilterBar
        sticky
        search={filters.q}
        onSearchChange={(value) => setFilters({ q: value })}
        searchPlaceholder={t("pages.inventory.searchLocations")}
        values={{ department: filters.department, care: filters.care, type: filters.type, active: filters.active }}
        onChange={(id, value) => setFilters({ [id]: value })}
        onReset={() => resetFilters()}
        filters={[
          { id: "department", label: t("common.department"), options: (departmentsQuery.data?.data ?? []).map((department) => ({ value: department.id, label: department.name })) },
          { id: "care", label: t("pages.inventory.careSetting"), options: CARE_SETTINGS.map((setting) => ({ value: setting, label: enumLabel("careSetting", setting, t) })) },
          { id: "type", label: t("pages.inventory.locationType"), options: LOCATION_TYPES.map((type) => ({ value: type, label: enumLabel("inventory.locationType", type, t) })) },
          { id: "active", label: t("common.status"), options: [{ value: "true", label: t("common.active") }, { value: "false", label: t("common.inactive") }] },
        ]}
        trailing={<Button variant="ghost" size="sm" asChild><Link href={routes.inventory.list}><RotateCcw className="h-4 w-4" /> {t("pages.inventory.dashboard")}</Link></Button>}
      />
      <ActiveFilterChips chips={chips} onClearAll={() => resetFilters()} />
      <DataTable
        columns={columns}
        rows={locationsQuery.data?.data ?? []}
        rowKey={(location) => location.id}
        density="compact"
        stickyHeader
        isLoading={locationsQuery.isLoading}
        page={locationsQuery.data?.page ?? page}
        pageSize={locationsQuery.data?.pageSize ?? 25}
        total={locationsQuery.data?.total ?? 0}
        onPageChange={setPage}
        emptyTitle={t("pages.inventory.noLocations")}
        emptyDescription={t("pages.inventory.noLocationsDesc")}
      />
      <LocationDialog
        open={dialogOpen}
        onOpenChange={(open) => { setDialogOpen(open); if (!open) setEditing(null); }}
        onConfirm={submitLocation}
        loading={createLocation.isPending || updateLocation.isPending}
        location={editing}
        departments={(departmentsQuery.data?.data ?? []).map((department) => ({ id: department.id, name: department.name, code: department.code, careSetting: department.careSetting }))}
        staff={staffQuery.data?.data ?? []}
      />
    </CapabilityGate>
  );
}
