"use client";

import { ShieldOff, UserCheck, UserPlus } from "lucide-react";
import { useCallback, useEffect, useMemo, useState } from "react";

import { Breadcrumbs } from "@/components/layout/breadcrumbs";
import { ActiveFilterChips } from "@/components/shared/active-filter-chips";
import { BulkActionBar } from "@/components/shared/bulk-action-bar";
import { ConfirmDialog } from "@/components/shared/confirm-dialog";
import { type SortState } from "@/components/shared/data-table";
import { DensityToggle, type TableDensity } from "@/components/shared/density-toggle";
import { FilterBar } from "@/components/shared/filter-bar";
import { PageHeader } from "@/components/shared/page-header";
import {
  type QuickFilter,
  QuickFilterPills,
} from "@/components/shared/quick-filter-pills";
import {
  StaffForm,
  backendRole,
  defaultsFromStaff,
  type StaffFormValues,
} from "@/components/staff/staff-form";
import { StaffTable, manageableSelection } from "@/components/staff/staff-table";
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
import { canManageAccountRole, hasCapability } from "@/lib/auth/permissions";
import { ALL_ROLES, ROLES, type Role } from "@/lib/constants/roles";
import { useDebounce } from "@/lib/hooks/use-debounce";
import { useDepartments } from "@/lib/hooks/use-departments";
import { useKeyboardShortcut } from "@/lib/hooks/use-keyboard-shortcut";
import { useLocalStorage } from "@/lib/hooks/use-local-storage";
import {
  useCreateStaffAccount,
  useDeleteStaff,
  useStaff,
  useUpdateStaff,
} from "@/lib/hooks/use-staff";
import { type TranslationKey, useI18n } from "@/i18n";
import { useUrlState } from "@/lib/hooks/use-url-state";
import { toastError, toastSaved } from "@/lib/utils/toast";
import { useAuthStore } from "@/store/auth-store";
import { type Staff, type StaffStatus } from "@/types/staff";

type QuickView = "all" | "doctors" | "nurses" | "receptionists" | "admins" | "on_leave" | "suspended";

const QUICK_VIEWS: { id: QuickView; labelKey: TranslationKey }[] = [
  { id: "all", labelKey: "pages.staff.allStaff" },
  { id: "doctors", labelKey: "role.doctor" },
  { id: "nurses", labelKey: "role.nurse" },
  { id: "receptionists", labelKey: "role.receptionist" },
  { id: "admins", labelKey: "role.admin" },
  { id: "on_leave", labelKey: "common.onLeave" },
  { id: "suspended", labelKey: "common.suspended" },
];

function roleFromView(view: QuickView): Role | undefined {
  if (view === "doctors") return ROLES.DOCTOR;
  if (view === "nurses") return ROLES.NURSE;
  if (view === "receptionists") return ROLES.RECEPTIONIST;
  if (view === "admins") return ROLES.ADMIN;
  return undefined;
}

function statusFromView(view: QuickView): StaffStatus | undefined {
  if (view === "on_leave") return "on_leave";
  if (view === "suspended") return "suspended";
  return undefined;
}

export default function StaffPage() {
  const { t } = useI18n();
  const [filters, setFilters, resetFilters] = useUrlState({
    q: "",
    view: "all",
    role: "all",
    departmentId: "all",
    status: "all",
    sort: "",
  });
  const debouncedSearch = useDebounce(filters.q, 250);
  const [page, setPage] = useState(1);
  const [pageSize, setPageSize] = useLocalStorage<number>("staff:pageSize", 25);
  const [density, setDensity] = useLocalStorage<TableDensity>("staff:density", "comfortable");
  const [selection, setSelection] = useState<Set<string | number>>(new Set());
  const [creating, setCreating] = useState(false);
  const [editing, setEditing] = useState<Staff | null>(null);
  const [suspendConfirm, setSuspendConfirm] = useState<{
    targets: Staff[];
    reinstating: boolean;
  } | null>(null);
  const [deleteTarget, setDeleteTarget] = useState<Staff | null>(null);

  const userRole = useAuthStore((s) => s.user?.role);
  const canManage = hasCapability(userRole, "STAFF_MANAGE");
  // Same generated rule as the API: hr_staff cannot edit or suspend admin or hr_staff profiles.
  const canManageMember = (member: Staff) => canManage && canManageAccountRole(userRole, member.role);
  const createStaff = useCreateStaffAccount();
  const updateStaff = useUpdateStaff();
  const deleteStaff = useDeleteStaff();
  const view = filters.view as QuickView;

  const queryRole =
    filters.role !== "all"
      ? (filters.role as Role)
      : roleFromView(view);
  const queryStatus =
    filters.status !== "all"
      ? (filters.status as StaffStatus)
      : statusFromView(view);

  const staffQuery = useStaff({
    page,
    pageSize,
    search: debouncedSearch || undefined,
    role: queryRole,
    departmentId: filters.departmentId === "all" ? undefined : filters.departmentId,
    status: queryStatus,
  });
  const departmentsQuery = useDepartments({ page: 1, pageSize: 200, status: "active" });

  const staff = useMemo(
    () => staffQuery.data?.data ?? [],
    [staffQuery.data?.data],
  );
  const departments = useMemo(
    () => departmentsQuery.data?.data ?? [],
    [departmentsQuery.data?.data],
  );

  useEffect(() => {
    setPage(1);
    setSelection(new Set());
  }, [debouncedSearch, filters.role, filters.departmentId, filters.status, view, pageSize]);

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

  useKeyboardShortcut("n", (e) => {
    e.preventDefault();
    if (canManage) setCreating(true);
  });
  useKeyboardShortcut("/", (e) => {
    e.preventDefault();
    const input = document.querySelector<HTMLInputElement>('input[aria-label^="Search"]');
    input?.focus();
    input?.select();
  });
  useKeyboardShortcut(
    "escape",
    () => {
      if (selection.size > 0) setSelection(new Set());
    },
    { ignoreInputs: false },
  );

  const viewCounts = useMemo(() => {
    return {
      all: staffQuery.data?.total ?? 0,
      doctors: staff.filter((s) => s.role === ROLES.DOCTOR).length,
      nurses: staff.filter((s) => s.role === ROLES.NURSE).length,
      receptionists: staff.filter((s) => s.role === ROLES.RECEPTIONIST).length,
      admins: staff.filter((s) => s.role === ROLES.ADMIN).length,
      on_leave: staff.filter((s) => s.status === "on_leave").length,
      suspended: staff.filter((s) => s.status === "suspended").length,
    } satisfies Record<QuickView, number>;
  }, [staff, staffQuery.data?.total]);

  const quickFilters: QuickFilter[] = QUICK_VIEWS.map((quickView) => ({
    id: quickView.id,
    label: t(quickView.labelKey),
    count: viewCounts[quickView.id],
  }));

  async function submitCreate(values: StaffFormValues) {
    await createStaff.mutateAsync({
      user: {
        email: values.email!,
        full_name: values.fullName!,
        password: values.password!,
        role: backendRole(values.role),
        is_active: true,
      },
      profile: {
        employee_id: values.employeeId,
        department_id: values.departmentId && values.departmentId !== "none" ? values.departmentId : null,
        specialization: values.specialization || null,
        phone: values.phone || null,
        emergency_contact: values.emergencyContact || null,
        hire_date: values.hireDate || null,
        status: values.status,
      },
    });
    setCreating(false);
  }

  async function submitEdit(values: StaffFormValues) {
    if (!editing) return;
    await updateStaff.mutateAsync({
      id: editing.id,
      payload: {
        employee_id: values.employeeId,
        department_id: values.departmentId && values.departmentId !== "none" ? values.departmentId : null,
        specialization: values.specialization || null,
        phone: values.phone || null,
        emergency_contact: values.emergencyContact || null,
        hire_date: values.hireDate || null,
        status: values.status,
      },
    });
    setEditing(null);
  }

  function handleToggleSuspend(s: Staff) {
    setSuspendConfirm({
      targets: [s],
      reinstating: s.status === "suspended",
    });
  }

  // Bulk actions skip selected rows the current user may not manage.
  const manageableSelected = manageableSelection(staff, selection, canManageMember);

  function handleBulkSuspend() {
    const targets = manageableSelected;
    if (targets.length === 0) return;
    const suspended = targets.filter((member) => member.status === "suspended").length;
    setSuspendConfirm({ targets, reinstating: suspended > targets.length / 2 });
  }

  async function commitSuspend() {
    if (!suspendConfirm) return;
    const nextStatus: StaffStatus = suspendConfirm.reinstating ? "active" : "suspended";
    try {
      await Promise.all(
        suspendConfirm.targets.map((target) =>
          updateStaff.mutateAsync({
            id: target.id,
            payload: { status: nextStatus },
          }),
        ),
      );
      toastSaved(
        suspendConfirm.reinstating
          ? t("pages.staff.toastReinstated", {
              count: suspendConfirm.targets.length,
              noun: suspendConfirm.targets.length === 1 ? t("pages.staff.noun") : t("pages.staff.nounPlural"),
            })
          : t("pages.staff.toastSuspended", {
              count: suspendConfirm.targets.length,
              noun: suspendConfirm.targets.length === 1 ? t("pages.staff.noun") : t("pages.staff.nounPlural"),
            }),
      );
      setSelection(new Set());
      setSuspendConfirm(null);
    } catch (error) {
      toastError(t("pages.staff.toastStatusError"), getApiErrorMessage(error));
    }
  }

  async function confirmDelete() {
    if (!deleteTarget) return;
    try {
      await deleteStaff.mutateAsync(deleteTarget.id);
      toastSaved(
        t("pages.staff.toastDeleted", {
          name: `${deleteTarget.firstName} ${deleteTarget.lastName}`,
        }),
      );
      setDeleteTarget(null);
    } catch (error) {
      toastError(t("pages.staff.toastDeleteError"), getApiErrorMessage(error));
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
    filters.role !== "all"
      ? {
          id: "role",
          label: t("workforce.filterRole"),
          value: t(`role.${filters.role}` as TranslationKey),
          onClear: () => setFilters({ role: "all" }),
        }
      : null,
    filters.departmentId !== "all"
      ? {
          id: "departmentId",
          label: t("common.department"),
          value:
            departments.find((department) => department.id === filters.departmentId)?.name ??
            filters.departmentId,
          onClear: () => setFilters({ departmentId: "all" }),
        }
      : null,
    filters.status !== "all"
      ? {
          id: "status",
          label: t("common.status"),
          value:
            filters.status === "active"
              ? t("common.active")
              : filters.status === "on_leave"
                ? t("common.onLeave")
                : filters.status === "suspended"
                  ? t("common.suspended")
                  : filters.status === "terminated"
                    ? t("common.terminated")
                    : filters.status,
          onClear: () => setFilters({ status: "all" }),
        }
      : null,
  ];

  return (
    <>
      <Breadcrumbs items={[{ label: t("common.home"), href: routes.dashboard }, { label: t("pages.staff.title") }]} />
      <PageHeader
        title={t("pages.staff.title")}
        description={t("pages.staff.description")}
        actions={
          canManage ? (
            <Button size="sm" onClick={() => setCreating(true)}>
              <UserPlus className="h-4 w-4" /> {t("workforce.invite")}
              <span className="ml-1 hidden text-[10px] font-mono text-primary-foreground/70 sm:inline">
                N
              </span>
            </Button>
          ) : null
        }
      />

      <QuickFilterPills
        filters={quickFilters}
        active={view}
        onChange={(id) => setFilters({ view: id })}
      />

      <FilterBar
        sticky
        search={filters.q}
        onSearchChange={(v) => setFilters({ q: v })}
        searchPlaceholder={t("pages.staff.search")}
        values={{
          role: filters.role,
          departmentId: filters.departmentId,
          status: filters.status,
        }}
        onChange={(id, v) => setFilters({ [id]: v } as never)}
        onReset={resetFilters}
        filters={[
          {
            id: "role",
            label: t("workforce.filterRole"),
            options: ALL_ROLES.map((role) => ({ value: role, label: t(`role.${role}` as TranslationKey) })),
          },
          {
            id: "departmentId",
            label: t("common.department"),
            width: "w-[200px]",
            options: departments.map((department) => ({
              value: department.id,
              label: department.name,
            })),
          },
          {
            id: "status",
            label: t("common.status"),
            options: [
              { value: "active", label: t("common.active") },
              { value: "on_leave", label: t("common.onLeave") },
              { value: "suspended", label: t("common.suspended") },
              { value: "terminated", label: t("common.terminated") },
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
          {t("workforce.invite").toLowerCase()} ·{" "}
          <kbd className="rounded border border-border bg-muted px-1 font-mono">↵</kbd>{" "}
          {t("common.openRow")}
        </p>
      </div>

      <StaffTable
        staff={staff}
        isLoading={staffQuery.isLoading}
        page={page}
        pageSize={pageSize}
        total={staffQuery.data?.total ?? 0}
        totalIsEstimated={staffQuery.data?.totalIsEstimated}
        onPageChange={setPage}
        onPageSizeChange={setPageSize}
        sort={sort}
        onSortChange={setSort}
        selection={selection}
        onSelectionChange={setSelection}
        density={density}
        stickyHeader
        error={
          staffQuery.isError
            ? {
                message: getApiErrorMessage(staffQuery.error),
                onRetry: () => staffQuery.refetch(),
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
              <UserPlus className="h-4 w-4" /> {t("pages.staff.new")}
            </Button>
          ) : null
        }
        onEdit={canManage ? setEditing : undefined}
        onToggleSuspend={canManage ? handleToggleSuspend : undefined}
        onDelete={canManage ? setDeleteTarget : undefined}
        canManageRow={canManageMember}
      />

      {canManage ? (
        <BulkActionBar
          selectedCount={selection.size}
          total={staffQuery.data?.total ?? 0}
          noun={selection.size === 1 ? t("pages.staff.noun") : t("pages.staff.nounPlural")}
          onClear={() => setSelection(new Set())}
          actions={[
            {
              id: "reinstate",
              label: t("common.reinstate"),
              icon: UserCheck,
              onSelect: () => {
                const targets = manageableSelected.filter((member) => member.status === "suspended");
                if (targets.length > 0) {
                  setSuspendConfirm({ targets, reinstating: true });
                }
              },
              disabled:
                manageableSelected.length === 0 ||
                !manageableSelected.every((member) => member.status === "suspended"),
            },
            {
              id: "suspend",
              label: t("common.suspend"),
              icon: ShieldOff,
              destructive: true,
              onSelect: handleBulkSuspend,
              disabled: manageableSelected.every((member) => member.status === "suspended"),
            },
          ]}
        />
      ) : null}

      <Sheet open={creating} onOpenChange={setCreating}>
        <SheetContent>
          <SheetHeader>
            <SheetTitle>{t("pages.staff.new")}</SheetTitle>
            <SheetDescription>
              {t("pages.staff.newDesc")}
            </SheetDescription>
          </SheetHeader>
          <SheetBody>
            <StaffForm
              mode="create"
              departments={departments}
              isPending={createStaff.isPending}
              onSubmitted={submitCreate}
            />
          </SheetBody>
        </SheetContent>
      </Sheet>

      <Sheet open={Boolean(editing)} onOpenChange={(open) => !open && setEditing(null)}>
        <SheetContent>
          <SheetHeader>
            <SheetTitle>{t("pages.staff.edit", { name: editing ? `${editing.firstName} ${editing.lastName}` : t("pages.staff.noun") })}</SheetTitle>
            <SheetDescription>
              {t("pages.staff.editDesc")}
            </SheetDescription>
          </SheetHeader>
          <SheetBody>
            {editing ? (
              <StaffForm
                mode="edit"
                departments={departments}
                defaultValues={defaultsFromStaff(editing)}
                isPending={updateStaff.isPending}
                onSubmitted={submitEdit}
              />
            ) : null}
          </SheetBody>
        </SheetContent>
      </Sheet>

      <ConfirmDialog
        open={Boolean(suspendConfirm)}
        onOpenChange={(open) => !open && setSuspendConfirm(null)}
        title={
          suspendConfirm?.reinstating
            ? t("pages.staff.reinstateTitle", {
                name:
                  suspendConfirm.targets.length === 1
                    ? `${suspendConfirm.targets[0]!.firstName} ${suspendConfirm.targets[0]!.lastName}`
                    : `${suspendConfirm.targets.length} ${t("pages.staff.nounPlural")}`,
              })
            : t("pages.staff.suspendTitle", {
                name:
                  suspendConfirm?.targets.length === 1
                    ? `${suspendConfirm.targets[0]!.firstName} ${suspendConfirm.targets[0]!.lastName}`
                    : `${suspendConfirm?.targets.length} ${t("pages.staff.nounPlural")}`,
              })
        }
        description={
          suspendConfirm?.reinstating
            ? t("pages.staff.reinstateDesc")
            : t("pages.staff.suspendDesc")
        }
        confirmLabel={suspendConfirm?.reinstating ? t("common.reinstate") : t("common.suspend")}
        destructive={!suspendConfirm?.reinstating}
        loading={updateStaff.isPending}
        onConfirm={commitSuspend}
      />
      <ConfirmDialog
        open={Boolean(deleteTarget)}
        onOpenChange={(open) => !open && setDeleteTarget(null)}
        title={t("pages.staff.deleteTitle")}
        description={
          deleteTarget
            ? t("pages.staff.deleteDesc", { name: `${deleteTarget.firstName} ${deleteTarget.lastName}` })
            : undefined
        }
        destructive
        confirmLabel={t("pages.staff.deleteConfirm")}
        loading={deleteStaff.isPending}
        onConfirm={confirmDelete}
      />
    </>
  );
}
