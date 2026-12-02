import {
  CalendarClock,
  CheckCircle2,
  ClipboardCheck,
  LogOut,
  Stethoscope,
  UserCheck,
  XCircle,
  type LucideIcon,
} from "lucide-react";

import { StatusDot, type StatusTone } from "@/components/shared/status-dot";
import { useI18n, type TranslationKey } from "@/i18n";
import { cn } from "@/lib/utils/cn";
import { type VisitStatus } from "@/types/visit";

const TONE: Record<VisitStatus, StatusTone> = {
  scheduled: "muted",
  checked_in: "warning",
  triaged: "primary",
  with_provider: "primary",
  ready_for_discharge: "success",
  completed: "success",
  left_without_being_seen: "destructive",
  cancelled: "destructive",
};

const LABEL_KEY: Record<VisitStatus, TranslationKey> = {
  scheduled: "visits.status.scheduled",
  checked_in: "visits.status.checked_in",
  triaged: "visits.status.triaged",
  with_provider: "visits.status.with_provider",
  ready_for_discharge: "visits.status.ready_for_discharge",
  completed: "visits.status.completed",
  left_without_being_seen: "visits.status.left_without_being_seen",
  cancelled: "visits.status.cancelled",
};

const ICON: Record<VisitStatus, LucideIcon> = {
  scheduled: CalendarClock,
  checked_in: UserCheck,
  triaged: ClipboardCheck,
  with_provider: Stethoscope,
  ready_for_discharge: LogOut,
  completed: CheckCircle2,
  left_without_being_seen: XCircle,
  cancelled: XCircle,
};

interface VisitStatusBadgeProps {
  status: VisitStatus;
  className?: string;
}

export function VisitStatusBadge({ status, className }: VisitStatusBadgeProps) {
  const { t } = useI18n();
  const Icon = ICON[status];
  return (
    <span
      className={cn(
        "inline-flex items-center gap-2 rounded-full border border-border bg-surface-elevated px-2.5 py-0.5 text-xs",
        className,
      )}
    >
      <StatusDot
        tone={TONE[status]}
        pulse={status === "with_provider" || status === "triaged"}
      />
      <Icon className="h-3.5 w-3.5" aria-hidden="true" />
      {t(LABEL_KEY[status])}
    </span>
  );
}
