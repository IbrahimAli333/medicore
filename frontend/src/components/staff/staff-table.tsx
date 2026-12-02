"use client";

import {
  Edit3,
  ExternalLink,
  KeyRound,
  ShieldOff,
  Trash2,
  UserCheck,
} from "lucide-react";
import { useRouter } from "next/navigation";

import {
  type Column,
  DataTable,
  type SortState,
} from "@/components/shared/data-table";
import { type TableDensity } from "@/components/shared/density-toggle";
import { RowActions } from "@/components/shared/row-actions";
import { ShiftStatusBadge } from "@/components/staff/shift-status-badge";
import { StaffStatusBadge } from "@/components/staff/staff-status-badge";
import { Avatar, AvatarFallback } from "@/components/ui/avatar";
import { RoleBadge } from "@/components/users/role-badge";
import { routes } from "@/config/routes";
import { useI18n } from "@/i18n";
import { ROLE_LABELS } from "@/lib/constants/roles";
import { initials } from "@/lib/utils/format";
import { type Staff } from "@/types/staff";

/** Selected rows that bulk suspend or reinstate may act on; others are skipped. */
export function manageableSelection(
  staff: readonly Staff[],
  selection: ReadonlySet<string | number>,
  canManageRow: (s: Staff) => boolean,
): Staff[] {
  return staff.filter((member) => selection.has(member.id) && canManageRow(member));
}

interface StaffTableProps {
  staff: Staff[];
  isLoading?: boolean;
  error?: { message: string; onRetry?: () => void } | null;

  page: number;
  pageSize: number;
  total: number;
  totalIsEstimated?: boolean;
  onPageChange: (page: number) => void;
  onPageSizeChange?: (size: number) => void;

  sort?: SortState | null;
  onSortChange?: (sort: SortState | null) => void;

  selection?: Set<string | number>;
  onSelectionChange?: (next: Set<string | number>) => void;

  density?: TableDensity;
  stickyHeader?: boolean;
  emptyAction?: React.ReactNode;

  onEdit?: (s: Staff) => void;
  onResetPassword?: (s: Staff) => void;
  onToggleSuspend?: (s: Staff) => void;
  onDelete?: (s: Staff) => void;
  /** Rows this returns false for get no edit, suspend or delete actions (the API would refuse them). */
  canManageRow?: (s: Staff) => boolean;
}

export function StaffTable({
  staff,
  isLoading,
  error,
  page,
  pageSize,
  total,
  totalIsEstimated,
  onPageChange,
  onPageSizeChange,
  sort,
  onSortChange,
  selection,
  onSelectionChange,
  density = "comfortable",
  stickyHeader,
  emptyAction,
  onEdit,
  onResetPassword,
  onToggleSuspend,
  onDelete,
  canManageRow,
}: StaffTableProps) {
  const { t } = useI18n();
  const router = useRouter();

  const columns: Column<Staff>[] = [
    {
      key: "name",
      header: t("common.name"),
      sortAccessor: (s) => `${s.lastName} ${s.firstName}`.toLowerCase(),
      cell: (s) => (
        <div className="flex min-w-0 items-center gap-3">
          <Avatar className="h-8 w-8">
            <AvatarFallback className="bg-primary/15 text-primary text-[11px]">
              {initials(`${s.firstName} ${s.lastName}`)}
            </AvatarFallback>
          </Avatar>
          <div className="flex min-w-0 flex-col">
            <span className="truncate text-sm font-medium">
              {s.firstName} {s.lastName}
            </span>
            <span className="truncate text-[11px] text-muted-foreground">
              {s.email}
            </span>
          </div>
        </div>
      ),
    },
    {
      key: "title",
      header: t("pages.staff.table.title"),
      responsive: "md",
      sortAccessor: (s) => s.title ?? "",
      cell: (s) => (
        <span className="truncate text-xs text-muted-foreground">
          {s.title ?? <span className="italic">—</span>}
        </span>
      ),
    },
    {
      key: "role",
      header: t("pages.staff.table.role"),
      width: "120px",
      sortAccessor: (s) => ROLE_LABELS[s.role],
      cell: (s) => <RoleBadge role={s.role} />,
    },
    {
      key: "department",
      header: t("common.department"),
      sortAccessor: (s) => s.departmentName ?? "",
      cell: (s) => (
        <span className="truncate text-xs text-muted-foreground">
          {s.departmentName ?? <span className="italic">{t("pages.visits.unassigned")}</span>}
        </span>
      ),
    },
    {
      key: "shift",
      header: t("pages.staff.table.shift"),
      width: "140px",
      responsive: "lg",
      sortAccessor: (s) => s.shiftStatus,
      cell: (s) => <ShiftStatusBadge status={s.shiftStatus} />,
    },
    {
      key: "status",
      header: t("common.status"),
      width: "120px",
      sortAccessor: (s) => s.status,
      cell: (s) => <StaffStatusBadge status={s.status} />,
    },
    {
      key: "actions",
      header: "",
      width: "48px",
      className: "text-right",
      cell: (s) => {
        const manageable = canManageRow ? canManageRow(s) : true;
        const edit = manageable ? onEdit : undefined;
        const toggleSuspend = manageable ? onToggleSuspend : undefined;
        const remove = manageable ? onDelete : undefined;
        const actions = [
          {
            id: "open",
            label: t("pages.staff.table.openProfile"),
            icon: ExternalLink,
            shortcut: "↵",
            onSelect: () => router.push(routes.staff.detail(s.id)),
          },
          ...(edit
            ? [{ id: "edit", label: t("pages.staff.table.editProfile"), icon: Edit3, onSelect: () => edit(s) }]
            : []),
          ...(onResetPassword
            ? [
                {
                  id: "reset",
                  label: t("pages.staff.table.sendPasswordReset"),
                  icon: KeyRound,
                  onSelect: () => onResetPassword(s),
                },
              ]
            : []),
          ...(toggleSuspend || remove
            ? [
                "separator" as const,
              ]
            : []),
          ...(toggleSuspend
            ? [
                {
                  id: "toggle",
                  label: s.status === "suspended" ? t("common.reinstate") : t("common.suspend"),
                  icon: s.status === "suspended" ? UserCheck : ShieldOff,
                  destructive: s.status !== "suspended",
                  onSelect: () => toggleSuspend(s),
                },
              ]
            : []),
          ...(remove
            ? [
                {
                  id: "delete",
                  label: t("pages.staff.deleteConfirm"),
                  icon: Trash2,
                  destructive: true,
                  onSelect: () => remove(s),
                },
              ]
            : []),
        ];
        return <RowActions actions={actions} />;
      },
    },
  ];

  return (
    <DataTable<Staff>
      columns={columns}
      rows={staff}
      rowKey={(s) => s.id}
      onRowClick={(s) => router.push(routes.staff.detail(s.id))}
      isLoading={isLoading}
      error={error}
      page={page}
      pageSize={pageSize}
      total={total}
      totalIsEstimated={totalIsEstimated}
      onPageChange={onPageChange}
      onPageSizeChange={onPageSizeChange}
      sort={sort}
      onSortChange={onSortChange}
      selection={selection}
      onSelectionChange={onSelectionChange}
      density={density}
      stickyHeader={stickyHeader}
      emptyTitle={t("pages.staff.table.emptyTitle")}
      emptyDescription={t("pages.staff.table.emptyDescription")}
      emptyAction={emptyAction}
    />
  );
}
