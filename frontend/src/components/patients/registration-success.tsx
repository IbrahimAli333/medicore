"use client";

import {
  ArrowRight,
  CalendarPlus,
  Check,
  ClipboardCheck,
  CopyCheck,
  CreditCard,
  Printer,
  UserPlus,
  Wallet,
} from "lucide-react";
import Link from "next/link";
import * as React from "react";

import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { routes } from "@/config/routes";
import { useI18n } from "@/i18n";
import { cn } from "@/lib/utils/cn";
import { toastSaved } from "@/lib/utils/toast";

export interface RegistrationSummary {
  patientId: string | number;
  mrn: string;
  firstName: string;
  lastName: string;
  hasInsurance: boolean;
  consentSigned: boolean;
}

interface RegistrationSuccessProps {
  summary: RegistrationSummary;
  /** Reset the form so the receptionist can register another walk-in. */
  onRegisterAnother: () => void;
}

/**
 * Final screen of the registration flow. Shows the assigned MRN, a quick
 * checklist of what was captured, and "next-step" CTAs that route the
 * receptionist straight into the next phase of the lifecycle:
 *   - Schedule appointment (primary)
 *   - Add insurance (when missing)
 *   - Open chart  (always)
 *
 * Designed so a receptionist registering a walk-in finishes here, taps
 * "Schedule appointment", and the patient is pre-selected on the next page.
 */
export function RegistrationSuccess({
  summary,
  onRegisterAnother,
}: RegistrationSuccessProps) {
  const { t } = useI18n();
  const { mrn, firstName, lastName, hasInsurance, consentSigned } = summary;

  async function copyMrn() {
    try {
      await navigator.clipboard.writeText(mrn);
      toastSaved(`${t("patientRegistration.mrnCopied")}: ${mrn}`);
    } catch {
      // ignore — likely a sandboxed iframe
    }
  }

  const checklist: { id: string; label: string; done: boolean; warn?: boolean }[] = [
    { id: "identity", label: t("patientRegistration.identityCaptured"), done: true },
    { id: "consent", label: t("patientRegistration.consentSigned"), done: consentSigned },
    {
      id: "insurance",
      label: hasInsurance ? t("patientRegistration.insuranceOnFile") : t("patientRegistration.selfPayNoInsurance"),
      done: true,
      warn: !hasInsurance,
    },
  ];

  // Primary CTA = the most-likely-next receptionist action.
  const primary = {
    label: t("pages.patients.scheduleAppointment"),
    icon: CalendarPlus,
    href: `${routes.appointments.new}?patientId=${summary.patientId}`,
  };

  return (
    <div className="space-y-4 animate-fade-in">
      <Card className="overflow-hidden border-success/40">
        <div className="bg-success/10 px-6 py-4">
          <div className="flex items-start gap-3">
            <span className="flex h-9 w-9 shrink-0 items-center justify-center rounded-full bg-success/20 text-success">
              <Check className="h-5 w-5" />
            </span>
            <div className="flex-1 space-y-1">
              <CardTitle className="text-base">
                {t("patientRegistration.successTitle")}: {firstName} {lastName}
              </CardTitle>
              <CardDescription className="text-foreground/80">
                {t("patientRegistration.successDesc")}
              </CardDescription>
            </div>
          </div>
        </div>
        <CardContent className="grid grid-cols-1 gap-4 p-5 md:grid-cols-[1fr_auto]">
          <div>
            <p className="text-[10px] uppercase tracking-widest text-muted-foreground">
              {t("patientRegistration.medicalRecordNumber")}
            </p>
            <div className="mt-1 flex items-center gap-2">
              <p className="font-mono text-2xl font-semibold tracking-wide">
                {mrn}
              </p>
              <Button
                variant="ghost"
                size="icon"
                onClick={copyMrn}
                className="h-7 w-7"
                aria-label={t("patientRegistration.copyMrn")}
              >
                <CopyCheck className="h-4 w-4" />
              </Button>
              <Button variant="ghost" size="sm" className="h-7" disabled>
                <Printer className="h-3.5 w-3.5" /> {t("patientRegistration.printLabel")}
              </Button>
            </div>
          </div>

          <ul className="grid grid-cols-1 gap-1.5 text-sm">
            {checklist.map((item) => (
              <li
                key={item.id}
                className={cn(
                  "inline-flex items-center gap-2",
                  item.warn ? "text-warning" : "text-foreground/90",
                )}
              >
                <ClipboardCheck
                  className={cn(
                    "h-3.5 w-3.5 shrink-0",
                    item.warn ? "text-warning" : "text-success",
                  )}
                />
                {item.label}
              </li>
            ))}
          </ul>
        </CardContent>
      </Card>

      <Card>
        <CardHeader className="pb-3">
          <CardTitle>{t("patientRegistration.whatsNext")}</CardTitle>
          <CardDescription>
            {t("patientRegistration.whatsNextDesc")}
          </CardDescription>
        </CardHeader>
        <CardContent className="grid grid-cols-1 gap-2 md:grid-cols-2 lg:grid-cols-3">
          <NextActionTile
            icon={CalendarPlus}
            label={primary.label}
            description={t("patientRegistration.scheduleDesc")}
            href={primary.href}
            primary
          />

          {!hasInsurance ? (
            <NextActionTile
              icon={Wallet}
              label={t("patientRegistration.addInsurance")}
              description={t("patientRegistration.addInsuranceDesc")}
              href={`${routes.patients.detail(summary.patientId)}?tab=billing`}
              tone="warning"
            />
          ) : (
            <NextActionTile
              icon={CreditCard}
              label={t("patientRegistration.verifyInsurance")}
              description={t("patientRegistration.verifyInsuranceDesc")}
              href={`${routes.patients.detail(summary.patientId)}?tab=billing`}
            />
          )}

          <NextActionTile
            icon={UserPlus}
            label={t("pages.patients.openChart")}
            description={t("patientRegistration.openChartDesc")}
            href={routes.patients.detail(summary.patientId)}
          />
        </CardContent>
      </Card>

      <div className="flex flex-wrap items-center justify-between gap-2 border-t border-border pt-3">
        <p className="text-xs text-muted-foreground">
          {t("patientRegistration.doneQuestion")}
        </p>
        <div className="flex gap-2">
          <Button variant="outline" size="sm" onClick={onRegisterAnother}>
            <UserPlus className="h-4 w-4" /> {t("patientRegistration.registerAnother")}
          </Button>
          <Button asChild variant="ghost" size="sm">
            <Link href={routes.patients.list}>
              {t("patientRegistration.backToList")} <ArrowRight className="h-3.5 w-3.5" />
            </Link>
          </Button>
        </div>
      </div>
    </div>
  );
}

function NextActionTile({
  icon: Icon,
  label,
  description,
  href,
  primary,
  tone,
}: {
  icon: React.ComponentType<{ className?: string }>;
  label: string;
  description: string;
  href: string;
  primary?: boolean;
  tone?: "warning";
}) {
  return (
    <Link
      href={href}
      className={cn(
        "group relative flex items-start gap-3 rounded-md border p-3 transition-colors",
        primary
          ? "border-primary/50 bg-primary/5 hover:border-primary hover:bg-primary/10"
          : "border-border bg-surface-elevated hover:border-primary/40 hover:bg-primary/5",
        tone === "warning" && "border-warning/40 bg-warning/5",
      )}
    >
      <span
        className={cn(
          "flex h-8 w-8 shrink-0 items-center justify-center rounded-md",
          primary
            ? "bg-primary/15 text-primary"
            : tone === "warning"
            ? "bg-warning/15 text-warning"
            : "bg-primary/10 text-primary",
        )}
      >
        <Icon className="h-4 w-4" />
      </span>
      <div className="min-w-0 flex-1">
        <p className="text-sm font-medium">{label}</p>
        <p className="truncate text-[11px] text-muted-foreground">
          {description}
        </p>
      </div>
      <ArrowRight className="mt-1 h-3.5 w-3.5 shrink-0 opacity-0 transition-opacity group-hover:opacity-100" />
    </Link>
  );
}
