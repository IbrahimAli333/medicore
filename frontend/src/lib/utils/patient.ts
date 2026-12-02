import { differenceInYears, parseISO } from "date-fns";

import { type TranslationKey } from "@/i18n/dictionaries";
import { formatDate, formatDateTime } from "@/lib/utils/format";
import { type Appointment } from "@/types/appointment";
import { type Patient } from "@/types/patient";
import { type Visit } from "@/types/visit";

/* ── age / banner helpers ─────────────────────────────────────────── */

export function deriveAge(dob: string | undefined | null): number | null {
  if (!dob) return null;
  try {
    return differenceInYears(new Date(), parseISO(dob));
  } catch {
    return null;
  }
}

export function patientDisplayName(p: Pick<Patient, "firstName" | "lastName" | "middleName">) {
  return [p.lastName, ", ", p.firstName, p.middleName ? ` ${p.middleName[0]}.` : ""]
    .filter(Boolean)
    .join("");
}

/** Turn snake_case enum-style strings ("follow_up") into "Follow-up". */
export function humanize(value: string | undefined | null): string {
  if (!value) return "";
  const parts = value.split(/[_\s]+/);
  return parts
    .map((p) => (p ? p[0]!.toUpperCase() + p.slice(1).toLowerCase() : p))
    .join(" ");
}

/** Dictionary key for the one-letter sex marker shown next to age ("34 y F"). */
export function sexAbbrevKey(sex: string | null | undefined): TranslationKey {
  switch (sex) {
    case "female":
      return "common.sexAbbrev.female";
    case "male":
      return "common.sexAbbrev.male";
    case "other":
      return "common.sexAbbrev.other";
    default:
      return "common.sexAbbrev.unknown";
  }
}

/** Dictionary key for the full sex label ("Female" / "Qadın"). */
export function sexLabelKey(sex: string | null | undefined): TranslationKey {
  switch (sex) {
    case "female":
      return "common.female";
    case "male":
      return "common.male";
    case "other":
      return "common.other";
    default:
      return "common.unknown";
  }
}

/* ── lifecycle derivation ─────────────────────────────────────────── */

export type LifecycleStageId =
  | "registered"
  | "insurance"
  | "appointment"
  | "checked_in"
  | "in_visit"
  | "discharged";

export interface LifecycleStage {
  id: LifecycleStageId;
  label: string;
  /** Short receptionist-facing description. */
  hint: string;
  /** Completed = the patient has cleared this milestone at least once. */
  completed: boolean;
  /** Current = the most relevant next-action stage. */
  current: boolean;
  /** Optional metadata surfaced on the stepper hover / CTA. */
  meta?: string;
}

const STAGE_LABELS: Record<LifecycleStageId, { label: string; hint: string }> = {
  registered: { label: "Registered", hint: "Patient record created" },
  insurance: { label: "Insurance", hint: "Coverage on file" },
  appointment: { label: "Appointment", hint: "Booked with a clinician" },
  checked_in: { label: "Checked in", hint: "Identity & coverage verified" },
  in_visit: { label: "In visit", hint: "With a provider" },
  discharged: { label: "Discharged", hint: "Visit completed" },
};

interface LifecycleInputs {
  patient: Pick<Patient, "id" | "registeredAt" | "primaryInsurance">;
  /** All known appointments for this patient. */
  appointments?: Appointment[];
  /** Visits for this patient (any status). */
  visits?: Visit[];
}

/**
 * Computes the patient's position in the operational pipeline. Always returns
 * all six stages so the stepper renders a stable layout; `completed` marks
 * milestones already cleared and `current` is the single stage with the most
 * useful next action.
 */
export function deriveLifecycle({
  patient,
  appointments = [],
  visits = [],
}: LifecycleInputs): LifecycleStage[] {
  const hasInsurance = Boolean(patient.primaryInsurance);
  const now = Date.now();

  const upcoming = appointments.find((a) => {
    const t = Date.parse(a.startAt);
    return (
      !Number.isNaN(t) &&
      t >= now - 60 * 60_000 && // include appts that just started
      a.status !== "cancelled" &&
      a.status !== "no_show" &&
      a.status !== "completed"
    );
  });

  const activeVisit = visits.find(
    (v) =>
      v.status === "checked_in" ||
      v.status === "triaged" ||
      v.status === "with_provider" ||
      v.status === "ready_for_discharge",
  );
  const lastCompletedVisit = visits
    .filter((v) => v.status === "completed")
    .sort((a, b) =>
      (b.dischargedAt ?? "").localeCompare(a.dischargedAt ?? ""),
    )[0];

  const hasAppointment = Boolean(upcoming);
  const hasCheckedIn = Boolean(
    activeVisit &&
      (activeVisit.status === "checked_in" || activeVisit.status === "triaged"),
  );
  const inVisit = Boolean(
    activeVisit &&
      (activeVisit.status === "with_provider" ||
        activeVisit.status === "ready_for_discharge"),
  );
  const dischargedRecently = Boolean(lastCompletedVisit) && !activeVisit;

  // Pick the *current* (next-actionable) step.
  let currentId: LifecycleStageId;
  if (inVisit) currentId = "in_visit";
  else if (hasCheckedIn) currentId = "checked_in";
  else if (hasAppointment) currentId = "appointment";
  else if (!hasInsurance) currentId = "insurance";
  else if (dischargedRecently) currentId = "discharged";
  else currentId = "appointment";

  const meta = {
    appointment: upcoming
      ? `${upcoming.doctorName} · ${formatDateTime(upcoming.startAt, "d MMM, HH:mm")}`
      : undefined,
    checked_in: activeVisit?.encounterNumber,
    in_visit: activeVisit?.encounterNumber,
    // Shown under the "Discharged" stage label, so the date alone reads as
    // the last visit in every language.
    discharged: lastCompletedVisit
      ? formatDate(lastCompletedVisit.dischargedAt ?? lastCompletedVisit.seenAt ?? null)
      : undefined,
    insurance: patient.primaryInsurance,
  } as Partial<Record<LifecycleStageId, string>>;

  const completed: Record<LifecycleStageId, boolean> = {
    registered: Boolean(patient.registeredAt) || Boolean(patient.id),
    insurance: hasInsurance,
    appointment: hasAppointment || hasCheckedIn || inVisit || dischargedRecently,
    checked_in: hasCheckedIn || inVisit || dischargedRecently,
    in_visit: inVisit || dischargedRecently,
    discharged: dischargedRecently,
  };

  return (Object.keys(STAGE_LABELS) as LifecycleStageId[]).map((id) => ({
    id,
    label: STAGE_LABELS[id].label,
    hint: STAGE_LABELS[id].hint,
    completed: completed[id],
    current: id === currentId,
    meta: meta[id],
  }));
}

/** Convenience: the single "next action" stage. */
export function currentLifecycleStage(stages: LifecycleStage[]): LifecycleStage {
  return stages.find((s) => s.current) ?? stages[0]!;
}
