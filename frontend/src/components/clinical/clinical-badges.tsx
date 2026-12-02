"use client";

import { AlertTriangle, ClipboardCheck, FileSignature, Stethoscope } from "lucide-react";
import { type ComponentProps } from "react";

import { Badge } from "@/components/ui/badge";
import { useI18n, type TranslationKey } from "@/i18n";
import {
  type CarePlanStatus,
  type ClinicalNoteStatus,
  type ClinicalNoteType,
  type ClinicalOrderStatus,
  type ClinicalOrderType,
  type ClinicalPriority,
  type DischargeDisposition,
} from "@/types/clinical";

const NOTE_TYPE_KEY: Record<ClinicalNoteType, TranslationKey> = {
  doctor_note: "clinical.noteType.doctor_note",
  nurse_note: "clinical.noteType.nurse_note",
  soap: "clinical.noteType.soap",
  progress: "clinical.noteType.progress",
  admission: "clinical.noteType.admission",
  discharge_summary: "clinical.noteType.discharge_summary",
  operative_procedure: "clinical.noteType.operative_procedure",
  consultation: "clinical.noteType.consultation",
  care_plan: "clinical.noteType.care_plan",
};

const NOTE_STATUS_KEY: Record<ClinicalNoteStatus, TranslationKey> = {
  draft: "clinical.noteStatus.draft",
  signed: "clinical.noteStatus.signed",
  amended: "clinical.noteStatus.amended",
  archived: "clinical.noteStatus.archived",
};

const ORDER_TYPE_KEY: Record<ClinicalOrderType, TranslationKey> = {
  medication: "clinical.orderType.medication",
  laboratory: "clinical.orderType.laboratory",
  imaging: "clinical.orderType.imaging",
  nursing: "clinical.orderType.nursing",
  diet_activity: "clinical.orderType.diet_activity",
  consultation: "clinical.orderType.consultation",
};

const ORDER_STATUS_KEY: Record<ClinicalOrderStatus, TranslationKey> = {
  ordered: "clinical.orderStatus.ordered",
  acknowledged: "clinical.orderStatus.acknowledged",
  in_progress: "clinical.orderStatus.in_progress",
  completed: "clinical.orderStatus.completed",
  cancelled: "clinical.orderStatus.cancelled",
};

const CARE_PLAN_STATUS_KEY: Record<CarePlanStatus, TranslationKey> = {
  draft: "clinical.carePlanStatus.draft",
  active: "clinical.carePlanStatus.active",
  completed: "clinical.carePlanStatus.completed",
  cancelled: "clinical.carePlanStatus.cancelled",
  archived: "clinical.carePlanStatus.archived",
};

const PRIORITY_KEY: Record<ClinicalPriority, TranslationKey> = {
  routine: "clinical.priority.routine",
  urgent: "clinical.priority.urgent",
  stat: "clinical.priority.stat",
};

const DISPOSITION_KEY: Record<DischargeDisposition, TranslationKey> = {
  home: "clinical.disposition.home",
  transfer: "clinical.disposition.transfer",
  deceased: "clinical.disposition.deceased",
  rehab: "clinical.disposition.rehab",
  nursing_facility: "clinical.disposition.nursing_facility",
};

const NOTE_STATUS_VARIANT: Record<ClinicalNoteStatus, ComponentProps<typeof Badge>["variant"]> = {
  draft: "warning",
  signed: "success",
  amended: "default",
  archived: "secondary",
};

const ORDER_STATUS_VARIANT: Record<ClinicalOrderStatus, ComponentProps<typeof Badge>["variant"]> = {
  ordered: "warning",
  acknowledged: "default",
  in_progress: "default",
  completed: "success",
  cancelled: "secondary",
};

export function ClinicalNoteTypeBadge({ type }: { type: ClinicalNoteType }) {
  const { t } = useI18n();
  return <Badge variant={type === "soap" ? "default" : "outline"}>{t(NOTE_TYPE_KEY[type])}</Badge>;
}

export function ClinicalNoteStatusBadge({ status }: { status: ClinicalNoteStatus }) {
  const { t } = useI18n();
  return <Badge variant={NOTE_STATUS_VARIANT[status]}>{t(NOTE_STATUS_KEY[status])}</Badge>;
}

export function ClinicalOrderTypeBadge({ type }: { type: ClinicalOrderType }) {
  const { t } = useI18n();
  const Icon = type === "consultation" ? Stethoscope : ClipboardCheck;
  return (
    <Badge variant={type === "consultation" ? "default" : "outline"}>
      <Icon className="h-3 w-3" />
      {t(ORDER_TYPE_KEY[type])}
    </Badge>
  );
}

export function ClinicalOrderStatusBadge({ status }: { status: ClinicalOrderStatus }) {
  const { t } = useI18n();
  return <Badge variant={ORDER_STATUS_VARIANT[status]}>{t(ORDER_STATUS_KEY[status])}</Badge>;
}

export function ClinicalPriorityBadge({ priority }: { priority: ClinicalPriority }) {
  const { t } = useI18n();
  const variant = priority === "stat" ? "destructive" : priority === "urgent" ? "warning" : "secondary";
  return <Badge variant={variant}>{t(PRIORITY_KEY[priority])}</Badge>;
}

export function CarePlanStatusBadge({ status }: { status: CarePlanStatus }) {
  const { t } = useI18n();
  const variant = status === "completed" ? "success" : status === "cancelled" || status === "archived" ? "secondary" : status === "draft" ? "warning" : "default";
  return <Badge variant={variant}>{t(CARE_PLAN_STATUS_KEY[status])}</Badge>;
}

export function DischargeDispositionBadge({ disposition }: { disposition: DischargeDisposition }) {
  const { t } = useI18n();
  return <Badge variant={disposition === "deceased" ? "destructive" : "outline"}>{t(DISPOSITION_KEY[disposition])}</Badge>;
}

export function ClinicalCriticalBadge() {
  const { t } = useI18n();
  return (
    <Badge variant="destructive">
      <AlertTriangle className="h-3 w-3" />
      {t("clinical.flags.critical")}
    </Badge>
  );
}

export function ClinicalSignedBadge() {
  const { t } = useI18n();
  return (
    <Badge variant="success">
      <FileSignature className="h-3 w-3" />
      {t("clinical.flags.signed")}
    </Badge>
  );
}
