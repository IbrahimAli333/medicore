"use client";

import { AlertTriangle, Ambulance, Bed, Clock3, DoorOpen, Flame, ShieldAlert, UserCheck } from "lucide-react";
import { type ComponentProps } from "react";

import { Badge } from "@/components/ui/badge";
import { useI18n, type TranslationKey } from "@/i18n";
import { cn } from "@/lib/utils/cn";
import {
  type EDArrivalMode,
  type EDEncounter,
  type EDEncounterStatus,
  type EDDisposition,
  type EDRoomStatus,
  type EDRoomType,
} from "@/types/emergency";

const STATUS_KEYS: Record<EDEncounterStatus, TranslationKey> = {
  arrived: "ed.status.arrived",
  waiting_triage: "ed.status.waiting_triage",
  in_triage: "ed.status.in_triage",
  triaged: "ed.status.triaged",
  waiting_provider: "ed.status.waiting_provider",
  with_provider: "ed.status.with_provider",
  lab_imaging_pending: "ed.status.lab_imaging_pending",
  admission_pending: "ed.status.admission_pending",
  discharge_pending: "ed.status.discharge_pending",
  discharged: "ed.status.discharged",
  admitted: "ed.status.admitted",
  transferred: "ed.status.transferred",
  left_without_being_seen: "ed.status.left_without_being_seen",
  cancelled: "ed.status.cancelled",
};

const STATUS_VARIANT: Record<EDEncounterStatus, ComponentProps<typeof Badge>["variant"]> = {
  arrived: "warning",
  waiting_triage: "warning",
  in_triage: "default",
  triaged: "default",
  waiting_provider: "warning",
  with_provider: "success",
  lab_imaging_pending: "default",
  admission_pending: "warning",
  discharge_pending: "secondary",
  discharged: "secondary",
  admitted: "success",
  transferred: "success",
  left_without_being_seen: "destructive",
  cancelled: "secondary",
};

const ROOM_STATUS_KEYS: Record<EDRoomStatus, TranslationKey> = {
  available: "ed.roomStatus.available",
  occupied: "ed.roomStatus.occupied",
  cleaning: "ed.roomStatus.cleaning",
  maintenance: "ed.roomStatus.maintenance",
  out_of_service: "ed.roomStatus.out_of_service",
  reserved: "ed.roomStatus.reserved",
};

const ROOM_TYPE_KEYS: Record<EDRoomType, TranslationKey> = {
  exam_room: "ed.roomType.exam_room",
  trauma_bay: "ed.roomType.trauma_bay",
  resuscitation: "ed.roomType.resuscitation",
  observation_bed: "ed.roomType.observation_bed",
  hallway_bed: "ed.roomType.hallway_bed",
  fast_track: "ed.roomType.fast_track",
};

const DISPOSITION_KEYS: Record<EDDisposition, TranslationKey> = {
  discharge: "ed.disposition.discharge",
  admit_inpatient: "ed.disposition.admit_inpatient",
  transfer_icu: "ed.disposition.transfer_icu",
  transfer_or: "ed.disposition.transfer_or",
  transfer_external: "ed.disposition.transfer_external",
  left_without_being_seen: "ed.disposition.left_without_being_seen",
};

export function EDAcuityBadge({ score, label }: { score?: number; label?: string }) {
  const { t } = useI18n();
  if (!score) return <Badge variant="secondary">{t("ed.acuity.unassigned")}</Badge>;
  const variant: ComponentProps<typeof Badge>["variant"] = score <= 2 ? "destructive" : score === 3 ? "warning" : "secondary";
  return (
    <Badge variant={variant} className={cn(score <= 2 && "ring-1 ring-destructive/40")}>
      <ShieldAlert className="h-3 w-3" />
      ESI {score}
      {label ? <span className="font-normal opacity-80">· {label}</span> : null}
    </Badge>
  );
}

export function EDStatusBadge({ status }: { status: EDEncounterStatus }) {
  const { t } = useI18n();
  return <Badge variant={STATUS_VARIANT[status]}>{t(STATUS_KEYS[status])}</Badge>;
}

export function EDArrivalBadge({ mode }: { mode: EDArrivalMode }) {
  const { t } = useI18n();
  return (
    <Badge variant={mode === "ambulance" ? "warning" : "outline"}>
      {mode === "ambulance" ? <Ambulance className="h-3 w-3" /> : <UserCheck className="h-3 w-3" />}
      {t(mode === "ambulance" ? "ed.arrival.ambulance" : "ed.arrival.walk_in")}
    </Badge>
  );
}

export function EDRoomStatusBadge({ status, compact }: { status: EDRoomStatus; compact?: boolean }) {
  const { t } = useI18n();
  const variant: ComponentProps<typeof Badge>["variant"] =
    status === "available" ? "success" : status === "occupied" ? "default" : status === "cleaning" ? "warning" : status === "out_of_service" ? "destructive" : "secondary";
  return (
    <Badge variant={variant} className={cn(compact && "px-1.5")}>
      <Bed className="h-3 w-3" />
      {compact ? null : t(ROOM_STATUS_KEYS[status])}
    </Badge>
  );
}

export function EDRoomTypeBadge({ roomType }: { roomType: EDRoomType }) {
  const { t } = useI18n();
  return <Badge variant={roomType === "trauma_bay" || roomType === "resuscitation" ? "warning" : "outline"}>{t(ROOM_TYPE_KEYS[roomType])}</Badge>;
}

export function EDDispositionBadge({ disposition }: { disposition: EDDisposition | string }) {
  const { t } = useI18n();
  const typed = disposition as EDDisposition;
  return <Badge variant={typed === "transfer_icu" ? "destructive" : typed === "admit_inpatient" || typed === "transfer_or" ? "warning" : "secondary"}>{DISPOSITION_KEYS[typed] ? t(DISPOSITION_KEYS[typed]) : disposition}</Badge>;
}

export function EDFlagBadges({ encounter }: { encounter: EDEncounter }) {
  const { t } = useI18n();
  const flags = [
    encounter.traumaFlag ? { key: "trauma", label: t("ed.flags.trauma"), icon: Flame, variant: "destructive" as const } : null,
    encounter.infectiousIsolation ? { key: "isolation", label: t("ed.flags.isolation"), icon: DoorOpen, variant: "warning" as const } : null,
    encounter.sepsisFlag ? { key: "sepsis", label: t("ed.flags.sepsis"), icon: AlertTriangle, variant: "destructive" as const } : null,
    encounter.strokeFlag ? { key: "stroke", label: t("ed.flags.stroke"), icon: Clock3, variant: "destructive" as const } : null,
  ].filter(Boolean);
  if (!flags.length) return null;
  return (
    <span className="inline-flex flex-wrap gap-1">
      {flags.map((flag) => {
        const Icon = flag!.icon;
        return (
          <Badge key={flag!.key} variant={flag!.variant}>
            <Icon className="h-3 w-3" />
            {flag!.label}
          </Badge>
        );
      })}
    </span>
  );
}

