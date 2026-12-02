import { cn } from "@/lib/utils/cn";
import { useI18n, type TranslationKey } from "@/i18n";
import { type AcuityLevel } from "@/types/visit";

const TONE: Record<AcuityLevel, string> = {
  1: "bg-destructive/20 text-destructive border-destructive/40",
  2: "bg-destructive/10 text-destructive border-destructive/30",
  3: "bg-warning/15 text-warning border-warning/30",
  4: "bg-primary/10 text-primary border-primary/30",
  5: "bg-muted text-muted-foreground border-border",
};

const LABEL_KEY: Record<AcuityLevel, TranslationKey> = {
  1: "visits.acuity.1",
  2: "visits.acuity.2",
  3: "visits.acuity.3",
  4: "visits.acuity.4",
  5: "visits.acuity.5",
};

interface AcuityBadgeProps {
  level?: AcuityLevel;
  compact?: boolean;
  className?: string;
}

export function AcuityBadge({ level, compact, className }: AcuityBadgeProps) {
  const { t } = useI18n();

  if (!level) {
    return (
      <span
        className={cn(
          "inline-flex items-center rounded-md border border-dashed border-border px-2 py-0.5 text-[11px] text-muted-foreground",
          className,
        )}
      >
        {t("visits.noTriage")}
      </span>
    );
  }
  const label = t(LABEL_KEY[level]);

  return (
    <span
      className={cn(
        "inline-flex items-center gap-1 rounded-md border px-2 py-0.5 text-[11px] font-medium",
        TONE[level],
        className,
      )}
      title={`ESI ${level} · ${label}`}
    >
      <span className="font-mono">ESI {level}</span>
      {!compact ? (
        <span className="ml-1 hidden text-[10px] sm:inline">
          {label}
        </span>
      ) : null}
    </span>
  );
}
