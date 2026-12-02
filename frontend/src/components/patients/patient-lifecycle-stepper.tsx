"use client";

import {
  ArrowRight,
  CalendarClock,
  CheckCircle2,
  ClipboardCheck,
  LogIn,
  Stethoscope,
  UserPlus,
  Wallet,
  type LucideIcon,
} from "lucide-react";
import Link from "next/link";

import { Button } from "@/components/ui/button";
import { useI18n, type TranslationKey } from "@/i18n";
import { cn } from "@/lib/utils/cn";
import {
  type LifecycleStage,
  type LifecycleStageId,
} from "@/lib/utils/patient";

const STAGE_ICON: Record<LifecycleStageId, LucideIcon> = {
  registered: UserPlus,
  insurance: Wallet,
  appointment: CalendarClock,
  checked_in: ClipboardCheck,
  in_visit: Stethoscope,
  discharged: CheckCircle2,
};

interface LifecycleAction {
  labelKey: TranslationKey;
  href: string;
  icon?: LucideIcon;
}

interface PatientLifecycleStepperProps {
  stages: LifecycleStage[];
  /** "Next action" CTA shown on the right. Optional. */
  nextAction?: LifecycleAction | null;
  className?: string;
  /** Hide on smaller screens to save vertical space. */
  hideOnSmall?: boolean;
}

/**
 * Horizontal step rail showing where a patient sits in the operational
 * pipeline:  Register → Insurance → Appointment → Check-in → Visit → Discharge.
 *
 * Completed stages get a filled bullet, the current stage pulses, future
 * stages stay muted. Each cell has a tooltip-style sub-label so receptionists
 * can read "BlueShield PPO" under Insurance, "Dr. Chen · May 22 10:30 AM"
 * under Appointment, etc.
 */
export function PatientLifecycleStepper({
  stages,
  nextAction,
  className,
  hideOnSmall,
}: PatientLifecycleStepperProps) {
  const { t } = useI18n();
  return (
    <div
      className={cn(
        "flex items-stretch gap-3 rounded-lg border border-border bg-surface p-3",
        hideOnSmall && "hidden md:flex",
        className,
      )}
    >
      <ol className="flex flex-1 items-center gap-0 overflow-x-auto">
        {stages.map((stage, idx) => {
          const Icon = STAGE_ICON[stage.id];
          const isLast = idx === stages.length - 1;
          const visited = stage.completed;
          const current = stage.current;
          return (
            <li
              key={stage.id}
              className={cn(
                "flex min-w-0 shrink-0 items-center gap-2",
                !isLast && "pr-3",
              )}
              aria-current={current ? "step" : undefined}
            >
              <span
                className={cn(
                  "relative flex h-7 w-7 shrink-0 items-center justify-center rounded-full border transition-colors",
                  visited
                    ? "border-primary bg-primary text-primary-foreground"
                    : current
                    ? "border-primary text-primary"
                    : "border-border text-muted-foreground",
                )}
              >
                {current ? (
                  <span
                    className="absolute inset-0 -m-0.5 animate-ping rounded-full bg-primary/30"
                    aria-hidden
                  />
                ) : null}
                <Icon className="relative h-3.5 w-3.5" />
              </span>
              <div className="flex min-w-0 flex-col leading-tight">
                <span
                  className={cn(
                    "truncate text-xs font-medium",
                    current ? "text-foreground" : "text-muted-foreground",
                  )}
                >
                  {t(`patientLifecycle.stage.${stage.id}` as TranslationKey)}
                </span>
                <span className="truncate text-[10px] text-muted-foreground">
                  {stage.meta ?? t(`patientLifecycle.hint.${stage.id}` as TranslationKey)}
                </span>
              </div>
              {!isLast ? (
                <span
                  className={cn(
                    "ml-2 hidden h-px w-6 shrink-0 sm:block",
                    visited ? "bg-primary/60" : "bg-border",
                  )}
                  aria-hidden
                />
              ) : null}
            </li>
          );
        })}
      </ol>

      {nextAction ? (
        <div className="ml-auto flex shrink-0 items-center border-l border-border pl-3">
          <Button asChild size="sm">
            <Link href={nextAction.href}>
              {nextAction.icon ? <nextAction.icon className="h-4 w-4" /> : null}
              {t(nextAction.labelKey)}
              <ArrowRight className="h-3.5 w-3.5 opacity-70" />
            </Link>
          </Button>
        </div>
      ) : null}
    </div>
  );
}

/** Suggested CTA derived from the current stage. */
export function nextActionFromStage(
  stages: LifecycleStage[],
  patientId: string | number,
): LifecycleAction | null {
  const current = stages.find((s) => s.current);
  if (!current) return null;
  switch (current.id) {
    case "insurance":
      return {
        labelKey: "patientLifecycle.action.addInsurance",
        href: `/patients/${patientId}?tab=billing`,
        icon: Wallet,
      };
    case "appointment":
      return {
        labelKey: "patientLifecycle.action.scheduleAppointment",
        href: `/appointments/new?patientId=${patientId}`,
        icon: CalendarClock,
      };
    case "checked_in":
      return {
        labelKey: "patientLifecycle.action.sendToProvider",
        href: `/visits?patientId=${patientId}`,
        icon: Stethoscope,
      };
    case "in_visit":
      return {
        labelKey: "patientLifecycle.action.openEncounter",
        href: `/visits?patientId=${patientId}`,
        icon: Stethoscope,
      };
    case "registered":
      return {
        labelKey: "patientLifecycle.action.addInsurance",
        href: `/patients/${patientId}?tab=billing`,
        icon: Wallet,
      };
    case "discharged":
      return {
        labelKey: "patientLifecycle.action.scheduleFollowUp",
        href: `/appointments/new?patientId=${patientId}`,
        icon: CalendarClock,
      };
    default:
      return null;
  }
}

/** Special-case for the check-in flow. */
export function checkInActionFromStage(
  patientId: string | number,
  appointmentId?: string,
): LifecycleAction {
  const qs = new URLSearchParams({ patientId: String(patientId) });
  if (appointmentId) qs.set("appointmentId", appointmentId);
  return {
    labelKey: "patientLifecycle.action.checkIn",
    href: `/reception/check-in?${qs.toString()}`,
    icon: LogIn,
  };
}
