"use client";

import { AlertTriangle, Bed, DoorOpen, ShieldAlert, Sparkles, UserCheck } from "lucide-react";
import { type ComponentProps } from "react";

import { Badge } from "@/components/ui/badge";
import { useI18n, type TranslationKey } from "@/i18n";
import { cn } from "@/lib/utils/cn";
import {
  type AdmissionSource,
  type AdmissionStatus,
  type BedStatus,
  type CareTeamRole,
  type InpatientTaskStatus,
  type OperationalPriority,
  type TransferRequestStatus,
} from "@/types/inpatient";

const ADMISSION_STATUS_KEY: Record<AdmissionStatus, TranslationKey> = {
  pending: "inpatient.admissionStatus.pending",
  admitted: "inpatient.admissionStatus.admitted",
  transferred: "inpatient.admissionStatus.transferred",
  discharged: "inpatient.admissionStatus.discharged",
  deceased: "inpatient.admissionStatus.deceased",
};

const ADMISSION_STATUS_VARIANT: Record<AdmissionStatus, ComponentProps<typeof Badge>["variant"]> = {
  pending: "warning",
  admitted: "success",
  transferred: "default",
  discharged: "secondary",
  deceased: "destructive",
};

const BED_STATUS_KEY: Record<BedStatus, TranslationKey> = {
  available: "inpatient.bedStatus.available",
  occupied: "inpatient.bedStatus.occupied",
  cleaning: "inpatient.bedStatus.cleaning",
  maintenance: "inpatient.bedStatus.maintenance",
  out_of_service: "inpatient.bedStatus.out_of_service",
  reserved: "inpatient.bedStatus.reserved",
};

const BED_STATUS_VARIANT: Record<BedStatus, ComponentProps<typeof Badge>["variant"]> = {
  available: "success",
  occupied: "default",
  cleaning: "warning",
  maintenance: "warning",
  out_of_service: "destructive",
  reserved: "secondary",
};

const SOURCE_KEY: Record<AdmissionSource, TranslationKey> = {
  emergency: "inpatient.source.emergency",
  ambulator: "inpatient.source.ambulator",
  transfer: "inpatient.source.transfer",
  surgery: "inpatient.source.surgery",
};

const PRIORITY_KEY: Record<OperationalPriority, TranslationKey> = {
  routine: "inpatient.priority.routine",
  urgent: "inpatient.priority.urgent",
  stat: "inpatient.priority.stat",
};

const TRANSFER_STATUS_KEY: Record<TransferRequestStatus, TranslationKey> = {
  pending: "inpatient.transferStatus.pending",
  completed: "inpatient.transferStatus.completed",
  cancelled: "inpatient.transferStatus.cancelled",
};

const TASK_STATUS_KEY: Record<InpatientTaskStatus, TranslationKey> = {
  open: "inpatient.taskStatus.open",
  in_progress: "inpatient.taskStatus.in_progress",
  done: "inpatient.taskStatus.done",
  cancelled: "inpatient.taskStatus.cancelled",
};

const CARE_TEAM_KEY: Record<CareTeamRole, TranslationKey> = {
  attending: "inpatient.careRole.attending",
  nurse: "inpatient.careRole.nurse",
  charge_nurse: "inpatient.careRole.charge_nurse",
  care_team: "inpatient.careRole.care_team",
  consulting: "inpatient.careRole.consulting",
};

export function AdmissionStatusBadge({ status }: { status: AdmissionStatus }) {
  const { t } = useI18n();
  return <Badge variant={ADMISSION_STATUS_VARIANT[status]}>{t(ADMISSION_STATUS_KEY[status])}</Badge>;
}

export function BedStatusBadge({ status, compact }: { status: BedStatus; compact?: boolean }) {
  const { t } = useI18n();
  const Icon = status === "available" ? Bed : status === "cleaning" ? Sparkles : status === "occupied" ? UserCheck : AlertTriangle;
  return (
    <Badge variant={BED_STATUS_VARIANT[status]} className={cn(compact && "px-1.5")}>
      <Icon className="h-3 w-3" />
      {compact ? null : t(BED_STATUS_KEY[status])}
    </Badge>
  );
}

export function AdmissionSourceBadge({ source }: { source: AdmissionSource }) {
  const { t } = useI18n();
  return <Badge variant="outline">{t(SOURCE_KEY[source])}</Badge>;
}

export function PriorityBadge({ priority }: { priority: OperationalPriority | string }) {
  const { t } = useI18n();
  const typed = priority as OperationalPriority;
  const variant = typed === "stat" ? "destructive" : typed === "urgent" ? "warning" : "secondary";
  return <Badge variant={variant}>{PRIORITY_KEY[typed] ? t(PRIORITY_KEY[typed]) : priority}</Badge>;
}

export function TransferRequestStatusBadge({ status }: { status: TransferRequestStatus }) {
  const { t } = useI18n();
  return (
    <Badge variant={status === "pending" ? "warning" : status === "completed" ? "success" : "secondary"}>
      {t(TRANSFER_STATUS_KEY[status])}
    </Badge>
  );
}

export function InpatientTaskStatusBadge({ status }: { status: InpatientTaskStatus }) {
  const { t } = useI18n();
  return (
    <Badge variant={status === "done" ? "success" : status === "cancelled" ? "secondary" : status === "in_progress" ? "default" : "warning"}>
      {t(TASK_STATUS_KEY[status])}
    </Badge>
  );
}

export function CareTeamRoleBadge({ role }: { role: CareTeamRole }) {
  const { t } = useI18n();
  return <Badge variant={role === "charge_nurse" || role === "attending" ? "default" : "secondary"}>{t(CARE_TEAM_KEY[role])}</Badge>;
}

export function InpatientFlags({ isIcu, isolation }: { isIcu?: boolean; isolation?: boolean }) {
  const { t } = useI18n();
  if (!isIcu && !isolation) return null;
  return (
    <span className="inline-flex flex-wrap gap-1">
      {isIcu ? (
        <Badge variant="destructive">
          <ShieldAlert className="h-3 w-3" />
          {t("inpatient.flags.icu")}
        </Badge>
      ) : null}
      {isolation ? (
        <Badge variant="warning">
          <DoorOpen className="h-3 w-3" />
          {t("inpatient.flags.isolation")}
        </Badge>
      ) : null}
    </span>
  );
}
