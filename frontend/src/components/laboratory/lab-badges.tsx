import { AlertTriangle, ArrowDown, ArrowUp, Check, Clock } from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { cn } from "@/lib/utils/cn";
import {
  type LabOrderStatus,
  type LabPriority,
  type ResultFlag,
} from "@/types/laboratory";

/* ── order status ─────────────────────────────────────────────── */

const ORDER_LABEL: Record<LabOrderStatus, string> = {
  requested: "Requested",
  collected: "Collected",
  in_lab: "In lab",
  processing: "Processing",
  result_pending: "Pending verify",
  resulted: "Resulted",
  cancelled: "Cancelled",
};

const ORDER_VARIANT: Record<
  LabOrderStatus,
  React.ComponentProps<typeof Badge>["variant"]
> = {
  requested: "muted",
  collected: "warning",
  in_lab: "default",
  processing: "default",
  result_pending: "warning",
  resulted: "success",
  cancelled: "destructive",
};

export function LabOrderStatusBadge({ status }: { status: LabOrderStatus }) {
  return <Badge variant={ORDER_VARIANT[status]}>{ORDER_LABEL[status]}</Badge>;
}

/* ── priority — combines color + ALL-CAPS text for color-blind safety ── */

const PRIORITY_META: Record<
  LabPriority,
  {
    label: string;
    tone: string;
  }
> = {
  stat: {
    label: "STAT",
    tone:
      "border-destructive/40 bg-destructive/15 text-destructive font-semibold",
  },
  urgent: {
    label: "URGENT",
    tone: "border-warning/40 bg-warning/15 text-warning font-semibold",
  },
  routine: {
    label: "Routine",
    tone: "border-border bg-surface text-muted-foreground",
  },
};

export function LabPriorityBadge({
  priority,
  className,
}: {
  priority: LabPriority;
  className?: string;
}) {
  const meta = PRIORITY_META[priority];
  return (
    <span
      className={cn(
        "inline-flex items-center gap-1 rounded-md border px-1.5 py-0.5 text-[10px] uppercase tracking-widest",
        meta.tone,
        className,
      )}
      aria-label={`Priority: ${meta.label}`}
    >
      {priority === "stat" ? (
        <AlertTriangle className="h-3 w-3" aria-hidden />
      ) : null}
      {meta.label}
    </span>
  );
}

/* ── result flag — color-blind safe ───────────────────────────────── */

/**
 * Every variant pairs color with a distinct icon and label so the badge
 * stays legible for users with color-vision deficiency.
 *
 *   normal         · plain text, no icon  (least visual weight)
 *   low / high     · ↓/↑ arrow + L/H letter
 *   critical_*     · ⚠ alert triangle + "CRITICAL" + bold + ring border
 *   abnormal       · ! + "ABN" — used for qualitative positives
 *   pending        · ⌛ clock — value not yet entered
 */

const FLAG_META: Record<
  ResultFlag,
  {
    label: string;
    short: string;
    Icon: React.ComponentType<{ className?: string }> | null;
    classes: string;
  }
> = {
  normal: {
    label: "Within range",
    short: "—",
    Icon: null,
    classes: "text-muted-foreground",
  },
  low: {
    label: "Below reference",
    short: "L",
    Icon: ArrowDown,
    classes:
      "border-warning/40 bg-warning/10 text-warning",
  },
  high: {
    label: "Above reference",
    short: "H",
    Icon: ArrowUp,
    classes:
      "border-warning/40 bg-warning/10 text-warning",
  },
  critical_low: {
    label: "Critical low",
    short: "↓!",
    Icon: AlertTriangle,
    classes:
      "border-destructive/60 bg-destructive/15 text-destructive ring-1 ring-destructive/40 font-bold",
  },
  critical_high: {
    label: "Critical high",
    short: "↑!",
    Icon: AlertTriangle,
    classes:
      "border-destructive/60 bg-destructive/15 text-destructive ring-1 ring-destructive/40 font-bold",
  },
  abnormal: {
    label: "Abnormal",
    short: "ABN",
    Icon: AlertTriangle,
    classes: "border-warning/40 bg-warning/10 text-warning",
  },
  pending: {
    label: "Pending",
    short: "PEND",
    Icon: Clock,
    classes: "border-border bg-surface text-muted-foreground",
  },
};

interface ResultFlagChipProps {
  flag: ResultFlag;
  compact?: boolean;
  className?: string;
}

export function ResultFlagChip({ flag, compact, className }: ResultFlagChipProps) {
  const meta = FLAG_META[flag];
  if (flag === "normal" && compact) {
    return (
      <span className="text-xs text-muted-foreground" aria-label="Within range">
        —
      </span>
    );
  }
  const Icon = meta.Icon;
  return (
    <span
      className={cn(
        "inline-flex items-center gap-1 rounded-md border px-1.5 py-0.5 text-[10px] uppercase tracking-widest",
        meta.classes,
        className,
      )}
      role="status"
      aria-label={meta.label}
      title={meta.label}
    >
      {Icon ? <Icon className="h-3 w-3" aria-hidden /> : null}
      {compact ? meta.short : meta.label}
    </span>
  );
}

/* ── verification dot — used inline next to a value ──────────────── */

interface VerificationDotProps {
  verifiedAt?: string;
  className?: string;
}

export function VerificationDot({ verifiedAt, className }: VerificationDotProps) {
  return verifiedAt ? (
    <span
      className={cn(
        "inline-flex h-4 w-4 items-center justify-center rounded-full bg-success/15 text-success",
        className,
      )}
      title={`Verified ${verifiedAt}`}
      aria-label="Verified"
    >
      <Check className="h-2.5 w-2.5" />
    </span>
  ) : (
    <span
      className={cn(
        "inline-flex h-4 w-4 items-center justify-center rounded-full border border-dashed border-border text-muted-foreground",
        className,
      )}
      title="Pending verification"
      aria-label="Pending verification"
    >
      <Clock className="h-2.5 w-2.5" />
    </span>
  );
}
