import {
  AlertTriangle,
  BadgeCheck,
  Ban,
  CheckCircle2,
  CircleDot,
  Clock,
  HeartCrack,
  PackageCheck,
  Pill,
  ShieldAlert,
  Syringe,
} from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { useI18n, type TranslationKey } from "@/i18n";
import { cn } from "@/lib/utils/cn";
import {
  type MedicationAdministrationStatus,
  type MedicationOrderStatus,
  type MedicationPriority,
  type MedicationWarningSeverity,
  type MedicationWarningType,
} from "@/types/pharmacy";

/*
 * All pharmacy chips pair color with an icon and a textual label so they remain
 * legible for color-blind users and on monochrome / printed exports. Critical
 * indicators add a ring + bold treatment so they break the visual scan.
 */

export const MEDICATION_STATUS_LABELS: Record<MedicationOrderStatus, string> = {
  ordered: "Ordered",
  verified: "Verified",
  dispensing: "Dispensing",
  dispensed: "Dispensed",
  administered: "Administered",
  cancelled: "Cancelled",
  expired: "Expired",
};

export const MEDICATION_PRIORITY_LABELS: Record<MedicationPriority, string> = {
  stat: "STAT",
  urgent: "Urgent",
  routine: "Routine",
};

export const WARNING_TYPE_LABELS: Record<MedicationWarningType, string> = {
  interaction: "Interaction",
  allergy: "Allergy",
  controlled_substance: "Controlled",
};

export const WARNING_SEVERITY_LABELS: Record<MedicationWarningSeverity, string> = {
  info: "Info",
  warning: "Warning",
  critical: "Critical",
};

export const ADMINISTRATION_STATUS_LABELS: Record<MedicationAdministrationStatus, string> = {
  administered: "Given",
  held: "Held",
  refused: "Refused",
  missed: "Missed",
};

const MEDICATION_STATUS_LABEL_KEYS: Record<MedicationOrderStatus, TranslationKey> = {
  ordered: "pharmacy.status.ordered",
  verified: "pharmacy.status.verified",
  dispensing: "pharmacy.status.dispensing",
  dispensed: "pharmacy.status.dispensed",
  administered: "pharmacy.status.administered",
  cancelled: "pharmacy.status.cancelled",
  expired: "pharmacy.status.expired",
};

const MEDICATION_PRIORITY_LABEL_KEYS: Record<MedicationPriority, TranslationKey> = {
  stat: "pharmacy.priority.stat",
  urgent: "pharmacy.priority.urgent",
  routine: "pharmacy.priority.routine",
};

const WARNING_TYPE_LABEL_KEYS: Record<MedicationWarningType, TranslationKey> = {
  interaction: "pharmacy.warning.interaction",
  allergy: "pharmacy.warning.allergy",
  controlled_substance: "pharmacy.warning.controlled_substance",
};

const WARNING_SEVERITY_LABEL_KEYS: Record<MedicationWarningSeverity, TranslationKey> = {
  info: "pharmacy.warning.info",
  warning: "pharmacy.warning.warning",
  critical: "pharmacy.warning.critical",
};

const ADMINISTRATION_STATUS_LABEL_KEYS: Record<MedicationAdministrationStatus, TranslationKey> = {
  administered: "pharmacy.administered.given",
  held: "pharmacy.administered.held",
  refused: "pharmacy.administered.refused",
  missed: "pharmacy.administered.missed",
};

const STATUS_VARIANTS: Record<MedicationOrderStatus, React.ComponentProps<typeof Badge>["variant"]> = {
  ordered: "secondary",
  verified: "default",
  dispensing: "warning",
  dispensed: "success",
  administered: "success",
  cancelled: "destructive",
  expired: "muted",
};

const STATUS_ICONS: Record<MedicationOrderStatus, typeof Pill> = {
  ordered: CircleDot,
  verified: BadgeCheck,
  dispensing: PackageCheck,
  dispensed: PackageCheck,
  administered: Syringe,
  cancelled: Ban,
  expired: Clock,
};

export function MedicationOrderStatusBadge({ status }: { status: MedicationOrderStatus }) {
  const { t } = useI18n();
  const Icon = STATUS_ICONS[status];
  return (
    <Badge variant={STATUS_VARIANTS[status]} aria-label={`${t("common.status")}: ${t(MEDICATION_STATUS_LABEL_KEYS[status])}`}>
      <Icon className="h-3 w-3" aria-hidden />
      {t(MEDICATION_STATUS_LABEL_KEYS[status])}
    </Badge>
  );
}

/**
 * Priority chip — color + ALL-CAPS for color-blind safety. STAT additionally
 * carries an alert icon so it stands out among a list of urgents.
 */
export function MedicationPriorityBadge({
  priority,
  className,
}: {
  priority: MedicationPriority;
  className?: string;
}) {
  const { t } = useI18n();
  if (priority === "stat") {
    return (
      <span
        className={cn(
          "inline-flex items-center gap-1 rounded-md border border-destructive/40 bg-destructive/15 px-1.5 py-0.5 text-[10px] font-semibold uppercase tracking-widest text-destructive",
          className,
        )}
        aria-label={`${t("common.priority")}: ${t(MEDICATION_PRIORITY_LABEL_KEYS.stat)}`}
      >
        <AlertTriangle className="h-3 w-3" aria-hidden />
        {t(MEDICATION_PRIORITY_LABEL_KEYS.stat)}
      </span>
    );
  }
  if (priority === "urgent") {
    return (
      <span
        className={cn(
          "inline-flex items-center gap-1 rounded-md border border-warning/40 bg-warning/15 px-1.5 py-0.5 text-[10px] font-semibold uppercase tracking-widest text-warning",
          className,
        )}
        aria-label={`${t("common.priority")}: ${t(MEDICATION_PRIORITY_LABEL_KEYS.urgent)}`}
      >
        {t(MEDICATION_PRIORITY_LABEL_KEYS.urgent)}
      </span>
    );
  }
  return (
    <span
      className={cn(
        "inline-flex items-center rounded-md border border-border bg-surface px-1.5 py-0.5 text-[10px] uppercase tracking-widest text-muted-foreground",
        className,
      )}
      aria-label={`${t("common.priority")}: ${t(MEDICATION_PRIORITY_LABEL_KEYS.routine)}`}
    >
      {t(MEDICATION_PRIORITY_LABEL_KEYS.routine)}
    </span>
  );
}

/**
 * Medication warning chip. Critical variants apply ring + bold so they break
 * scan even with a thousand neutral chips around them.
 */
interface WarningChipProps {
  severity: MedicationWarningSeverity;
  type?: MedicationWarningType;
  compact?: boolean;
  className?: string;
}

const WARNING_TYPE_ICONS: Record<MedicationWarningType, typeof AlertTriangle> = {
  interaction: AlertTriangle,
  allergy: HeartCrack,
  controlled_substance: ShieldAlert,
};

export function MedicationWarningBadge({ severity, type, compact, className }: WarningChipProps) {
  const { t } = useI18n();
  const Icon = type ? WARNING_TYPE_ICONS[type] : severity === "critical" ? ShieldAlert : AlertTriangle;
  const label = type ? t(WARNING_TYPE_LABEL_KEYS[type]) : t(WARNING_SEVERITY_LABEL_KEYS[severity]);

  if (severity === "critical") {
    const criticalLabel = `${t("pharmacy.warning.critical")} ${label}`;
    return (
      <span
        className={cn(
          "inline-flex items-center gap-1 rounded-md border border-destructive/60 bg-destructive/15 px-1.5 py-0.5 text-[10px] font-bold uppercase tracking-widest text-destructive ring-1 ring-destructive/40",
          className,
        )}
        role="status"
        aria-label={criticalLabel}
        title={criticalLabel}
      >
        <Icon className="h-3 w-3" aria-hidden />
        {compact ? label : criticalLabel}
      </span>
    );
  }
  if (severity === "warning") {
    return (
      <span
        className={cn(
          "inline-flex items-center gap-1 rounded-md border border-warning/40 bg-warning/10 px-1.5 py-0.5 text-[10px] uppercase tracking-widest text-warning",
          className,
        )}
        role="status"
        aria-label={label}
        title={label}
      >
        <Icon className="h-3 w-3" aria-hidden />
        {label}
      </span>
    );
  }
  return (
    <span
      className={cn(
        "inline-flex items-center gap-1 rounded-md border border-border bg-surface px-1.5 py-0.5 text-[10px] uppercase tracking-widest text-muted-foreground",
        className,
      )}
      role="status"
      aria-label={label}
      title={label}
    >
      <Icon className="h-3 w-3" aria-hidden />
      {label}
    </span>
  );
}

/**
 * Controlled-substance chip — gets ring + bold treatment because DEA-scheduled
 * drugs require witness signatures and stricter audit per controlled-substance
 * SOP.
 */
export function ControlledSubstanceBadge({
  schedule,
  className,
}: {
  schedule?: string;
  className?: string;
}) {
  const { t } = useI18n();
  const controlledLabel = schedule
    ? t("pharmacy.controlledSubstanceSchedule", { schedule })
    : t("pharmacy.controlledSubstance");

  return (
    <span
      className={cn(
        "inline-flex items-center gap-1 rounded-md border border-warning/50 bg-warning/15 px-1.5 py-0.5 text-[10px] font-semibold uppercase tracking-widest text-warning ring-1 ring-warning/30",
        className,
      )}
      aria-label={controlledLabel}
      title={controlledLabel}
    >
      <ShieldAlert className="h-3 w-3" aria-hidden />
      {schedule ? `${t("pharmacy.controlled")} ${schedule}` : t("pharmacy.controlled")}
    </span>
  );
}

/**
 * High-alert chip — used for medications with a high risk of significant harm
 * (insulin, anticoagulants, opioids, paralytics). Always destructive tone.
 */
export function HighAlertMedicationBadge({ className }: { className?: string }) {
  const { t } = useI18n();
  return (
    <span
      className={cn(
        "inline-flex items-center gap-1 rounded-md border border-destructive/60 bg-destructive/15 px-1.5 py-0.5 text-[10px] font-bold uppercase tracking-widest text-destructive ring-1 ring-destructive/40",
        className,
      )}
      aria-label={t("pharmacy.highAlertMedication")}
      title={t("pharmacy.highAlertMedication")}
    >
      <AlertTriangle className="h-3 w-3" aria-hidden />
      {t("pharmacy.highAlert")}
    </span>
  );
}

/**
 * Allergy chip — surfaced in dispense/administer dialogs and on warning panel.
 * Always destructive treatment regardless of severity, since "patient has
 * allergy" is itself a safety signal.
 */
export function AllergyChip({
  allergies,
  className,
}: {
  allergies: string[] | string | undefined | null;
  className?: string;
}) {
  const { t } = useI18n();
  const list = (() => {
    if (!allergies) return [] as string[];
    if (Array.isArray(allergies)) return allergies;
    return allergies
      .split(/[,;]/)
      .map((value) => value.trim())
      .filter(Boolean);
  })();
  if (list.length === 0) {
    return (
      <span
        className={cn(
          "inline-flex items-center gap-1 rounded-md border border-border bg-surface px-1.5 py-0.5 text-[10px] font-semibold uppercase tracking-widest text-muted-foreground",
          className,
        )}
        aria-label={t("pharmacy.noKnownDrugAllergies")}
        title={t("pharmacy.noKnownDrugAllergies")}
      >
        {t("pharmacy.nkda")}
      </span>
    );
  }
  return (
    <span
      className={cn(
        "inline-flex items-center gap-1 rounded-md border border-destructive/50 bg-destructive/10 px-1.5 py-0.5 text-[10px] font-semibold uppercase tracking-widest text-destructive",
        className,
      )}
      aria-label={t("pharmacy.patientAllergies", { list: list.join(", ") })}
      title={list.join(", ")}
    >
      <HeartCrack className="h-3 w-3" aria-hidden />
      {t("pharmacy.allergyList", { list: list.slice(0, 2).join(", ") })}
      {list.length > 2 ? ` +${list.length - 2}` : ""}
    </span>
  );
}

/**
 * Administration status chip — used on the MAR rows and history. Every status
 * has a distinct icon so refused/held/missed don't get confused with given.
 */
const ADMIN_VARIANTS: Record<MedicationAdministrationStatus, React.ComponentProps<typeof Badge>["variant"]> = {
  administered: "success",
  held: "warning",
  refused: "destructive",
  missed: "destructive",
};

const ADMIN_ICONS: Record<MedicationAdministrationStatus, typeof Syringe> = {
  administered: Syringe,
  held: Clock,
  refused: Ban,
  missed: AlertTriangle,
};

export function AdministrationStatusBadge({ status }: { status: MedicationAdministrationStatus }) {
  const { t } = useI18n();
  const Icon = ADMIN_ICONS[status];
  return (
    <Badge variant={ADMIN_VARIANTS[status]} aria-label={t(ADMINISTRATION_STATUS_LABEL_KEYS[status])}>
      <Icon className="h-3 w-3" aria-hidden />
      {t(ADMINISTRATION_STATUS_LABEL_KEYS[status])}
    </Badge>
  );
}

/**
 * Verified dot used inline next to a value to show pharmacist verification.
 */
export function VerifiedDot({ verified }: { verified?: boolean }) {
  const { t } = useI18n();
  return verified ? (
    <span
      className="inline-flex h-4 w-4 items-center justify-center rounded-full bg-success/15 text-success"
      title={t("pharmacy.verifiedDot")}
      aria-label={t("pharmacy.verifiedDot")}
    >
      <CheckCircle2 className="h-2.5 w-2.5" />
    </span>
  ) : (
    <span
      className="inline-flex h-4 w-4 items-center justify-center rounded-full border border-dashed border-border text-muted-foreground"
      title={t("pharmacy.pendingVerification")}
      aria-label={t("pharmacy.pendingVerification")}
    >
      <Clock className="h-2.5 w-2.5" />
    </span>
  );
}
