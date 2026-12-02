"use client";

import { Archive, Edit3, ExternalLink, RotateCcw, Trash2, Users } from "lucide-react";
import { useRouter } from "next/navigation";

import { DepartmentStatusBadge } from "@/components/departments/department-status-badge";
import {
  type Column,
  DataTable,
  type SortState,
} from "@/components/shared/data-table";
import { type TableDensity } from "@/components/shared/density-toggle";
import { RowActions } from "@/components/shared/row-actions";
import { routes } from "@/config/routes";
import { useI18n } from "@/i18n";
import { cn } from "@/lib/utils/cn";
import { type Department } from "@/types/department";

interface DepartmentTableProps {
  departments: Department[];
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

  onEdit?: (d: Department) => void;
  onArchive?: (d: Department) => void;
  onDelete?: (d: Department) => void;
}

export function DepartmentTable({
  departments,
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
  onArchive,
  onDelete,
}: DepartmentTableProps) {
  const { t } = useI18n();
  const router = useRouter();

  const columns: Column<Department>[] = [
    {
      key: "name",
      header: t("common.department"),
      sortAccessor: (d) => d.name,
      cell: (d) => (
        <div className="flex min-w-0 flex-col">
          <span className="truncate font-medium">{d.name}</span>
          <span className="font-mono text-[10px] uppercase tracking-wider text-muted-foreground">
            {d.code}
          </span>
        </div>
      ),
    },
    {
      key: "head",
      header: t("pages.departments.table.head"),
      sortAccessor: (d) => d.headStaffName ?? "",
      responsive: "md",
      cell: (d) => (
        <span className="truncate text-sm text-muted-foreground">
          {d.headStaffName ?? <span className="italic">{t("pages.visits.unassigned")}</span>}
        </span>
      ),
    },
    {
      key: "location",
      header: t("common.location"),
      sortAccessor: (d) => d.location ?? "",
      responsive: "lg",
      cell: (d) => (
        <span className="truncate text-sm text-muted-foreground">
          {d.location ?? "—"}
        </span>
      ),
    },
    {
      key: "beds",
      header: t("pages.departments.table.beds"),
      width: "180px",
      sortAccessor: (d) =>
        d.bedCapacity ? (d.bedsOccupied ?? 0) / d.bedCapacity : -1,
      cell: (d) => <OccupancyCell department={d} />,
    },
    {
      key: "staff",
      header: t("pages.staff.title"),
      width: "90px",
      sortAccessor: (d) => d.staffCount ?? 0,
      cell: (d) => (
        <span className="inline-flex items-center gap-1 text-sm tabular-nums">
          <Users className="h-3.5 w-3.5 text-muted-foreground" />
          {d.staffCount ?? 0}
        </span>
      ),
    },
    {
      key: "status",
      header: t("common.status"),
      width: "120px",
      sortAccessor: (d) => d.status,
      cell: (d) => <DepartmentStatusBadge status={d.status} />,
    },
    {
      key: "actions",
      header: "",
      width: "48px",
      className: "text-right",
      cell: (d) => {
        const actions = [
          {
            id: "open",
            label: t("pages.departments.table.openDepartment"),
            icon: ExternalLink,
            shortcut: "↵",
            onSelect: () => router.push(routes.departments.detail(d.id)),
          },
          ...(onEdit
            ? [
                {
                  id: "edit",
                  label: t("common.edit"),
                  icon: Edit3,
                  onSelect: () => onEdit(d),
                },
              ]
            : []),
          ...(onArchive && d.status !== "archived"
            ? [
                {
                  id: "archive",
                  label: d.status === "active" ? t("common.pause") : t("pages.departments.table.activate"),
                  icon: d.status === "active" ? Archive : RotateCcw,
                  onSelect: () => onArchive(d),
                },
              ]
            : []),
          ...(onDelete
            ? [
                "separator" as const,
                {
                  id: "delete",
                  label: t("pages.departments.table.deleteEllipsis"),
                  icon: Trash2,
                  destructive: true,
                  onSelect: () => onDelete(d),
                },
              ]
            : []),
        ];
        return <RowActions actions={actions} />;
      },
    },
  ];

  return (
    <DataTable<Department>
      columns={columns}
      rows={departments}
      rowKey={(d) => d.id}
      onRowClick={(d) => router.push(routes.departments.detail(d.id))}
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
      emptyTitle={t("pages.departments.table.emptyTitle")}
      emptyDescription={t("pages.departments.table.emptyDescription")}
      emptyAction={emptyAction}
    />
  );
}

function OccupancyCell({ department }: { department: Department }) {
  const { t } = useI18n();
  if (department.bedCapacity == null) {
    return <span className="text-xs text-muted-foreground">—</span>;
  }
  const occupied = department.bedsOccupied ?? 0;
  const capacity = department.bedCapacity;
  const pct = capacity > 0 ? Math.min(100, (occupied / capacity) * 100) : 0;
  const high = pct >= 85;
  const veryHigh = pct >= 95;
  return (
    <div className="flex flex-col gap-0.5">
      <div className="flex items-center justify-between gap-2 text-xs tabular-nums">
        <span className="font-medium">
          {occupied} / {capacity}
        </span>
        <span
          className={cn(
            "text-muted-foreground",
            high && "text-warning",
            veryHigh && "text-destructive font-semibold",
          )}
        >
          {Math.round(pct)}%
        </span>
      </div>
      <div
        className="h-1 w-full overflow-hidden rounded-full bg-muted"
        role="progressbar"
        aria-valuenow={Math.round(pct)}
        aria-valuemin={0}
        aria-valuemax={100}
        aria-label={t("pages.departments.table.bedOccupancy", { percent: Math.round(pct) })}
      >
        <div
          className={cn(
            "h-full rounded-full bg-primary transition-all",
            high && "bg-warning",
            veryHigh && "bg-destructive",
          )}
          style={{ width: `${pct}%` }}
          aria-hidden
        />
      </div>
    </div>
  );
}
