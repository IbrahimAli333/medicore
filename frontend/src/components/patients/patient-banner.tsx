"use client";

import { AlertTriangle, Cake, ShieldAlert, Wallet } from "lucide-react";
import Link from "next/link";

import { Avatar, AvatarFallback } from "@/components/ui/avatar";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { routes } from "@/config/routes";
import { useI18n } from "@/i18n";
import { cn } from "@/lib/utils/cn";
import { formatDate, initials } from "@/lib/utils/format";
import { deriveAge, patientDisplayName } from "@/lib/utils/patient";
import { type Patient } from "@/types/patient";

interface PatientBannerProps {
  patient: Patient;
  /** Operational flag rendered as a prominent chip on the right. */
  status?: {
    label: string;
    tone: "default" | "warning" | "success" | "destructive" | "muted";
  };
  /** Inline action slot. Use for "Check in", "Open chart", "End visit". */
  actions?: React.ReactNode;
  /** When true, omits the chart link (e.g. when already on the chart). */
  hideOpenChart?: boolean;
  className?: string;
  /** Compact density: smaller avatar, single-line stats. */
  compact?: boolean;
  /** Sticky to the top of the scrolling page area. */
  sticky?: boolean;
}

/**
 * Epic-style patient banner. Always shows: name (LAST, First M.), MRN,
 * DOB + age, sex, allergies (red), primary insurance, and the most recent
 * operational chip (waiting, in visit, discharged). Stays visible while the
 * receptionist scrolls through the chart or check-in flow.
 */
export function PatientBanner({
  patient,
  status,
  actions,
  hideOpenChart,
  className,
  compact,
  sticky,
}: PatientBannerProps) {
  const { t, locale } = useI18n();
  const age = deriveAge(patient.dateOfBirth);
  const allergies = patient.allergies ?? [];
  const hasAllergies = allergies.length > 0;
  const noKnownAllergies = allergies.length === 0;

  return (
    <section
      aria-label={`${t("patientBanner.label")}: ${patient.firstName} ${patient.lastName}`}
      className={cn(
        "z-20 flex items-center gap-3 rounded-lg border border-border bg-surface-elevated px-3 shadow-sm",
        compact ? "py-1.5" : "py-2",
        sticky && "sticky top-14 backdrop-blur",
        className,
      )}
    >
      <Avatar className={compact ? "h-8 w-8" : "h-10 w-10"}>
        <AvatarFallback className="bg-primary/15 text-primary text-xs">
          {initials(`${patient.firstName} ${patient.lastName}`)}
        </AvatarFallback>
      </Avatar>

      {/* identity */}
      <div className="flex min-w-0 flex-col leading-tight">
        <p className="truncate font-semibold">
          {patientDisplayName(patient)}
        </p>
        <p className="truncate text-[11px] text-muted-foreground">
          <span className="font-mono">{t("common.mrn")} {patient.mrn}</span>
          <span className="mx-1.5 text-border">·</span>
          <span>
            {age != null ? `${age} ${t("common.yearsShort")}` : "—"} {sexAbbrevLabel(patient.sex, t)}
          </span>
          {patient.dateOfBirth ? (
            <>
              <span className="mx-1.5 text-border">·</span>
              <span className="inline-flex items-center gap-1">
                <Cake className="h-3 w-3 opacity-70" />
                {formatDate(patient.dateOfBirth, "d MMM yyyy", locale)}
              </span>
            </>
          ) : null}
        </p>
      </div>

      {/* Allergies are safety-critical — render the chip on every breakpoint
          so a phone user never misses a known allergy. NKDA + insurance are
          allowed to collapse on smaller screens to save space. */}
      {hasAllergies ? (
        <span
          className="inline-flex shrink-0 items-center gap-1 rounded-md border border-destructive/40 bg-destructive/10 px-1.5 py-0.5 text-[11px] font-semibold text-destructive"
          title={allergies.join(", ")}
        >
          <AlertTriangle className="h-3 w-3" />
          <span className="hidden sm:inline">{t("patientBanner.allergy")} · </span>
          {allergies.slice(0, 2).join(", ")}
          {allergies.length > 2 ? ` +${allergies.length - 2}` : ""}
        </span>
      ) : null}

      <span className="hidden h-8 w-px shrink-0 bg-border md:block" aria-hidden />

      <div className="hidden min-w-0 flex-wrap items-center gap-1.5 md:flex">
        {noKnownAllergies ? (
          <span className="inline-flex items-center gap-1 rounded-md border border-border bg-surface px-1.5 py-0.5 text-[11px] text-muted-foreground">
            <ShieldAlert className="h-3 w-3 opacity-70" />
            {t("patientBanner.nkda")}
          </span>
        ) : null}

        {patient.primaryInsurance ? (
          <span
            className="hidden items-center gap-1 rounded-md border border-border bg-surface px-1.5 py-0.5 text-[11px] text-muted-foreground lg:inline-flex"
            title={`${t("patientBanner.primaryInsurance")}: ${patient.primaryInsurance}`}
          >
            <Wallet className="h-3 w-3 opacity-70" />
            {patient.primaryInsurance}
          </span>
        ) : (
          <span className="hidden rounded-md border border-warning/40 bg-warning/10 px-1.5 py-0.5 text-[11px] font-medium text-warning lg:inline">
            {t("patientBanner.selfPay")}
          </span>
        )}
      </div>

      <div className="ml-auto flex shrink-0 items-center gap-2">
        {status ? (
          <Badge variant={status.tone === "default" ? "default" : status.tone}>
            {status.label}
          </Badge>
        ) : null}
        {actions}
        {!hideOpenChart ? (
          <Button asChild size="sm" variant="outline">
            <Link href={routes.patients.detail(patient.id)}>{t("pages.reception.chart")}</Link>
          </Button>
        ) : null}
      </div>
    </section>
  );
}

function sexAbbrevLabel(sex: Patient["sex"], t: ReturnType<typeof useI18n>["t"]): string {
  if (sex === "female") return t("common.sexAbbrev.female");
  if (sex === "male") return t("common.sexAbbrev.male");
  if (sex === "other") return t("common.sexAbbrev.other");
  return t("common.sexAbbrev.unknown");
}

/* skeleton for use while the patient is being fetched */
export function PatientBannerSkeleton({ compact }: { compact?: boolean }) {
  return (
    <div
      className={cn(
        "flex items-center gap-3 rounded-lg border border-border bg-surface-elevated px-3 shadow-sm",
        compact ? "py-1.5" : "py-2",
      )}
      aria-hidden
    >
      <div
        className={cn(
          "rounded-full bg-muted/40 animate-pulse",
          compact ? "h-8 w-8" : "h-10 w-10",
        )}
      />
      <div className="flex-1 space-y-1.5">
        <div className="h-3 w-48 animate-pulse rounded bg-muted/40" />
        <div className="h-2.5 w-64 animate-pulse rounded bg-muted/30" />
      </div>
    </div>
  );
}
