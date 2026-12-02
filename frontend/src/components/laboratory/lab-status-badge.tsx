"use client";

import {
  AlertTriangle,
  ArrowDown,
  ArrowUp,
  CheckCircle2,
  Circle,
  Clock3,
  Dot,
  Microscope,
  PauseCircle,
  Truck,
} from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { useI18n, type TranslationKey } from "@/i18n";
import { cn } from "@/lib/utils/cn";
import {
  type LabOrderStatus,
  type LabPriority,
  type ResultFlag,
  type SpecimenStatus,
} from "@/types/laboratory";

const ORDER_STATUS: Record<
  LabOrderStatus,
  { labelKey: TranslationKey; className: string; icon: typeof Circle }
> = {
  requested: {
    labelKey: "pages.laboratory.awaitingCollection",
    className: "border-warning/30 bg-warning/10 text-warning",
    icon: Clock3,
  },
  collected: {
    labelKey: "lab.status.collected",
    className: "border-primary/30 bg-primary/10 text-primary",
    icon: CheckCircle2,
  },
  in_lab: {
    labelKey: "lab.status.in_lab",
    className: "border-primary/30 bg-primary/10 text-primary",
    icon: Microscope,
  },
  processing: {
    labelKey: "lab.status.processing",
    className: "border-primary/30 bg-primary/10 text-primary",
    icon: Microscope,
  },
  result_pending: {
    labelKey: "lab.status.result_pending",
    className: "border-warning/30 bg-warning/10 text-warning",
    icon: PauseCircle,
  },
  resulted: {
    labelKey: "lab.status.resulted",
    className: "border-success/30 bg-success/10 text-success",
    icon: CheckCircle2,
  },
  cancelled: {
    labelKey: "lab.status.cancelled",
    className: "border-muted bg-muted text-muted-foreground",
    icon: Circle,
  },
};

const SPECIMEN_STATUS: Record<
  SpecimenStatus,
  { labelKey: TranslationKey; className: string; icon: typeof Circle }
> = {
  ordered: {
    labelKey: "lab.specimen.ordered",
    className: "border-warning/30 bg-warning/10 text-warning",
    icon: Clock3,
  },
  collected: {
    labelKey: "lab.specimen.collected",
    className: "border-primary/30 bg-primary/10 text-primary",
    icon: CheckCircle2,
  },
  in_transit: {
    labelKey: "lab.specimen.in_transit",
    className: "border-primary/30 bg-primary/10 text-primary",
    icon: Truck,
  },
  received: {
    labelKey: "lab.specimen.received",
    className: "border-primary/30 bg-primary/10 text-primary",
    icon: Microscope,
  },
  processing: {
    labelKey: "lab.specimen.processing",
    className: "border-primary/30 bg-primary/10 text-primary",
    icon: Microscope,
  },
  stored: {
    labelKey: "lab.specimen.stored",
    className: "border-success/30 bg-success/10 text-success",
    icon: CheckCircle2,
  },
  discarded: {
    labelKey: "lab.specimen.discarded",
    className: "border-muted bg-muted text-muted-foreground",
    icon: Circle,
  },
};

const RESULT_FLAGS: Record<
  ResultFlag,
  { labelKey: TranslationKey; className: string; icon: typeof Circle }
> = {
  normal: {
    labelKey: "lab.flag.normal",
    className: "border-success/30 bg-success/10 text-success",
    icon: CheckCircle2,
  },
  low: {
    labelKey: "lab.flag.low",
    className: "border-warning/30 bg-warning/10 text-warning",
    icon: ArrowDown,
  },
  high: {
    labelKey: "lab.flag.high",
    className: "border-warning/30 bg-warning/10 text-warning",
    icon: ArrowUp,
  },
  critical_low: {
    labelKey: "lab.flag.critical_low",
    className:
      "border-destructive/70 bg-destructive/10 text-destructive ring-2 ring-destructive/20",
    icon: AlertTriangle,
  },
  critical_high: {
    labelKey: "lab.flag.critical_high",
    className:
      "border-destructive/70 bg-destructive/10 text-destructive ring-2 ring-destructive/20",
    icon: AlertTriangle,
  },
  abnormal: {
    labelKey: "lab.flag.abnormal",
    className: "border-warning/40 bg-warning/10 text-warning",
    icon: Dot,
  },
  pending: {
    labelKey: "lab.flag.pending",
    className: "border-muted bg-muted text-muted-foreground",
    icon: Clock3,
  },
};

export function LabOrderStatusBadge({ status }: { status: LabOrderStatus }) {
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

export function LabPriorityBadge({ priority }: { priority: LabPriority }) {
  const { t } = useI18n();
  if (priority === "stat") {
    return (
      <Badge
        variant="outline"
        className="border-destructive/70 bg-destructive/10 font-semibold text-destructive ring-2 ring-destructive/20"
      >
        <AlertTriangle className="h-3 w-3" />
        {t("lab.priority.stat")}
      </Badge>
    );
  }

  if (priority === "urgent") {
    return (
      <Badge variant="outline" className="border-warning/40 bg-warning/10 text-warning">
        <Clock3 className="h-3 w-3" />
        {t("lab.priority.urgent")}
      </Badge>
    );
  }

  return (
    <Badge variant="outline" className="border-muted bg-muted text-muted-foreground">
      {t("lab.priority.routine")}
    </Badge>
  );
}

export function SpecimenStatusBadge({ status }: { status: SpecimenStatus }) {
  const { t } = useI18n();
  const meta = SPECIMEN_STATUS[status];
  const Icon = meta.icon;

  return (
    <Badge variant="outline" className={cn("whitespace-nowrap", meta.className)}>
      <Icon className="h-3 w-3" />
      {t(meta.labelKey)}
    </Badge>
  );
}

export function ResultFlagBadge({ flag }: { flag: ResultFlag }) {
  const { t } = useI18n();
  const meta = RESULT_FLAGS[flag];
  const Icon = meta.icon;

  return (
    <Badge
      variant="outline"
      className={cn(
        "whitespace-nowrap font-medium",
        flag.startsWith("critical") && "uppercase tracking-wide",
        meta.className,
      )}
    >
      <Icon className="h-3 w-3" />
      {t(meta.labelKey)}
    </Badge>
  );
}
