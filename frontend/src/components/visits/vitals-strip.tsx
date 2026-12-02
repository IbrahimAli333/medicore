import { cn } from "@/lib/utils/cn";
import { useI18n } from "@/i18n";
import { type Vitals } from "@/types/visit";

interface VitalsStripProps {
  vitals?: Vitals;
  className?: string;
}

/**
 * Compact one-line vitals readout. Renders dashes for missing values; flags
 * out-of-range numbers with a warning color. Thresholds here are demo-level —
 * connect to org-specific clinical ranges before going to production.
 */
export function VitalsStrip({ vitals, className }: VitalsStripProps) {
  const { t } = useI18n();

  if (!vitals) {
    return (
      <p className={cn("text-xs text-muted-foreground", className)}>
        {t("vitals.none")}
      </p>
    );
  }

  return (
    <div
      className={cn(
        "grid grid-cols-3 gap-2 text-xs sm:grid-cols-6",
        className,
      )}
    >
      <Stat
        label={t("vitals.temp")}
        value={vitals.temperatureC != null ? `${vitals.temperatureC.toFixed(1)} °C` : "—"}
        flagged={
          vitals.temperatureC != null &&
          (vitals.temperatureC >= 38.0 || vitals.temperatureC <= 35.0)
        }
      />
      <Stat
        label={t("vitals.hr")}
        value={vitals.heartRate != null ? `${vitals.heartRate} ${t("vitals.unit.bpm")}` : "—"}
        flagged={
          vitals.heartRate != null &&
          (vitals.heartRate > 100 || vitals.heartRate < 50)
        }
      />
      <Stat
        label={t("vitals.bp")}
        value={
          vitals.systolic != null && vitals.diastolic != null
            ? `${vitals.systolic}/${vitals.diastolic}`
            : "—"
        }
        flagged={
          vitals.systolic != null &&
          (vitals.systolic >= 140 || vitals.systolic <= 90)
        }
      />
      <Stat
        label={t("vitals.spo2")}
        value={vitals.spo2 != null ? `${vitals.spo2}%` : "—"}
        flagged={vitals.spo2 != null && vitals.spo2 < 94}
      />
      <Stat
        label={t("vitals.rr")}
        value={vitals.respiratoryRate != null ? `${vitals.respiratoryRate}${t("vitals.unit.perMinute")}` : "—"}
        flagged={
          vitals.respiratoryRate != null &&
          (vitals.respiratoryRate > 22 || vitals.respiratoryRate < 10)
        }
      />
      <Stat
        label={t("vitals.pain")}
        value={vitals.painScore != null ? `${vitals.painScore}/10` : "—"}
        flagged={vitals.painScore != null && vitals.painScore >= 7}
      />
    </div>
  );
}

function Stat({
  label,
  value,
  flagged,
}: {
  label: string;
  value: string;
  flagged?: boolean;
}) {
  return (
    <div className="flex flex-col">
      <span className="text-[10px] uppercase tracking-widest text-muted-foreground">
        {label}
      </span>
      <span
        className={cn(
          "font-mono tabular-nums",
          flagged && "text-destructive font-semibold",
        )}
      >
        {value}
      </span>
    </div>
  );
}
