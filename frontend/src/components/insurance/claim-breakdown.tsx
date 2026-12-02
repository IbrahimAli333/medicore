"use client";

import { useI18n } from "@/i18n";
import { cn } from "@/lib/utils/cn";
import { formatCurrency } from "@/lib/utils/format";
import { type Claim } from "@/types/insurance";

interface ClaimBreakdownProps {
  claim: Claim;
  className?: string;
}

/**
 * Horizontal stacked bar showing where each dollar of a billed claim ends up:
 *   Payer paid · Patient responsibility · Adjustments (billed − allowed) ·
 *   Outstanding (allowed − paid − patient owed).
 *
 * Mirrors the layout RCM staff expect from Epic / Cerner posting screens.
 */
export function ClaimBreakdown({ claim, className }: ClaimBreakdownProps) {
  const { t } = useI18n();
  const billed = claim.billedAmount || 0;
  const allowed = claim.allowedAmount || 0;
  const paid = claim.payerPaidAmount || 0;
  const patient = claim.patientResponsibilityAmount || 0;
  const adjustment = Math.max(0, billed - allowed);
  const outstanding = Math.max(0, allowed - paid - patient);

  const total = Math.max(1, billed); // avoid div-by-zero
  const widths = {
    paid: (paid / total) * 100,
    patient: (patient / total) * 100,
    adjustment: (adjustment / total) * 100,
    outstanding: (outstanding / total) * 100,
  };

  return (
    <div className={cn("space-y-2", className)}>
      <div className="flex h-2 w-full overflow-hidden rounded-full bg-muted">
        <Seg width={widths.paid} className="bg-success" title={`${t("pages.insurance.payerPaid")} · ${formatCurrency(paid)}`} />
        <Seg width={widths.patient} className="bg-warning" title={`${t("pages.insurance.patientResponsibility")} · ${formatCurrency(patient)}`} />
        <Seg width={widths.adjustment} className="bg-muted-foreground/40" title={`${t("insurance.claimBreakdown.adjustment")} · ${formatCurrency(adjustment)}`} />
        <Seg width={widths.outstanding} className="bg-destructive" title={`${t("insurance.claimBreakdown.outstanding")} · ${formatCurrency(outstanding)}`} />
      </div>
      <div className="grid grid-cols-2 gap-2 text-[11px] sm:grid-cols-4">
        <Legend tone="success" label={t("pages.insurance.payerPaid")} value={paid} />
        <Legend tone="warning" label={t("insurance.claimBreakdown.patientOwes")} value={patient} />
        <Legend tone="muted" label={t("insurance.claimBreakdown.adjustment")} value={adjustment} />
        <Legend tone="destructive" label={t("insurance.claimBreakdown.outstanding")} value={outstanding} bold />
      </div>
    </div>
  );
}

function Seg({
  width,
  className,
  title,
}: {
  width: number;
  className: string;
  title: string;
}) {
  if (width <= 0) return null;
  return (
    <div
      className={cn("h-full", className)}
      style={{ width: `${width}%` }}
      title={title}
      aria-label={title}
    />
  );
}

function Legend({
  tone,
  label,
  value,
  bold,
}: {
  tone: "success" | "warning" | "muted" | "destructive";
  label: string;
  value: number;
  bold?: boolean;
}) {
  const dotTone =
    tone === "success"
      ? "bg-success"
      : tone === "warning"
      ? "bg-warning"
      : tone === "destructive"
      ? "bg-destructive"
      : "bg-muted-foreground/40";
  return (
    <div className="flex items-center gap-1.5">
      <span className={cn("h-2 w-2 shrink-0 rounded-full", dotTone)} aria-hidden />
      <span className="text-muted-foreground">{label}:</span>
      <span className={cn("font-mono tabular-nums", bold && "font-semibold text-foreground")}>
        {formatCurrency(value)}
      </span>
    </div>
  );
}
