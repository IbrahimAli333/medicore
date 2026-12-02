"use client";

import {
  AlertTriangle,
  CheckCircle2,
  Clock3,
  Circle,
  PauseCircle,
  Radiation,
  ScanLine,
  UserCheck,
} from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { useI18n, type TranslationKey } from "@/i18n";
import { cn } from "@/lib/utils/cn";
import {
  type FindingSeverity,
  type ImagingModality,
  type ImagingOrderStatus,
  type ImagingPriority,
  type ReportStatus,
} from "@/types/imaging";

const ORDER_STATUS: Record<
  ImagingOrderStatus,
  { labelKey: TranslationKey; className: string; icon: typeof Circle }
> = {
  ordered: {
    labelKey: "imaging.status.ordered",
    className: "border-warning/30 bg-warning/10 text-warning",
    icon: Clock3,
  },
  scheduled: {
    labelKey: "imaging.status.scheduled",
    className: "border-primary/30 bg-primary/10 text-primary",
    icon: Clock3,
  },
  checked_in: {
    labelKey: "imaging.status.checked_in",
    className: "border-primary/30 bg-primary/10 text-primary",
    icon: UserCheck,
  },
  in_progress: {
    labelKey: "imaging.status.in_progress",
    className: "border-primary/30 bg-primary/10 text-primary",
    icon: ScanLine,
  },
  completed: {
    labelKey: "imaging.status.completed",
    className: "border-success/30 bg-success/10 text-success",
    icon: CheckCircle2,
  },
  cancelled: {
    labelKey: "imaging.status.cancelled",
    className: "border-muted bg-muted text-muted-foreground",
    icon: Circle,
  },
};

const REPORT_STATUS: Record<ReportStatus, { labelKey: TranslationKey; className: string }> = {
  draft: {
    labelKey: "imaging.report.draft",
    className: "border-warning/30 bg-warning/10 text-warning",
  },
  final: {
    labelKey: "imaging.report.final",
    className: "border-success/30 bg-success/10 text-success",
  },
  amended: {
    labelKey: "imaging.report.amended",
    className: "border-primary/30 bg-primary/10 text-primary",
  },
};

export function ImagingOrderStatusBadge({ status }: { status: ImagingOrderStatus }) {
  const { t } = useI18n();
  const meta = ORDER_STATUS[status];
  const Icon = meta.icon;
  return (
    <Badge variant="outline" className={cn("whitespace-nowrap", meta.className)}>
      <Icon className="h-3 w-3" />
      {t(meta.labelKey)}
    </Badge>
  );
}

export function ImagingPriorityBadge({ priority }: { priority: ImagingPriority }) {
  const { t } = useI18n();
  if (priority === "stat") {
    return (
      <Badge
        variant="outline"
        className="border-destructive/70 bg-destructive/10 font-semibold text-destructive ring-2 ring-destructive/20"
      >
        <AlertTriangle className="h-3 w-3" />
        {t("imaging.priority.stat")}
      </Badge>
    );
  }
  if (priority === "urgent") {
    return (
      <Badge variant="outline" className="border-warning/40 bg-warning/10 text-warning">
        <Clock3 className="h-3 w-3" />
        {t("imaging.priority.urgent")}
      </Badge>
    );
  }
  return (
    <Badge variant="outline" className="border-muted bg-muted text-muted-foreground">
      {t("imaging.priority.routine")}
    </Badge>
  );
}

export function ModalityChip({ modality }: { modality: ImagingModality }) {
  const nuclear = modality === "Nuclear medicine";
  return (
    <Badge
      variant="outline"
      className={cn(
        "whitespace-nowrap font-mono text-[11px]",
        nuclear ? "border-warning/30 bg-warning/10 text-warning" : "border-primary/30 bg-primary/10 text-primary",
      )}
    >
      {nuclear ? <Radiation className="h-3 w-3" /> : <ScanLine className="h-3 w-3" />}
      {modality}
    </Badge>
  );
}

export function ReportStatusBadge({ status }: { status?: ReportStatus }) {
  const { t } = useI18n();
  if (!status) {
    return (
      <Badge variant="outline" className="border-muted bg-muted text-muted-foreground">
        <PauseCircle className="h-3 w-3" />
        {t("imaging.report.unread")}
      </Badge>
    );
  }
  const meta = REPORT_STATUS[status];
  return (
    <Badge variant="outline" className={cn("whitespace-nowrap", meta.className)}>
      {t(meta.labelKey)}
    </Badge>
  );
}

export function FindingSeverityChip({ severity }: { severity: FindingSeverity }) {
  const { t } = useI18n();
  const critical = severity === "critical";
  return (
    <Badge
      variant="outline"
      className={cn(
        "whitespace-nowrap font-semibold uppercase tracking-wide",
        critical
          ? "border-destructive/70 bg-destructive/10 text-destructive ring-2 ring-destructive/20"
          : "border-warning/40 bg-warning/10 text-warning",
      )}
    >
      <AlertTriangle className="h-3 w-3" />
      {critical ? t("imaging.finding.critical") : t("imaging.finding.urgent")}
    </Badge>
  );
}
