"use client";

import { Archive, Building2, Download, Plus } from "lucide-react";
import { useCallback, useEffect, useMemo, useRef, useState } from "react";

import {
  DepartmentForm,
  defaultsFromDepartment,
  type DepartmentFormValues,
} from "@/components/departments/department-form";
import { DepartmentTable } from "@/components/departments/department-table";
import { StatCard } from "@/components/dashboard/stat-card";
import { Breadcrumbs } from "@/components/layout/breadcrumbs";
import { ActiveFilterChips } from "@/components/shared/active-filter-chips";
import { BulkActionBar } from "@/components/shared/bulk-action-bar";
import { type SortState } from "@/components/shared/data-table";
import { DensityToggle, type TableDensity } from "@/components/shared/density-toggle";
import { FilterBar } from "@/components/shared/filter-bar";
import { PageHeader } from "@/components/shared/page-header";
import { TypedConfirmDialog } from "@/components/shared/typed-confirm-dialog";
import { Button } from "@/components/ui/button";
import {
  Sheet,
  SheetBody,
  SheetContent,
  SheetDescription,
  SheetHeader,
  SheetTitle,
} from "@/components/ui/sheet";
import { routes } from "@/config/routes";
import { getApiErrorMessage } from "@/lib/api/errors";
import { hasCapability } from "@/lib/auth/permissions";
import { useDebounce } from "@/lib/hooks/use-debounce";
import {
  useCreateDepartment,
  useDeleteDepartment,
  useDepartments,
  useUpdateDepartment,
} from "@/lib/hooks/use-departments";
import { useI18n } from "@/i18n";
import { useKeyboardShortcut } from "@/lib/hooks/use-keyboard-shortcut";
import { useLocalStorage } from "@/lib/hooks/use-local-storage";
import { useStaff } from "@/lib/hooks/use-staff";
import { useUrlState } from "@/lib/hooks/use-url-state";
import { toastError, toastSaved } from "@/lib/utils/toast";
import { useAuthStore } from "@/store/auth-store";
import { type Department } from "@/types/department";

export default function DepartmentsPage() {
  const { t } = useI18n();
  const [filters, setFilters, resetFilters] = useUrlState({
    q: "",
    status: "all",
    sort: "",
  });
  const debouncedSearch = useDebounce(filters.q, 250);
  const [page, setPage] = useState(1);
  const [pageSize, setPageSize] = useLocalStorage<number>("departments:pageSize", 25);
  const [density, setDensity] = useLocalStorage<TableDensity>(
    "departments:density",
    "comfortable",
  );
  const [selection, setSelection] = useState<Set<string | number>>(new Set());
  const [editing, setEditing] = useState<Department | null>(null);
  const [creating, setCreating] = useState(false);
  const [deleteTarget, setDeleteTarget] = useState<Department | null>(null);
  const searchInputRef = useRef<HTMLInputElement | null>(null);

  const userRole = useAuthStore((s) => s.user?.role);
  const canManage = hasCapability(userRole, "DEPARTMENT_MANAGE");
  const createDepartment = useCreateDepartment();
  const updateDepartment = useUpdateDepartment();
  const deleteDepartment = useDeleteDepartment();

  const queryParams = useMemo(
    () => ({
      page,
      pageSize,
      search: debouncedSearch || undefined,
      status:
        filters.status === "all"
          ? undefined
          : (filters.status as Department["status"]),
    }),
    [debouncedSearch, filters.status, page, pageSize],
  );
  const departmentsQuery = useDepartments(queryParams);
  const rosterQuery = useStaff({ page: 1, pageSize: 200 });

  const departments = useMemo(
    () => departmentsQuery.data?.data ?? [],
    [departmentsQuery.data?.data],
  );
  const staff = useMemo(
    () => rosterQuery.data?.data ?? [],
    [rosterQuery.data?.data],
  );
  const departmentsWithCounts = useMemo(
    () =>
      departments.map((department) => ({
        ...department,
        staffCount: staff.filter((member) => member.departmentId === department.id).length,
      })),
    [departments, staff],
  );

  useEffect(() => {
    setPage(1);
    setSelection(new Set());
  }, [debouncedSearch, filters.status, pageSize]);

  const sort: SortState | null = useMemo(() => {
    if (!filters.sort) return null;
    const [key, dir] = filters.sort.split(":");
    if (!key || (dir !== "asc" && dir !== "desc")) return null;
    return { key, dir };
  }, [filters.sort]);

  const setSort = useCallback(
    (next: SortState | null) => {
      setFilters({ sort: next ? `${next.key}:${next.dir}` : "" });
    },
    [setFilters],
  );

  const existingCodes = useMemo(
    () => departments.map((department) => department.code),
    [departments],
  );

  const stats = useMemo(() => {
    const active = departmentsWithCounts.filter((d) => d.status === "active").length;
    const staffCount = departmentsWithCounts.reduce((sum, d) => sum + (d.staffCount ?? 0), 0);
    return {
      active,
      staff: staffCount,
      pausedOrArchived: departmentsWithCounts.length - active,
      visible: departmentsQuery.data?.total ?? 0,
    };
  }, [departmentsQuery.data?.total, departmentsWithCounts]);

  useKeyboardShortcut("/", (e) => {
    e.preventDefault();
    searchInputRef.current?.focus();
  });
  useKeyboardShortcut("n", (e) => {
    e.preventDefault();
    if (canManage) setCreating(true);
  });
  useKeyboardShortcut(
    "escape",
    () => {
      if (selection.size > 0) setSelection(new Set());
    },
    { ignoreInputs: false },
  );

  async function submitCreate(values: DepartmentFormValues) {
    await createDepartment.mutateAsync({
      code: values.code,
      name: values.name,
      description: values.description || null,
      is_active: values.status === "active",
    });
    setCreating(false);
  }

  async function submitUpdate(values: DepartmentFormValues) {
    if (!editing) return;
    await updateDepartment.mutateAsync({
      id: editing.id,
      payload: {
        code: values.code,
        name: values.name,
        description: values.description || null,
        is_active: values.status === "active",
      },
    });
    setEditing(null);
  }

  async function pauseDepartment(department: Department) {
    if (department.status === "archived") return;
    try {
      await updateDepartment.mutateAsync({
        id: department.id,
        payload: { is_active: department.status !== "active" },
      });
      toastSaved(
        department.status === "active"
          ? `Paused ${department.name}`
          : `Activated ${department.name}`,
      );
    } catch (error) {
      toastError("Couldn't update department", getApiErrorMessage(error));
    }
  }

  async function pauseSelected() {
    const ids = Array.from(selection);
    const targets = departmentsWithCounts.filter(
      (department) => ids.includes(department.id) && department.status === "active",
    );
    if (targets.length === 0) return;
    try {
      await Promise.all(
        targets.map((department) =>
          updateDepartment.mutateAsync({
            id: department.id,
            payload: { is_active: false },
          }),
        ),
      );
      toastSaved(`Paused ${targets.length} department${targets.length === 1 ? "" : "s"}`);
      setSelection(new Set());
    } catch (error) {
      toastError("Couldn't pause selected departments", getApiErrorMessage(error));
    }
  }

  async function confirmDelete() {
    if (!deleteTarget) return;
    try {
      await deleteDepartment.mutateAsync(deleteTarget.id);
      toastSaved(`Deleted ${deleteTarget.name}`);
      setDeleteTarget(null);
    } catch (error) {
      toastError("Couldn't delete department", getApiErrorMessage(error));
    }
  }

  const chips = [
    filters.q
      ? {
          id: "q",
          label: t("common.search"),
          value: `"${filters.q}"`,
          onClear: () => setFilters({ q: "" }),
        }
      : null,
    filters.status !== "all"
      ? {
          id: "status",
          label: t("common.status"),
          value:
            filters.status === "active"
              ? t("common.active")
              : filters.status === "paused"
                ? t("common.paused")
                : filters.status === "archived"
                  ? t("common.archived")
                  : filters.status,
          onClear: () => setFilters({ status: "all" }),
        }
      : null,
  ];

  return (
    <>
      <Breadcrumbs items={[{ label: t("common.home"), href: routes.dashboard }, { label: t("pages.departments.title") }]} />
      <PageHeader
        title={t("pages.departments.title")}
        description={t("pages.departments.description")}
        actions={
          <>
            <Button variant="outline" size="sm">
              <Download className="h-4 w-4" /> {t("pages.departments.export")}
            </Button>
            {canManage ? (
              <Button size="sm" onClick={() => setCreating(true)}>
                <Plus className="h-4 w-4" /> {t("common.new")}
                <span className="ml-1 hidden text-[10px] font-mono text-primary-foreground/70 sm:inline">
                  N
                </span>
              </Button>
            ) : null}
          </>
        }
      />

      <section className="grid grid-cols-2 gap-3 md:grid-cols-4">
        <StatCard label={t("pages.departments.active")} value={`${stats.active}`} icon={Building2} />
        <StatCard label={t("pages.departments.visible")} value={`${stats.visible}`} />
        <StatCard label={t("pages.departments.staffRostered")} value={`${stats.staff}`} />
        <StatCard label={t("pages.departments.pausedArchived")} value={`${stats.pausedOrArchived}`} />
      </section>

      <FilterBar
        sticky
        search={filters.q}
        onSearchChange={(v) => setFilters({ q: v })}
        searchPlaceholder={t("pages.departments.search")}
        values={{ status: filters.status }}
        onChange={(id, v) => setFilters({ [id]: v } as never)}
        onReset={resetFilters}
        filters={[
          {
            id: "status",
            label: t("common.status"),
            options: [
              { value: "active", label: t("common.active") },
              { value: "paused", label: t("common.paused") },
              { value: "archived", label: t("common.archived") },
            ],
          },
        ]}
        trailing={<DensityToggle value={density} onChange={setDensity} />}
      />

      <div className="flex items-center justify-between gap-2">
        <ActiveFilterChips chips={chips} onClearAll={resetFilters} />
        <p className="hidden text-[11px] text-muted-foreground sm:block">
          <kbd className="rounded border border-border bg-muted px-1 font-mono">/</kbd>{" "}
          {t("common.search")} ·{" "}
          <kbd className="rounded border border-border bg-muted px-1 font-mono">N</kbd>{" "}
          {t("common.new").toLowerCase()} ·{" "}
          <kbd className="rounded border border-border bg-muted px-1 font-mono">↵</kbd>{" "}
          {t("common.openRow")}
        </p>
      </div>

      <DepartmentTable
        departments={departmentsWithCounts}
        isLoading={departmentsQuery.isLoading}
        page={page}
        pageSize={pageSize}
        total={departmentsQuery.data?.total ?? 0}
        totalIsEstimated={departmentsQuery.data?.totalIsEstimated}
        onPageChange={setPage}
        onPageSizeChange={setPageSize}
        sort={sort}
        onSortChange={setSort}
        selection={selection}
        onSelectionChange={setSelection}
        density={density}
        stickyHeader
        error={
          departmentsQuery.isError
            ? {
                message: getApiErrorMessage(departmentsQuery.error),
                onRetry: () => departmentsQuery.refetch(),
              }
            : null
        }
        emptyAction={
          chips.some(Boolean) ? (
            <Button variant="outline" size="sm" onClick={resetFilters}>
              {t("common.resetFilters")}
            </Button>
          ) : canManage ? (
            <Button size="sm" onClick={() => setCreating(true)}>
              <Plus className="h-4 w-4" /> {t("pages.departments.new")}
            </Button>
          ) : null
        }
        onEdit={canManage ? setEditing : undefined}
        onArchive={canManage ? pauseDepartment : undefined}
        onDelete={canManage ? setDeleteTarget : undefined}
      />

      {canManage ? (
        <BulkActionBar
          selectedCount={selection.size}
          total={departmentsQuery.data?.total ?? 0}
          noun={selection.size === 1 ? t("pages.departments.noun") : t("pages.departments.nounPlural")}
          onClear={() => setSelection(new Set())}
          actions={[
            {
              id: "pause",
              label: t("common.pause"),
              icon: Archive,
              onSelect: pauseSelected,
              disabled: selection.size === 0,
            },
          ]}
        />
      ) : null}

      <Sheet open={creating} onOpenChange={setCreating}>
        <SheetContent>
          <SheetHeader>
            <SheetTitle>{t("pages.departments.new")}</SheetTitle>
            <SheetDescription>
              {t("pages.departments.newDesc")}
            </SheetDescription>
          </SheetHeader>
          <SheetBody>
            <DepartmentForm
              mode="create"
              existingCodes={existingCodes}
              isPending={createDepartment.isPending}
              onSubmitted={submitCreate}
            />
          </SheetBody>
        </SheetContent>
      </Sheet>

      <Sheet open={Boolean(editing)} onOpenChange={(open) => !open && setEditing(null)}>
        <SheetContent>
          <SheetHeader>
            <SheetTitle>{t("pages.departments.edit", { name: editing?.name ?? t("pages.departments.noun") })}</SheetTitle>
            <SheetDescription>
              {t("pages.departments.editDesc")}
            </SheetDescription>
          </SheetHeader>
          <SheetBody>
            {editing ? (
              <DepartmentForm
                mode="edit"
                existingCodes={existingCodes.filter((code) => code !== editing.code)}
                defaultValues={defaultsFromDepartment(editing)}
                isPending={updateDepartment.isPending}
                onSubmitted={submitUpdate}
              />
            ) : null}
          </SheetBody>
        </SheetContent>
      </Sheet>

      <TypedConfirmDialog
        open={Boolean(deleteTarget)}
        onOpenChange={(open) => !open && setDeleteTarget(null)}
        title={t("pages.departments.deleteTitle", { name: deleteTarget?.name ?? t("pages.departments.noun") })}
        description={t("pages.departments.deleteDesc")}
        expectedText={deleteTarget?.code ?? ""}
        confirmLabel={t("pages.departments.deleteConfirm")}
        loading={deleteDepartment.isPending}
        onConfirm={confirmDelete}
      />
    </>
  );
}
