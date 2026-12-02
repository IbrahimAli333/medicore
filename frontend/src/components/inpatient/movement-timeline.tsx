"use client";

import { ArrowRight, Clock, UserRound } from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { useI18n, type TranslationKey } from "@/i18n";
import { cn } from "@/lib/utils/cn";
import { formatDateTime } from "@/lib/utils/format";
import { type InpatientMovement, type MovementType } from "@/types/inpatient";

const MOVEMENT_KEY: Record<MovementType, TranslationKey> = {
  admission: "inpatient.movement.admission",
  bed_assignment: "inpatient.movement.bed_assignment",
  bed_transfer: "inpatient.movement.bed_transfer",
  room_transfer: "inpatient.movement.room_transfer",
  ward_transfer: "inpatient.movement.ward_transfer",
  discharge: "inpatient.movement.discharge",
  deceased: "inpatient.movement.deceased",
  icu_escalation: "inpatient.movement.icu_escalation",
};

export function MovementTimeline({
  movements,
  className,
}: {
  movements: InpatientMovement[];
  className?: string;
}) {
  const { t } = useI18n();

  if (movements.length === 0) {
    return (
      <div className={cn("rounded-lg border border-dashed border-border p-6 text-sm text-muted-foreground", className)}>
        {t("pages.inpatient.noMovements")}
      </div>
    );
  }

  return (
    <ol className={cn("relative space-y-4 border-l border-border pl-5", className)}>
      {movements.map((movement) => (
        <li key={movement.id} className="relative">
          <span className="absolute -left-[29px] top-0 flex h-4 w-4 items-center justify-center rounded-full border border-border bg-surface">
            <span className="h-1.5 w-1.5 rounded-full bg-primary" />
          </span>
          <div className="rounded-lg border border-border bg-surface p-3">
            <div className="flex flex-wrap items-center gap-2">
              <Badge variant={movement.movementType === "icu_escalation" ? "destructive" : "secondary"}>
                {t(MOVEMENT_KEY[movement.movementType])}
              </Badge>
              <span className="inline-flex items-center gap-1 text-xs text-muted-foreground">
                <Clock className="h-3.5 w-3.5" />
                {formatDateTime(movement.occurredAt)}
              </span>
              {movement.initiatedBy ? (
                <span className="inline-flex items-center gap-1 text-xs text-muted-foreground">
                  <UserRound className="h-3.5 w-3.5" />
                  {movement.initiatedBy.fullName}
                </span>
              ) : null}
            </div>
            <div className="mt-2 flex flex-wrap items-center gap-2 text-xs text-muted-foreground">
              <LocationLabel wardId={movement.fromWardId} roomId={movement.fromRoomId} bedId={movement.fromBedId} fallback={t("common.none")} />
              <ArrowRight className="h-3.5 w-3.5" />
              <LocationLabel wardId={movement.toWardId} roomId={movement.toRoomId} bedId={movement.toBedId} fallback={t("common.none")} />
            </div>
            {movement.reason ? <p className="mt-2 text-sm">{movement.reason}</p> : null}
          </div>
        </li>
      ))}
    </ol>
  );
}

function LocationLabel({
  wardId,
  roomId,
  bedId,
  fallback,
}: {
  wardId?: string;
  roomId?: string;
  bedId?: string;
  fallback: string;
}) {
  const parts = [wardId ? `W ${wardId.slice(0, 8)}` : null, roomId ? `R ${roomId.slice(0, 8)}` : null, bedId ? `B ${bedId.slice(0, 8)}` : null].filter(Boolean);
  return <span className="font-mono">{parts.length ? parts.join(" / ") : fallback}</span>;
}
