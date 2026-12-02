"use client";

import {
  ArrowDown,
  ArrowUp,
  ChevronLeft,
  ChevronRight,
  ChevronsUpDown,
} from "lucide-react";
import * as React from "react";

import { Button } from "@/components/ui/button";
import { Checkbox } from "@/components/ui/checkbox";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import { cn } from "@/lib/utils/cn";
import { useI18n } from "@/i18n";

import { EmptyState } from "./empty-state";
import { ErrorState } from "./error-state";
import { type TableDensity } from "./density-toggle";

export interface Column<T> {
  key: string;
  header: React.ReactNode;
  cell: (row: T) => React.ReactNode;
  className?: string;
  width?: string;
  /** Pass a value extractor to enable sorting on this column. */
  sortAccessor?: (row: T) => string | number | Date | null | undefined;
  /** Override the column id used by `sortKey` (defaults to `key`). */
  sortKey?: string;
  /** Hide on smaller breakpoints; uses Tailwind `md:table-cell` etc. */
  responsive?: "sm" | "md" | "lg";
}

export type SortDir = "asc" | "desc";
export interface SortState {
  key: string;
  dir: SortDir;
}

interface DataTableProps<T> {
  columns: Column<T>[];
  rows: T[];
  rowKey: (row: T) => string | number;
  onRowClick?: (row: T) => void;

  /** Empty-state copy when there are no rows after loading. */
  emptyTitle?: string;
  emptyDescription?: string;
  emptyAction?: React.ReactNode;

  /** Error-state copy + retry handler. Takes precedence over rows/empty. */
  error?: { message: string; onRetry?: () => void } | null;

  isLoading?: boolean;
  /** Number of skeleton rows when `isLoading` is true. Default 8. */
  skeletonRows?: number;

  // ── pagination ──────────────────────────────────────────────────────
  page?: number;
  pageSize?: number;
  total?: number;
  totalIsEstimated?: boolean;
  onPageChange?: (page: number) => void;
  pageSizeOptions?: number[];
  onPageSizeChange?: (pageSize: number) => void;

  // ── sorting ─────────────────────────────────────────────────────────
  sort?: SortState | null;
  onSortChange?: (sort: SortState | null) => void;

  // ── selection ───────────────────────────────────────────────────────
  selection?: Set<string | number>;
  onSelectionChange?: (next: Set<string | number>) => void;
  /** Optional predicate disabling selection for individual rows. */
  isRowSelectable?: (row: T) => boolean;

  // ── visual ─────────────────────────────────────────────────────────
  density?: TableDensity;
  /** When true, the table header sticks to the top of the scroll container. */
  stickyHeader?: boolean;
  /** Optional extra controls rendered in the table footer (left side). */
  footerLeft?: React.ReactNode;
}

const RESPONSIVE_HIDE: Record<NonNullable<Column<unknown>["responsive"]>, string> = {
  sm: "hidden sm:table-cell",
  md: "hidden md:table-cell",
  lg: "hidden lg:table-cell",
};

export function DataTable<T>({
  columns,
  rows,
  rowKey,
  onRowClick,
  emptyTitle,
  emptyDescription,
  emptyAction,
  error,
  isLoading,
  skeletonRows = 8,
  page,
  pageSize,
  total,
  totalIsEstimated,
  onPageChange,
  pageSizeOptions = [25, 50, 100],
  onPageSizeChange,
  sort,
  onSortChange,
  selection,
  onSelectionChange,
  isRowSelectable,
  density = "comfortable",
  stickyHeader,
  footerLeft,
}: DataTableProps<T>) {
  const { t } = useI18n();
  const showPagination =
    page != null && pageSize != null && total != null && onPageChange != null;
  const totalPages = showPagination ? Math.max(1, Math.ceil(total! / pageSize!)) : 1;
  const pageLabel = totalIsEstimated ? `${page}+` : String(totalPages);

  const selectable = Boolean(selection && onSelectionChange);
  const colSpan = columns.length + (selectable ? 1 : 0);

  const cellPad =
    density === "compact" ? "px-3 py-1.5" : "px-4 py-2.5";
  const headPad = density === "compact" ? "px-3 h-8" : "px-4 h-10";

  /* ── sorted view (client-side) ────────────────────────────────────── */
  const visibleRows = React.useMemo(() => {
    if (!sort) return rows;
    const col = columns.find((c) => (c.sortKey ?? c.key) === sort.key);
    if (!col?.sortAccessor) return rows;
    const sorted = [...rows].sort((a, b) => {
      const av = normalize(col.sortAccessor!(a));
      const bv = normalize(col.sortAccessor!(b));
      if (av < bv) return sort.dir === "asc" ? -1 : 1;
      if (av > bv) return sort.dir === "asc" ? 1 : -1;
      return 0;
    });
    return sorted;
  }, [rows, columns, sort]);

  function toggleSort(col: Column<T>) {
    if (!col.sortAccessor || !onSortChange) return;
    const key = col.sortKey ?? col.key;
    if (!sort || sort.key !== key) {
      onSortChange({ key, dir: "asc" });
    } else if (sort.dir === "asc") {
      onSortChange({ key, dir: "desc" });
    } else {
      onSortChange(null);
    }
  }

  /* ── selection helpers ────────────────────────────────────────────── */
  const selectableRows = React.useMemo(() => {
    if (!isRowSelectable) return visibleRows;
    return visibleRows.filter(isRowSelectable);
  }, [visibleRows, isRowSelectable]);

  const allSelected =
    selectable &&
    selectableRows.length > 0 &&
    selectableRows.every((r) => selection!.has(rowKey(r)));
  const someSelected =
    selectable &&
    !allSelected &&
    selectableRows.some((r) => selection!.has(rowKey(r)));

  function toggleRow(row: T) {
    if (!selection || !onSelectionChange) return;
    const key = rowKey(row);
    const next = new Set(selection);
    if (next.has(key)) next.delete(key);
    else next.add(key);
    onSelectionChange(next);
  }

  function toggleAll() {
    if (!selection || !onSelectionChange) return;
    if (allSelected) {
      const next = new Set(selection);
      for (const r of selectableRows) next.delete(rowKey(r));
      onSelectionChange(next);
    } else {
      const next = new Set(selection);
      for (const r of selectableRows) next.add(rowKey(r));
      onSelectionChange(next);
    }
  }

  function onRowKeyDown(e: React.KeyboardEvent, row: T) {
    if (e.key === "Enter" && onRowClick) {
      e.preventDefault();
      onRowClick(row);
    } else if ((e.key === "x" || e.key === " ") && selectable) {
      e.preventDefault();
      toggleRow(row);
    }
  }

  return (
    <div className="overflow-hidden rounded-lg border border-border bg-surface">
      <div className="relative w-full overflow-auto">
        <Table>
          <TableHeader
            className={cn(
              stickyHeader && "sticky top-0 z-10 bg-surface-elevated",
            )}
          >
            <TableRow className="hover:bg-transparent">
              {selectable ? (
                <TableHead className={cn(headPad, "w-9")}>
                  <Checkbox
                    aria-label={allSelected ? t("common.deselectAllRows") : t("common.selectAllRows")}
                    checked={
                      allSelected ? true : someSelected ? "indeterminate" : false
                    }
                    onCheckedChange={toggleAll}
                  />
                </TableHead>
              ) : null}
              {columns.map((col) => {
                const isSorted =
                  sort?.key === (col.sortKey ?? col.key);
                const sortable = Boolean(col.sortAccessor);
                return (
                  <TableHead
                    key={col.key}
                    className={cn(
                      headPad,
                      col.className,
                      col.responsive ? RESPONSIVE_HIDE[col.responsive] : "",
                      sortable && "cursor-pointer select-none",
                    )}
                    style={col.width ? { width: col.width } : undefined}
                    aria-sort={
                      isSorted
                        ? sort!.dir === "asc"
                          ? "ascending"
                          : "descending"
                        : sortable
                        ? "none"
                        : undefined
                    }
                    onClick={sortable ? () => toggleSort(col) : undefined}
                  >
                    <span className="inline-flex items-center gap-1">
                      {col.header}
                      {sortable ? (
                        <SortIcon active={isSorted} dir={sort?.dir} />
                      ) : null}
                    </span>
                  </TableHead>
                );
              })}
            </TableRow>
          </TableHeader>
          <TableBody>
            {error ? (
              <TableRow className="hover:bg-transparent">
                <TableCell colSpan={colSpan} className="p-0">
                  <ErrorState
                    description={error.message}
                    onRetry={error.onRetry}
                    className="m-3 border-0"
                  />
                </TableCell>
              </TableRow>
            ) : isLoading ? (
              Array.from({ length: skeletonRows }).map((_, i) => (
                <TableRow key={`skeleton-${i}`} className="hover:bg-transparent">
                  {selectable ? (
                    <TableCell className={cellPad}>
                      <div className="h-4 w-4 rounded bg-muted/40" />
                    </TableCell>
                  ) : null}
                  {columns.map((col, j) => (
                    <TableCell
                      key={col.key}
                      className={cn(
                        cellPad,
                        col.responsive ? RESPONSIVE_HIDE[col.responsive] : "",
                      )}
                    >
                      <div
                        className={cn(
                          "h-4 animate-pulse rounded bg-muted/40",
                          // vary widths so skeleton doesn't look like a brick
                          j % 4 === 0 && "w-3/4",
                          j % 4 === 1 && "w-1/2",
                          j % 4 === 2 && "w-2/3",
                          j % 4 === 3 && "w-1/3",
                        )}
                      />
                    </TableCell>
                  ))}
                </TableRow>
              ))
            ) : visibleRows.length === 0 ? (
              <TableRow className="hover:bg-transparent">
                <TableCell colSpan={colSpan} className="p-0">
                  <EmptyState
                    title={emptyTitle ?? t("shared.dataTable.emptyTitle")}
                    description={emptyDescription}
                    action={emptyAction}
                    className="m-3 border-0"
                  />
                </TableCell>
              </TableRow>
            ) : (
              visibleRows.map((row) => {
                const key = rowKey(row);
                const selected = selection?.has(key) ?? false;
                const canSelect = !isRowSelectable || isRowSelectable(row);
                return (
                  <TableRow
                    key={key}
                    tabIndex={onRowClick ? 0 : -1}
                    onKeyDown={(e) => onRowKeyDown(e, row)}
                    onClick={onRowClick ? () => onRowClick(row) : undefined}
                    aria-selected={selectable ? selected : undefined}
                    data-state={selected ? "selected" : undefined}
                    className={cn(
                      onRowClick &&
                        "cursor-pointer focus:bg-accent/40 focus:outline-none focus-visible:bg-accent/40 focus-visible:ring-1 focus-visible:ring-ring",
                      selected && "bg-primary/5",
                    )}
                  >
                    {selectable ? (
                      <TableCell className={cellPad}>
                        <Checkbox
                          checked={selected}
                          disabled={!canSelect}
                          onClick={(e) => e.stopPropagation()}
                          onCheckedChange={() => toggleRow(row)}
                          aria-label={t("common.selectRow")}
                        />
                      </TableCell>
                    ) : null}
                    {columns.map((col) => (
                      <TableCell
                        key={col.key}
                        className={cn(
                          cellPad,
                          col.className,
                          col.responsive ? RESPONSIVE_HIDE[col.responsive] : "",
                        )}
                      >
                        {col.cell(row)}
                      </TableCell>
                    ))}
                  </TableRow>
                );
              })
            )}
          </TableBody>
        </Table>
      </div>

      {(showPagination || footerLeft) && !error ? (
        <div className="flex flex-col items-stretch justify-between gap-3 border-t border-border bg-surface-elevated px-3 py-2 text-sm sm:flex-row sm:items-center">
          <div className="flex items-center gap-3 text-xs text-muted-foreground">
            {footerLeft}
            {showPagination ? (
              <>
                {onPageSizeChange ? (
                  <span className="inline-flex items-center gap-1.5">
                    <span>{t("common.rows")}</span>
                    <Select
                      value={String(pageSize)}
                      onValueChange={(v) => onPageSizeChange(Number(v))}
                    >
                      <SelectTrigger className="h-7 w-[72px] text-xs">
                        <SelectValue />
                      </SelectTrigger>
                      <SelectContent>
                        {pageSizeOptions.map((opt) => (
                          <SelectItem key={opt} value={String(opt)}>
                            {opt}
                          </SelectItem>
                        ))}
                      </SelectContent>
                    </Select>
                  </span>
                ) : null}
                <span className="tabular-nums">
                  {rangeLabel(page!, pageSize!, total!, totalIsEstimated, t)}
                </span>
              </>
            ) : null}
          </div>
          {showPagination ? (
            <div className="flex items-center gap-2">
              <span className="text-xs text-muted-foreground tabular-nums">
                {t("common.pageOf", { page: page!, total: pageLabel })}
              </span>
              <Button
                variant="outline"
                size="sm"
                disabled={page! <= 1}
                onClick={() => onPageChange!(page! - 1)}
                aria-label={t("common.previousPage")}
              >
                <ChevronLeft className="h-4 w-4" />
              </Button>
              <Button
                variant="outline"
                size="sm"
                disabled={page! >= totalPages}
                onClick={() => onPageChange!(page! + 1)}
                aria-label={t("common.nextPage")}
              >
                <ChevronRight className="h-4 w-4" />
              </Button>
            </div>
          ) : null}
        </div>
      ) : null}
    </div>
  );
}

function SortIcon({ active, dir }: { active: boolean; dir?: SortDir }) {
  if (!active) {
    return <ChevronsUpDown className="h-3 w-3 text-muted-foreground/60" />;
  }
  return dir === "asc" ? (
    <ArrowUp className="h-3 w-3 text-foreground" />
  ) : (
    <ArrowDown className="h-3 w-3 text-foreground" />
  );
}

function rangeLabel(
  page: number,
  pageSize: number,
  total: number,
  totalIsEstimated: boolean | undefined,
  t: ReturnType<typeof useI18n>["t"],
) {
  if (total === 0) return t("common.rangeOf", { start: 0, end: 0, total: 0 });
  const start = (page - 1) * pageSize + 1;
  const end = Math.min(total, page * pageSize);
  if (totalIsEstimated) return t("common.rangeOf", { start, end, total: `${end}+` });
  return t("common.rangeOf", { start, end, total });
}

function normalize(v: unknown): number | string {
  if (v == null) return Number.NEGATIVE_INFINITY;
  if (v instanceof Date) return v.getTime();
  if (typeof v === "number") return v;
  return String(v).toLowerCase();
}
