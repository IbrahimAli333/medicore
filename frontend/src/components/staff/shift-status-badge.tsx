import { StatusDot, type StatusTone } from "@/components/shared/status-dot";
import { useI18n, type TranslationKey } from "@/i18n";
import { cn } from "@/lib/utils/cn";
import { type ShiftStatus } from "@/types/staff";

const TONE: Record<ShiftStatus, StatusTone> = {
  on_duty: "success",
  on_call: "primary",
  break: "warning",
  off: "muted",
};

const LABEL: Record<ShiftStatus, TranslationKey> = {
  on_duty: "common.onDuty",
  on_call: "common.onCall",
  break: "common.onBreak",
  off: "common.off",
};

interface ShiftStatusBadgeProps {
  status: ShiftStatus;
  className?: string;
}

export function ShiftStatusBadge({ status, className }: ShiftStatusBadgeProps) {
  const { t } = useI18n();
  return (
    <span
      className={cn(
        "inline-flex items-center gap-2 rounded-full border border-border bg-surface-elevated px-2.5 py-0.5 text-xs",
        className,
      )}
    >
      <StatusDot tone={TONE[status]} pulse={status === "on_duty"} />
      {t(LABEL[status])}
    </span>
  );
}
