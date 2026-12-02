"use client";

import { Activity, AlertTriangle, Bed, Clock3, DoorOpen, Scissors, ShieldCheck } from "lucide-react";
import { type ComponentProps } from "react";

import { Badge } from "@/components/ui/badge";
import { useI18n, type TranslationKey } from "@/i18n";
import {
  type ORRoomStatus,
  type ORRoomType,
  type PACUStatus,
  type PostOpStatus,
  type PreOpStatus,
  type SurgicalCaseStatus,
  type SurgicalCaseType,
  type SurgicalPriority,
} from "@/types/surgery";

const CASE_STATUS_KEYS: Record<SurgicalCaseStatus, TranslationKey> = {
  requested: "surgery.status.requested",
  scheduled: "surgery.status.scheduled",
  pre_op: "surgery.status.pre_op",
  patient_arriving: "surgery.status.patient_arriving",
  in_operation: "surgery.status.in_operation",
  closing: "surgery.status.closing",
  pacu: "surgery.status.pacu",
  completed: "surgery.status.completed",
  cancelled: "surgery.status.cancelled",
};

const ROOM_STATUS_KEYS: Record<ORRoomStatus, TranslationKey> = {
  available: "surgery.roomStatus.available",
  preparing: "surgery.roomStatus.preparing",
  patient_arriving: "surgery.roomStatus.patient_arriving",
  in_operation: "surgery.roomStatus.in_operation",
  closing: "surgery.roomStatus.closing",
  cleaning: "surgery.roomStatus.cleaning",
  out_of_service: "surgery.roomStatus.out_of_service",
};

const ROOM_TYPE_KEYS: Record<ORRoomType, TranslationKey> = {
  operating_room: "surgery.roomType.operating_room",
  trauma_or: "surgery.roomType.trauma_or",
  hybrid_or: "surgery.roomType.hybrid_or",
  endoscopy: "surgery.roomType.endoscopy",
  procedure_room: "surgery.roomType.procedure_room",
};

const PRE_OP_KEYS: Record<PreOpStatus, TranslationKey> = {
  not_started: "surgery.preOp.not_started",
  incomplete: "surgery.preOp.incomplete",
  ready: "surgery.preOp.ready",
  blocked: "surgery.preOp.blocked",
};

const POST_OP_KEYS: Record<PostOpStatus, TranslationKey> = {
  not_started: "surgery.postOp.not_started",
  pacu: "surgery.postOp.pacu",
  inpatient_transfer: "surgery.postOp.inpatient_transfer",
  discharged: "surgery.postOp.discharged",
  completed: "surgery.postOp.completed",
};

const PACU_KEYS: Record<PACUStatus, TranslationKey> = {
  assigned: "surgery.pacu.assigned",
  recovering: "surgery.pacu.recovering",
  ready_for_transfer: "surgery.pacu.ready_for_transfer",
  transferred_inpatient: "surgery.pacu.transferred_inpatient",
  discharged: "surgery.pacu.discharged",
};

export function SurgicalCaseStatusBadge({ status }: { status: SurgicalCaseStatus }) {
  const { t } = useI18n();
  const variant: ComponentProps<typeof Badge>["variant"] =
    status === "cancelled"
      ? "destructive"
      : status === "in_operation" || status === "pacu"
      ? "success"
      : status === "scheduled" || status === "pre_op" || status === "patient_arriving"
      ? "warning"
      : status === "completed"
      ? "secondary"
      : "default";
  return <Badge variant={variant}>{t(CASE_STATUS_KEYS[status])}</Badge>;
}

export function SurgicalCaseTypeBadge({ caseType }: { caseType: SurgicalCaseType }) {
  const { t } = useI18n();
  return (
    <Badge variant={caseType === "emergency" ? "destructive" : "outline"}>
      <Scissors className="h-3 w-3" />
      {t(caseType === "emergency" ? "surgery.caseType.emergency" : "surgery.caseType.elective")}
    </Badge>
  );
}

export function SurgicalPriorityBadge({ priority }: { priority: SurgicalPriority }) {
  const { t } = useI18n();
  const variant: ComponentProps<typeof Badge>["variant"] =
    priority === "stat" || priority === "emergent" ? "destructive" : priority === "urgent" ? "warning" : "secondary";
  return (
    <Badge variant={variant}>
      {priority === "stat" || priority === "emergent" ? <AlertTriangle className="h-3 w-3" /> : <Clock3 className="h-3 w-3" />}
      {t(`surgery.priority.${priority}` as TranslationKey)}
    </Badge>
  );
}

export function ORRoomStatusBadge({ status, compact }: { status: ORRoomStatus; compact?: boolean }) {
  const { t } = useI18n();
  const variant: ComponentProps<typeof Badge>["variant"] =
    status === "available"
      ? "success"
      : status === "in_operation"
      ? "default"
      : status === "cleaning" || status === "preparing" || status === "closing"
      ? "warning"
      : status === "out_of_service"
      ? "destructive"
      : "secondary";
  return (
    <Badge variant={variant}>
      <Bed className="h-3 w-3" />
      {compact ? null : t(ROOM_STATUS_KEYS[status])}
    </Badge>
  );
}

export function ORRoomTypeBadge({ roomType }: { roomType: ORRoomType }) {
  const { t } = useI18n();
  return <Badge variant={roomType === "trauma_or" ? "warning" : "outline"}>{t(ROOM_TYPE_KEYS[roomType])}</Badge>;
}

export function PreOpStatusBadge({ status }: { status: PreOpStatus }) {
  const { t } = useI18n();
  const variant: ComponentProps<typeof Badge>["variant"] =
    status === "ready" ? "success" : status === "blocked" ? "destructive" : status === "incomplete" ? "warning" : "secondary";
  return (
    <Badge variant={variant}>
      <ShieldCheck className="h-3 w-3" />
      {t(PRE_OP_KEYS[status])}
    </Badge>
  );
}

export function PostOpStatusBadge({ status }: { status: PostOpStatus }) {
  const { t } = useI18n();
  const variant: ComponentProps<typeof Badge>["variant"] =
    status === "completed" || status === "discharged" || status === "inpatient_transfer" ? "success" : status === "pacu" ? "warning" : "secondary";
  return <Badge variant={variant}>{t(POST_OP_KEYS[status])}</Badge>;
}

export function PACUStatusBadge({ status }: { status?: PACUStatus }) {
  const { t } = useI18n();
  if (!status) return <Badge variant="secondary">{t("surgery.pacu.unassigned")}</Badge>;
  const variant: ComponentProps<typeof Badge>["variant"] =
    status === "ready_for_transfer" ? "warning" : status === "transferred_inpatient" || status === "discharged" ? "success" : "default";
  return (
    <Badge variant={variant}>
      <Activity className="h-3 w-3" />
      {t(PACU_KEYS[status])}
    </Badge>
  );
}

export function ImplantBadge({ issue }: { issue?: string }) {
  const { t } = useI18n();
  return (
    <Badge variant={issue ? "destructive" : "outline"}>
      <DoorOpen className="h-3 w-3" />
      {issue ? t("surgery.implant.issue") : t("surgery.implant.tracked")}
    </Badge>
  );
}
