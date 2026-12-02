"use client";

import { CheckCircle2, LogOut, Stethoscope } from "lucide-react";
import { useRouter } from "next/navigation";

import { EmptyState } from "@/components/shared/empty-state";
import { AcuityBadge } from "@/components/visits/acuity-badge";
import { VisitStatusBadge } from "@/components/visits/visit-status-badge";
import { VitalsStrip } from "@/components/visits/vitals-strip";
import { Avatar, AvatarFallback } from "@/components/ui/avatar";
import { Button } from "@/components/ui/button";
import { routes } from "@/config/routes";
import { useI18n } from "@/i18n";
import { formatRelative, initials } from "@/lib/utils/format";
import { type Visit } from "@/types/visit";

interface ActiveEncountersProps {
  visits: Visit[];
  onMarkReady?: (visit: Visit) => void;
  onComplete?: (visit: Visit) => void;
}

/**
 * Card-grid board of visits currently with a provider or ready for discharge.
 * Dense by design — operations teams want signal density per pixel.
 */
export function ActiveEncounters({
  visits,
  onMarkReady,
  onComplete,
}: ActiveEncountersProps) {
  const { t } = useI18n();
  const router = useRouter();

  if (visits.length === 0) {
    return (
      <EmptyState
        icon={Stethoscope}
        title={t("pages.visits.noActiveEncounters")}
        description={t("pages.visits.noActiveEncountersDesc")}
      />
    );
  }

  return (
    <div className="grid grid-cols-1 gap-3 md:grid-cols-2 xl:grid-cols-3">
      {visits.map((v) => (
        <article
          key={v.id}
          className="flex flex-col gap-3 rounded-lg border border-border bg-surface p-3 shadow-sm transition-colors hover:border-primary/40"
        >
          <header className="flex items-start gap-3">
            <Avatar className="h-9 w-9">
              <AvatarFallback className="bg-primary/15 text-primary text-xs">
                {initials(v.patientName)}
              </AvatarFallback>
            </Avatar>
            <div className="min-w-0 flex-1">
              <p className="truncate text-sm font-medium">{v.patientName}</p>
              <p className="truncate text-xs text-muted-foreground">
                {v.encounterNumber} · {t("common.mrn")} {v.patientMrn}
              </p>
            </div>
            <AcuityBadge level={v.acuity} compact />
          </header>

          <p className="line-clamp-2 text-xs text-muted-foreground">
            {v.chiefComplaint ?? t("pages.visits.noComplaint")}
          </p>

          <VitalsStrip vitals={v.latestVitals} />

          <footer className="flex items-center justify-between border-t border-border/60 pt-2 text-[11px] text-muted-foreground">
            <div className="min-w-0">
              <p className="truncate">
                {v.doctorName ?? t("pages.visits.unassigned")}
                {v.assignedNurseName ? ` · ${t("pages.visits.nurseAbbrev")} ${v.assignedNurseName}` : ""}
              </p>
              <p className="truncate">
                {v.location ?? v.departmentName}
                {v.seenAt ? ` · ${t("pages.visits.seen")} ${formatRelative(v.seenAt)}` : ""}
              </p>
            </div>
            <div className="flex items-center gap-2">
              <VisitStatusBadge status={v.status} />
              {v.status === "with_provider" && onMarkReady ? (
                <Button
                  size="sm"
                  variant="outline"
                  onClick={() => onMarkReady(v)}
                >
                  <LogOut className="h-4 w-4" />
                  {t("pages.visits.markReady")}
                </Button>
              ) : null}
              {v.status === "ready_for_discharge" && onComplete ? (
                <Button
                  size="sm"
                  variant="outline"
                  onClick={() => onComplete(v)}
                >
                  <CheckCircle2 className="h-4 w-4" />
                  {t("pages.visits.completeVisit")}
                </Button>
              ) : null}
              <Button
                size="sm"
                variant="outline"
                onClick={() => router.push(routes.patients.chart(v.patientId, { visitId: v.id, returnTo: routes.visits.list }))}
              >
                {t("patientChart.actions.openChart")}
              </Button>
              <Button
                size="sm"
                variant="outline"
                onClick={() => router.push(routes.visits.detail(v.id))}
              >
                {t("common.open")}
              </Button>
            </div>
          </footer>
        </article>
      ))}
    </div>
  );
}
