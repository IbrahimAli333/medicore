"use client";

import { Clock, UserPlus } from "lucide-react";
import { useRouter } from "next/navigation";

import { AcuityBadge } from "@/components/visits/acuity-badge";
import { EmptyState } from "@/components/shared/empty-state";
import { Avatar, AvatarFallback } from "@/components/ui/avatar";
import { Button } from "@/components/ui/button";
import { routes } from "@/config/routes";
import { useI18n, type TranslationKey } from "@/i18n";
import { cn } from "@/lib/utils/cn";
import { formatRelative, initials } from "@/lib/utils/format";
import { formatWaitMinutes, visitWaitMinutes } from "@/lib/utils/visit-wait";
import { type Visit } from "@/types/visit";

interface WaitingQueueProps {
  visits: Visit[];
  onAssign?: (v: Visit) => void;
  /** Per-row "Take" action — typically the current user assigns themselves. */
  onTake?: (v: Visit) => void;
}

const ACUITY_ORDER = [1, 2, 3, 4, 5] as const;

/**
 * Triage waiting queue ordered by acuity then arrival time. Receptionists and
 * triage nurses use this view to advance patients.
 */
export function WaitingQueue({ visits, onAssign, onTake }: WaitingQueueProps) {
  const router = useRouter();
  const { t } = useI18n();

  const queue = [...visits].sort((a, b) => {
    const aA = a.acuity ?? 9;
    const bA = b.acuity ?? 9;
    if (aA !== bA) return aA - bA;
    return (a.arrivedAt ?? "").localeCompare(b.arrivedAt ?? "");
  });

  if (queue.length === 0) {
    return (
      <EmptyState
        icon={Clock}
        title={t("pages.visits.queueClear")}
        description={t("pages.visits.queueClearDesc")}
      />
    );
  }

  return (
    <ol className="divide-y divide-border rounded-lg border border-border bg-surface">
      {queue.map((v, i) => {
        const minutesWaiting = visitWaitMinutes(v) ?? 0;
        const waitLabel = formatWaitMinutes(minutesWaiting, {
          minute: t("common.minShort"),
          hour: t("common.hourShort"),
          day: t("common.dayShort"),
        });
        const long = minutesWaiting >= 45;
        const veryLong = minutesWaiting >= 90;
        return (
          <li
            key={v.id}
            className="flex flex-col gap-3 px-3 py-3 sm:flex-row sm:items-center sm:gap-4"
          >
            <span className="hidden w-6 shrink-0 font-mono text-xs text-muted-foreground sm:inline">
              {i + 1}
            </span>
            <Avatar className="h-9 w-9">
              <AvatarFallback className="bg-primary/15 text-primary text-xs">
                {initials(v.patientName)}
              </AvatarFallback>
            </Avatar>
            <div className="min-w-0 flex-1">
              <p className="truncate text-sm font-medium">
                {v.patientName}{" "}
                <span className="text-xs text-muted-foreground">
                  · {t("common.mrn")} {v.patientMrn}
                </span>
              </p>
              <p className="truncate text-xs text-muted-foreground">
                {v.chiefComplaint ?? t("pages.visits.noComplaintShort")}
              </p>
              <p className="truncate text-[11px] text-muted-foreground">
                {v.departmentName}
                {v.serviceType ? ` · ${t(`appointment.type.${v.serviceType}` as TranslationKey)}` : ""}
                {v.doctorName ? ` · ${v.doctorName}` : ""}
              </p>
            </div>
            <div className="flex items-center gap-2">
              <AcuityBadge level={v.acuity} compact />
              <span
                className={cn(
                  "inline-flex items-center gap-1 rounded-md border border-border bg-surface-elevated px-2 py-0.5 text-[11px] tabular-nums",
                  long && "text-warning border-warning/40",
                  veryLong && "text-destructive border-destructive/40",
                )}
                title={v.arrivedAt ? formatRelative(v.arrivedAt) : "—"}
              >
                <Clock className="h-3 w-3" />
                {waitLabel}
              </span>
            </div>
            <div className="flex shrink-0 gap-1">
              {onAssign ? (
                <Button
                  variant="outline"
                  size="sm"
                  onClick={() => onAssign(v)}
                >
                  {t("pages.visits.assign")}
                </Button>
              ) : null}
              {onTake ? (
                <Button size="sm" onClick={() => onTake(v)}>
                  <UserPlus className="h-3.5 w-3.5" /> {t("pages.visits.take")}
                </Button>
              ) : null}
              <Button
                variant="ghost"
                size="sm"
                onClick={() => router.push(routes.patients.chart(v.patientId, { visitId: v.id, returnTo: routes.visits.list }))}
              >
                {t("patientChart.actions.openChart")}
              </Button>
              <Button
                variant="ghost"
                size="sm"
                onClick={() => router.push(routes.visits.detail(v.id))}
              >
                {t("common.open")}
              </Button>
            </div>
          </li>
        );
      })}
    </ol>
  );
}

// Sorting helper exported in case other lists want the same ordering.
export const queueAcuityOrder = ACUITY_ORDER;
