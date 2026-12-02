"use client";

import {
  AlertTriangle,
  ArrowDown,
  CheckCircle2,
  Clock,
  Syringe,
} from "lucide-react";
import Link from "next/link";
import * as React from "react";

import { AdministrationDialog } from "@/components/pharmacy/administration-dialog";
import {
  AllergyChip,
  ControlledSubstanceBadge,
  HighAlertMedicationBadge,
  MedicationPriorityBadge,
  MedicationWarningBadge,
} from "@/components/pharmacy/pharmacy-badges";
import { Breadcrumbs } from "@/components/layout/breadcrumbs";
import { ActiveFilterChips } from "@/components/shared/active-filter-chips";
import { EmptyState } from "@/components/shared/empty-state";
import { ErrorState } from "@/components/shared/error-state";
import { FilterBar } from "@/components/shared/filter-bar";
import { PageHeader } from "@/components/shared/page-header";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import { routes } from "@/config/routes";
import { useI18n, type TranslationKey } from "@/i18n";
import { getApiErrorMessage } from "@/lib/api/errors";
import { hasCapability } from "@/lib/auth/permissions";
import { useDebounce } from "@/lib/hooks/use-debounce";
import { useKeyboardShortcut } from "@/lib/hooks/use-keyboard-shortcut";
import { useAdministerPharmacyOrder, usePharmacyOrders } from "@/lib/hooks/use-pharmacy";
import { useUrlState } from "@/lib/hooks/use-url-state";
import { cn } from "@/lib/utils/cn";
import { formatDateTime, formatRelative } from "@/lib/utils/format";
import { toastError, toastSaved } from "@/lib/utils/toast";
import { useAuthStore } from "@/store/auth-store";
import {
  type MedicationOrder,
  type MedicationPriority,
  type PharmacyAdministrationPayload,
} from "@/types/pharmacy";

type Bucket = "overdue" | "due_now" | "next_hour" | "later" | "given";

const BUCKET_LABEL_KEYS: Record<Bucket, TranslationKey> = {
  overdue: "pages.pharmacy.marPage.overdue",
  due_now: "pages.pharmacy.marPage.dueNow",
  next_hour: "pages.pharmacy.marPage.nextHour",
  later: "pages.pharmacy.marPage.laterToday",
  given: "pages.pharmacy.marPage.recentlyGiven",
};

const BUCKET_HINT_KEYS: Record<Bucket, TranslationKey> = {
  overdue: "pages.pharmacy.marPage.overdueHint",
  due_now: "pages.pharmacy.marPage.dueNowHint",
  next_hour: "pages.pharmacy.marPage.nextHourHint",
  later: "pages.pharmacy.marPage.laterHint",
  given: "pages.pharmacy.marPage.givenHint",
};

const BUCKET_TONE: Record<Bucket, string> = {
  overdue: "border-destructive/60 bg-destructive/5",
  due_now: "border-warning/50 bg-warning/5",
  next_hour: "border-primary/40 bg-primary/5",
  later: "border-border bg-surface",
  given: "border-success/30 bg-success/5",
};

function classifyOrder(order: MedicationOrder, now: number): Bucket | null {
  if (["cancelled", "expired"].includes(order.status)) return null;
  if (order.status === "administered") return "given";
  const due = order.nextDueAt ?? order.startAt;
  if (order.status !== "dispensed" && order.status !== "verified") return null;
  if (!due) return "later";
  const ts = Date.parse(due);
  if (Number.isNaN(ts)) return "later";
  const deltaMin = (ts - now) / 60_000;
  if (deltaMin < -5) return "overdue";
  if (deltaMin <= 30) return "due_now";
  if (deltaMin <= 60) return "next_hour";
  return "later";
}

/**
 * Medication administration record — nurse-side workflow.
 *
 * Optimized for the repetitive "give the next due dose" loop:
 *   - Time-bucketed sections (Overdue / Due now / Next hour / Later / Given)
 *     so the next action is always at the top of the screen.
 *   - Per-patient grouping inside each bucket so floor nurses can grab a card,
 *     give every due med for that patient, and move on.
 *   - One-click "Record MAR" button on every row opens the safety-checked
 *     administration dialog (allergy crosscheck, identity verification,
 *     witness signature for controlled substances).
 *   - Sticky filter bar + keyboard `/` to focus search.
 */
export default function PharmacyMarPage() {
  const { t } = useI18n();
  const userRole = useAuthStore((state) => state.user?.role);
  const canManage = hasCapability(userRole, "PHARMACY_MANAGE");
  const ordersQuery = usePharmacyOrders({ page: 1, pageSize: 200 });
  const administerOrder = useAdministerPharmacyOrder();
  const [adminTarget, setAdminTarget] = React.useState<MedicationOrder | null>(null);
  const [filters, setFilters, resetFilters] = useUrlState({
    q: "",
    department: "all",
    priority: "all",
    controlled: "all",
    patientId: "",
  });
  const debouncedSearch = useDebounce(filters.q, 200);
  const [now, setNow] = React.useState(() => Date.now());

  // Re-render every 60s so bucketing stays accurate as time passes.
  React.useEffect(() => {
    const interval = window.setInterval(() => setNow(Date.now()), 60_000);
    return () => window.clearInterval(interval);
  }, []);

  useKeyboardShortcut("/", (event) => {
    event.preventDefault();
    document.querySelector<HTMLInputElement>('input[aria-label^="Search"]')?.focus();
  });

  const orders = React.useMemo(() => ordersQuery.data?.data ?? [], [ordersQuery.data?.data]);

  const departmentOptions = React.useMemo(() => {
    const set = new Set<string>();
    for (const order of orders) {
      if (order.departmentName) set.add(order.departmentName);
    }
    return Array.from(set)
      .sort()
      .map((name) => ({ value: name, label: name }));
  }, [orders]);

  const filtered = React.useMemo(() => {
    const q = debouncedSearch.trim().toLowerCase();
    return orders.filter((order) => {
      if (filters.patientId && order.patientId !== filters.patientId) return false;
      if (filters.department !== "all" && order.departmentName !== filters.department) return false;
      if (filters.priority !== "all" && order.priority !== filters.priority) return false;
      if (filters.controlled === "yes" && !order.controlledSubstance) return false;
      if (q) {
        const hay = `${order.orderNumber} ${order.patientName} ${order.patientMrn} ${order.medicationName} ${order.frequency}`.toLowerCase();
        if (!hay.includes(q)) return false;
      }
      return true;
    });
  }, [debouncedSearch, filters, orders]);

  const grouped = React.useMemo(() => {
    const buckets: Record<Bucket, MedicationOrder[]> = {
      overdue: [],
      due_now: [],
      next_hour: [],
      later: [],
      given: [],
    };
    for (const order of filtered) {
      const bucket = classifyOrder(order, now);
      if (!bucket) continue;
      buckets[bucket].push(order);
    }
    return buckets;
  }, [filtered, now]);

  async function submitAdministration(payload: PharmacyAdministrationPayload) {
    if (!adminTarget) return;
    try {
      await administerOrder.mutateAsync({ id: adminTarget.id, payload });
      toastSaved(
        t("pages.pharmacy.marPage.toastRecorded", {
          status: payload.status === "administered" ? "MAR" : t(`pharmacy.administered.${payload.status}` as TranslationKey),
          order: adminTarget.orderNumber,
        }),
      );
      setAdminTarget(null);
    } catch (error) {
      toastError(t("pages.pharmacy.orders.toastMarFailed"), getApiErrorMessage(error));
    }
  }

  const chips = [
    filters.q ? { id: "q", label: t("common.search"), value: `"${filters.q}"`, onClear: () => setFilters({ q: "" }) } : null,
    filters.department !== "all"
      ? {
          id: "department",
          label: t("common.department"),
          value: filters.department,
          onClear: () => setFilters({ department: "all" }),
        }
      : null,
    filters.priority !== "all"
      ? {
          id: "priority",
          label: t("common.priority"),
          value: t(`pharmacy.priority.${filters.priority}` as TranslationKey),
          onClear: () => setFilters({ priority: "all" }),
        }
      : null,
    filters.controlled !== "all"
      ? {
          id: "controlled",
          label: t("pages.pharmacy.controlled"),
          value: t("pages.pharmacy.orders.controlledOnly"),
          onClear: () => setFilters({ controlled: "all" }),
        }
      : null,
    filters.patientId
      ? {
          id: "patientId",
          label: t("common.patient"),
          value: orders.find((order) => order.patientId === filters.patientId)?.patientName ?? filters.patientId,
          onClear: () => setFilters({ patientId: "" }),
        }
      : null,
  ];

  const totalDue = grouped.overdue.length + grouped.due_now.length;
  const totalLater = grouped.next_hour.length + grouped.later.length;

  return (
    <>
      <Breadcrumbs
        items={[
          { label: t("common.home"), href: routes.dashboard },
          { label: t("pages.pharmacy.title"), href: routes.pharmacy.list },
          { label: t("pages.pharmacy.mar") },
        ]}
      />
      <PageHeader
        title={t("pages.pharmacy.marPage.title")}
        description={t("pages.pharmacy.marPage.description")}
        actions={
          <Button asChild variant="outline">
            <Link href={routes.pharmacy.orders}>{t("pages.pharmacy.medicationQueue")}</Link>
          </Button>
        }
      />

      <FilterBar
        sticky
        search={filters.q}
        onSearchChange={(value) => setFilters({ q: value })}
        searchPlaceholder={t("pages.pharmacy.marPage.searchPlaceholder")}
        values={{
          department: filters.department,
          priority: filters.priority,
          controlled: filters.controlled,
        }}
        onChange={(id, value) => setFilters({ [id]: value })}
        onReset={() => resetFilters()}
        filters={[
          { id: "department", label: t("common.department"), width: "w-[180px]", options: departmentOptions },
          {
            id: "priority",
            label: t("common.priority"),
            width: "w-[140px]",
            options: [
              { value: "stat", label: t("pharmacy.priority.stat") },
              { value: "urgent", label: t("pharmacy.priority.urgent") },
              { value: "routine", label: t("pharmacy.priority.routine") },
            ],
          },
          {
            id: "controlled",
            label: t("pages.pharmacy.controlled"),
            width: "w-[150px]",
            options: [{ value: "yes", label: t("pages.pharmacy.orders.controlledOnly") }],
          },
        ]}
      />
      <ActiveFilterChips chips={chips} onClearAll={() => resetFilters()} />

      {ordersQuery.isError ? (
        <ErrorState
          description={getApiErrorMessage(ordersQuery.error)}
          onRetry={() => ordersQuery.refetch()}
        />
      ) : ordersQuery.isLoading ? (
        <div className="space-y-3">
          {Array.from({ length: 3 }).map((_, index) => (
            <Skeleton key={index} className="h-32" />
          ))}
        </div>
      ) : (
        <>
          <div className="grid grid-cols-2 gap-3 sm:grid-cols-5">
            <MarStat label={t("pages.pharmacy.marPage.overdue")} value={grouped.overdue.length} tone="destructive" />
            <MarStat label={t("pages.pharmacy.marPage.dueNow")} value={grouped.due_now.length} tone="warning" />
            <MarStat label={t("pages.pharmacy.marPage.nextHour")} value={grouped.next_hour.length} tone="primary" />
            <MarStat label={t("pages.pharmacy.marPage.later")} value={totalLater - grouped.next_hour.length} tone="muted" />
            <MarStat label={t("pages.pharmacy.marPage.given")} value={grouped.given.length} tone="success" />
          </div>

          {totalDue === 0 && grouped.later.length === 0 && grouped.given.length === 0 ? (
            <EmptyState
              icon={Syringe}
              title={t("pages.pharmacy.marPage.emptyTitle")}
              description={
                chips.some(Boolean)
                  ? t("pages.pharmacy.marPage.emptyFilteredDesc")
                  : t("pages.pharmacy.marPage.emptyDesc")
              }
              action={
                chips.some(Boolean) ? (
                  <Button variant="outline" size="sm" onClick={() => resetFilters()}>
                    {t("common.resetFilters")}
                  </Button>
                ) : undefined
              }
            />
          ) : (
            (["overdue", "due_now", "next_hour", "later", "given"] as Bucket[]).map((bucket) =>
              grouped[bucket].length === 0 ? null : (
                <MarBucketSection
                  key={bucket}
                  bucket={bucket}
                  orders={grouped[bucket]}
                  canManage={canManage}
                  onAdminister={(order) => setAdminTarget(order)}
                />
              ),
            )
          )}
        </>
      )}

      <AdministrationDialog
        open={Boolean(adminTarget)}
        onOpenChange={(open) => !open && setAdminTarget(null)}
        order={adminTarget ?? undefined}
        loading={administerOrder.isPending}
        onConfirm={submitAdministration}
      />
    </>
  );
}

function MarBucketSection({
  bucket,
  orders,
  canManage,
  onAdminister,
}: {
  bucket: Bucket;
  orders: MedicationOrder[];
  canManage: boolean;
  onAdminister: (order: MedicationOrder) => void;
}) {
  const { t } = useI18n();
  // Group by patient inside the bucket so a nurse can give all due meds for
  // one patient before moving on. Sort patients by priority of their highest
  // STAT order, then by next-due-at.
  const byPatient = new Map<string, { patientName: string; mrn: string; orders: MedicationOrder[] }>();
  for (const order of orders) {
    const existing = byPatient.get(order.patientId);
    if (existing) {
      existing.orders.push(order);
    } else {
      byPatient.set(order.patientId, {
        patientName: order.patientName,
        mrn: order.patientMrn,
        orders: [order],
      });
    }
  }
  const groups = Array.from(byPatient.entries())
    .map(([patientId, group]) => ({ patientId, ...group }))
    .sort((a, b) => {
      const pa = Math.min(...a.orders.map((o) => priorityWeight(o.priority)));
      const pb = Math.min(...b.orders.map((o) => priorityWeight(o.priority)));
      if (pa !== pb) return pa - pb;
      return a.patientName.localeCompare(b.patientName);
    });

  return (
    <Card className={cn("border-2", BUCKET_TONE[bucket])}>
      <CardHeader className="pb-3">
        <CardTitle className="flex items-center gap-2 text-base">
          {bucket === "overdue" ? (
            <AlertTriangle className="h-4 w-4 text-destructive" />
          ) : bucket === "due_now" ? (
            <Clock className="h-4 w-4 text-warning" />
          ) : bucket === "given" ? (
            <CheckCircle2 className="h-4 w-4 text-success" />
          ) : (
            <ArrowDown className="h-4 w-4 text-muted-foreground" />
          )}
          {t(BUCKET_LABEL_KEYS[bucket])}
          <span className="font-mono text-xs text-muted-foreground tabular-nums">
            {orders.length}
          </span>
        </CardTitle>
        <CardDescription>{t(BUCKET_HINT_KEYS[bucket])}</CardDescription>
      </CardHeader>
      <CardContent className="space-y-3">
        {groups.map((group) => (
          <div key={group.patientId} className="rounded-md border border-border bg-surface">
            <div className="flex items-center justify-between gap-2 border-b border-border/60 px-3 py-1.5 text-xs">
              <Link
                href={routes.patients.chart(group.patientId, { tab: "medications", returnTo: routes.pharmacy.mar })}
                className="flex items-center gap-2 hover:underline"
              >
                <span className="text-sm font-semibold">{group.patientName}</span>
                <span className="font-mono text-[11px] text-muted-foreground">MRN {group.mrn}</span>
              </Link>
              <AllergyChip allergies={group.orders[0]?.patientAllergies} />
            </div>
            <ol className="divide-y divide-border/40">
              {group.orders.map((order) => {
                const due = order.nextDueAt ?? order.startAt;
                const dueTs = due ? Date.parse(due) : undefined;
                const overdue = bucket === "overdue";
                const openWarning = order.warnings.find((warning) => !warning.acknowledgedAt);
                return (
                  <li
                    key={order.id}
                    className="flex flex-wrap items-center gap-3 px-3 py-2 text-sm"
                  >
                    <Link
                      href={routes.pharmacy.orderDetail(order.id)}
                      className="flex min-w-0 flex-1 flex-col leading-tight hover:underline"
                    >
                      <span className="truncate font-medium">
                        {order.medicationName}
                        <span className="ml-2 text-xs text-muted-foreground">
                          {order.dose}
                          {order.doseUnit ? ` ${order.doseUnit}` : ""} · {order.frequency} · {order.route}
                        </span>
                      </span>
                      <span className="truncate text-[11px] text-muted-foreground">
                        <span className="font-mono">{order.orderNumber}</span>
                        {due ? (
                          <>
                            <span className="mx-1.5 text-border">·</span>
                            <span
                              className={cn(
                                "tabular-nums",
                                overdue && "font-semibold text-destructive",
                              )}
                              title={dueTs ? formatDateTime(due) : ""}
                            >
                              {bucket === "given" ? t("pages.pharmacy.marPage.lastAction") : t("common.due")} {" "}
                              {formatRelative(due)}
                            </span>
                          </>
                        ) : null}
                        {order.administrations[0] && bucket !== "given" ? (
                          <>
                            <span className="mx-1.5 text-border">·</span>
                            <span>
                              {t("pages.pharmacy.marPage.lastGiven")} {formatRelative(order.administrations[0].administeredAt)}
                            </span>
                          </>
                        ) : null}
                      </span>
                    </Link>
                    <div className="flex flex-wrap items-center gap-1.5">
                      <MedicationPriorityBadge priority={order.priority} />
                      {order.controlledSubstance ? (
                        <ControlledSubstanceBadge schedule={order.controlledSchedule} />
                      ) : null}
                      {order.highAlert ? <HighAlertMedicationBadge /> : null}
                      {openWarning ? (
                        <MedicationWarningBadge severity={openWarning.severity} type={openWarning.warningType} compact />
                      ) : null}
                    </div>
                    {canManage && bucket !== "given" ? (
                      <Button
                        size="sm"
                        onClick={() => onAdminister(order)}
                        className={overdue ? "ring-2 ring-destructive/30" : undefined}
                      >
                        <Syringe className="h-4 w-4" /> {t("pages.pharmacy.marPage.administer")}
                      </Button>
                    ) : null}
                  </li>
                );
              })}
            </ol>
          </div>
        ))}
      </CardContent>
    </Card>
  );
}

function MarStat({
  label,
  value,
  tone,
}: {
  label: string;
  value: number;
  tone: "destructive" | "warning" | "primary" | "muted" | "success";
}) {
  return (
    <div
      className={cn(
        "flex flex-col rounded-md border px-3 py-2",
        tone === "destructive" && "border-destructive/40 bg-destructive/5 text-destructive",
        tone === "warning" && "border-warning/40 bg-warning/5 text-warning",
        tone === "primary" && "border-primary/40 bg-primary/5 text-primary",
        tone === "muted" && "border-border bg-surface text-muted-foreground",
        tone === "success" && "border-success/30 bg-success/5 text-success",
      )}
    >
      <span className="text-[10px] uppercase tracking-widest">{label}</span>
      <span className="font-mono text-xl font-semibold tabular-nums">{Math.max(0, value)}</span>
    </div>
  );
}

function priorityWeight(priority: MedicationPriority) {
  if (priority === "stat") return 0;
  if (priority === "urgent") return 1;
  return 2;
}
